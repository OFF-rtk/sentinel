"""The queue of records that wait for a review, and the one result each of them gets. Tables: db/migrations/0007_reviews.sql.

A result is a recommendation or a note that a person must look. Nothing here can set, lengthen or lift a block (D-060).
"""

import os
from collections import Counter

from psycopg.rows import DictRow

from .database import execute
from .record import NOT_KNOWN

MAX_TRIES = 3
MAX_PER_USER = 5  # reviews by the AI per user of an app in 60 seconds, counted apart for blocks, challenges and allowed actions; what is over it waits
QUICK_ONES = 20  # records that needed no AI are one turn together. Each takes about 0.05 seconds, a review by the AI some seconds
NO_ACCOUNT = "sentinel:no-account"  # logins with a name that the app doesn't know (engine/v1/forms.py). Nobody can type a code for them
CODE_LOOKS = (60, 600)  # seconds after a first login on a new device: was the code typed? After the last one it is reviewed as any other
MAX_FOR_MODELS = 64_000  # characters of a record; a normal one has about 1,000

# The apps that have records waiting. full: the AI got as many of its records in the last 60 seconds as the setting allows. That is counted from the traces,
# because one is written just before each call, also when the review then fails and is tried again.
APPS = """
    WITH RECURSIVE apps AS (  -- one look at the index for each app, however long the queue is
        SELECT min(app) AS app FROM auditor.review_queue
        UNION ALL SELECT (SELECT min(q.app) FROM auditor.review_queue q WHERE q.app > apps.app) FROM apps WHERE app IS NOT NULL
    ), by_ai AS (
        SELECT app, count(*) AS n FROM auditor.agent_traces
        WHERE created_at > now() - interval '60 seconds' AND agent_role = 'JUDGE' AND status = 'THINKING' GROUP BY app)
    SELECT apps.app, coalesce(by_ai.n, 0) >= %(most)s AS full FROM apps LEFT JOIN by_ai USING (app) WHERE apps.app IS NOT NULL
"""

# Takes the next record of one lane (Turns). Its users take turns too: the oldest record of a user who had no review by the AI in the last hour, or one of the user
# whose last review is longest ago, whichever waits longer since then. So new names never come before somebody who was there first.
# "ORDER BY weight DESC, id" is the order of the index review_queue_user: of one user the record that would also stay longest (0020). By id alone Postgres can choose
# to read a whole flood once for each user, which took 7 seconds (P-155).
# The 5 seconds keep other auditors away until LOCK holds the record.
# The try is counted before the review starts, so that a record that stops the auditor doesn't come back forever.
CLAIM = f"""
    WITH by_ai AS (
        SELECT user_id, created_at FROM auditor.reviews
        WHERE app = %(app)s AND created_at > now() - interval '1 hour' AND outcome NOT IN ('CLEARED', 'NOT_REVIEWED')
            AND CASE engine_decision WHEN 'BLOCK' THEN 1 WHEN 'CHALLENGE' THEN 2 ELSE 3 END = %(kind)s
    ), had_a_turn AS (
        SELECT user_id, max(created_at) AS last FROM by_ai GROUP BY 1
    ), at_the_limit AS (
        SELECT user_id FROM by_ai WHERE created_at > now() - interval '60 seconds' GROUP BY 1 HAVING count(*) >= {MAX_PER_USER})
    UPDATE auditor.review_queue SET tries = tries + 1, not_before = now() + interval '5 seconds'
    WHERE id = (
        SELECT id FROM (
            SELECT * FROM (
                SELECT id, created_at AS since FROM auditor.review_queue
                WHERE app = %(app)s AND priority = %(kind)s AND quiet = %(quiet)s AND not_before <= now() AND user_id NOT IN (SELECT user_id FROM had_a_turn)
                ORDER BY id LIMIT 1 FOR UPDATE SKIP LOCKED) AS new
            UNION ALL
            SELECT * FROM (
                SELECT q.id, greatest(q.created_at, u.last) AS since
                FROM (SELECT * FROM had_a_turn WHERE user_id NOT IN (SELECT user_id FROM at_the_limit) ORDER BY last) AS u, LATERAL (
                    SELECT id, created_at FROM auditor.review_queue
                    WHERE app = %(app)s AND priority = %(kind)s AND quiet = %(quiet)s AND not_before <= now() AND user_id = u.user_id
                    ORDER BY weight DESC, id LIMIT 1 FOR UPDATE SKIP LOCKED) AS q
                ORDER BY u.last LIMIT 1) AS known
        ) AS either ORDER BY since, id LIMIT 1)
    RETURNING id
"""

# It may have to wait a moment: another auditor that looks for its next record locks this one while it checks it.
# for_triage: what triage looks at (triage.py), also for a record that is too large to be read whole.
# The lock ends with the connection. If the auditor stops during a review, the record is free again.
LOCK = f"""
    SELECT id, app, event_id, user_id, tries, size, payload #>> '{{sentinel_analysis,decision}}' AS engine_decision,
        extract(epoch FROM now() - created_at)::float AS waited,
        jsonb_build_object(
            'sentinel_analysis', payload->'sentinel_analysis',
            'actor', jsonb_build_object('role', payload #> '{{actor,role}}', 'session_age_seconds', payload #> '{{actor,session_age_seconds}}'),
            'network_context', jsonb_build_object('geo_location', jsonb_build_object('country', payload #> '{{network_context,geo_location,country}}')),
            'action_context', jsonb_build_object('action_type', payload #> '{{action_context,action_type}}')) AS for_triage,
        CASE WHEN size <= {MAX_FOR_MODELS} THEN payload END AS payload,
        EXISTS (SELECT FROM auditor.reviews r WHERE r.event_id = q.event_id) AS has_result
    FROM auditor.review_queue q,
        LATERAL (SELECT length(q.payload::text) AS size) AS about
    WHERE id = %(id)s FOR UPDATE OF q
"""
LATER = "UPDATE auditor.review_queue SET not_before = now() + %(seconds)s * interval '1 second' WHERE id = %(id)s"
# No try is counted: nothing went wrong
WAIT_FOR_CODE = """
    UPDATE auditor.review_queue SET tries = tries - 1, not_before = created_at + %(look)s * interval '1 second' WHERE id = %(id)s
"""
# As above. For a quiet record that needs the AI when its app is at the upper end
NO_ROOM = "UPDATE auditor.review_queue SET tries = tries - 1, not_before = now() + interval '30 seconds' WHERE id = %(id)s"
NEW_DEVICE_PROVEN = "SELECT auditor.new_device_proven(%(event_id)s) AS proven"
BLOCK_REASON = "SELECT auditor.block_reason(%(event_id)s) AS reason"
REMOVE = "DELETE FROM auditor.review_queue WHERE id = %(id)s"

# The first result of a record stays
ADD_RESULT = """
    INSERT INTO auditor.reviews (app, event_id, user_id, engine_decision, outcome, recommendation, reason, model)
    VALUES (%(app)s, %(event_id)s, %(user_id)s, %(engine_decision)s, %(outcome)s, %(recommendation)s, %(reason)s, %(model)s)
    ON CONFLICT (event_id) DO NOTHING
"""


def upper_end() -> int:
    """AUDITOR_REVIEWS_PER_MINUTE: how many records of one app the AI gets in 60 seconds."""
    text = os.getenv("AUDITOR_REVIEWS_PER_MINUTE") or "20"  # more than the 15 that one user can cause (MAX_PER_USER)
    if not text.isdecimal() or int(text) < 1:
        raise SystemExit(f"AUDITOR_REVIEWS_PER_MINUTE is {text!r}. It must be a whole number from 1 on")
    return int(text)


MOST_PER_APP = upper_end()


class Turns:
    """
    Who comes next (issue 76). The apps take turns, and in each app its four lanes: blocks, challenges, allowed actions with a sign, and quiet ones.

    A turn is one review by the AI, or 20 records that needed none. The one whose last turn is longest ago comes first; when that is the same, blocks do.
    Kept in memory only: after a start everybody is equal again, and two auditors each have their own turns.
    """

    def __init__(self) -> None:
        self.forget()

    def forget(self) -> None:
        self.number = 0
        self.last: Counter[tuple] = Counter()  # an app, or one of its lanes: the number of its last turn
        self.quick: Counter[tuple] = Counter()

    def order(self, apps: list[DictRow]) -> list[dict]:
        """The lanes, the next one first. An app at the upper end keeps only its quiet lane, where most records need no AI."""
        lanes = [{**app, "kind": kind, "quiet": quiet} for app in apps for kind, quiet in ((1, False), (2, False), (3, False), (3, True)) if quiet or not app["full"]]
        return sorted(lanes, key=lambda lane: (self.last[(lane["app"],)], lane["app"], self.last[self.name(lane)], lane["kind"], lane["quiet"]))

    @staticmethod
    def name(lane: dict) -> tuple:
        return lane["app"], lane["kind"], lane["quiet"]

    def took(self, lane: dict, quick: bool) -> None:
        name = self.name(lane)
        self.quick[name] += 1
        if quick and self.quick[name] < QUICK_ONES:
            return
        self.quick[name] = 0
        self.number += 1
        self.last[name] = self.last[(lane["app"],)] = self.number


def new_device_proven(event_id: str) -> bool:
    """Was the session of this record asked for a code because of a new device, and allowed after that? db/migrations/0011_new_device_proven.sql"""
    return bool(execute(NEW_DEVICE_PROVEN, {"event_id": event_id})[0]["proven"])


def block_reason(record: DictRow) -> str | None:
    """Why the engine blocked in this record. None: it didn't block. db/migrations/0012_block_reason.sql"""
    if record["engine_decision"] != "BLOCK":
        return None
    return execute(BLOCK_REASON, {"event_id": record["event_id"]})[0]["reason"] or NOT_KNOWN


def as_text(value: object, most: int = 1000) -> str:
    """Any value as a text that Postgres can store: no NUL, no half characters."""
    return str(value).encode("utf-8", "replace").decode().replace("\x00", "")[:most]


def save_result(record: DictRow | dict, outcome: str, reason: object = "", recommendation: str | None = None,
                model: str | None = None) -> None:
    decision = record["engine_decision"]
    execute(ADD_RESULT, {
        "app": record["app"], "event_id": record["event_id"], "user_id": record["user_id"],
        "engine_decision": None if decision is None else as_text(decision, 100),
        "outcome": outcome, "recommendation": recommendation, "reason": as_text(reason), "model": model,
    })
    print(f" SAVED: {outcome} {recommendation or ''} for {record['event_id']}")
