"""The queue of records that wait for a review, and the one result each of them gets. Tables: db/migrations/0007_reviews.sql.

A result is a recommendation or a note that a person must look. Nothing here can set, lengthen or lift a block (D-060).
"""

import os
import time
from collections import Counter

from psycopg import Connection
from psycopg.rows import DictRow

from .database import execute
from .record import NOT_KNOWN

MAX_TRIES = 3
MAX_PER_USER = 5  # reviews by the AI per user of an app in 60 seconds, counted apart for blocks, challenges and allowed actions; what is over it waits
QUICK_ONES = 20  # records that needed no AI are one turn together. Each takes about 0.05 seconds, a review by the AI some seconds
OLDEST_EVERY = 4  # every 4th record of a lane is the one that is there longest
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
        WHERE created_at BETWEEN now() - interval '60 seconds' AND now() AND agent_role = 'JUDGE' AND status = 'THINKING' GROUP BY app)
    SELECT apps.app, coalesce(by_ai.n, 0) >= %(most)s AS full FROM apps LEFT JOIN by_ai USING (app) WHERE apps.app IS NOT NULL
"""

# Gives each new record its round in its lane (Turns). A user has one record in each round, the oldest in the first. Whoever comes joins the round after the one that
# is on, or the one after their own last. So a round that has begun gets no longer, and new names don't come before somebody who was there first.
# A round is a number, not a time, so a clock that is set changes nothing.
# lanes: the round that is on is the one that this auditor took a record of last. After a start it isn't known, so it is the lowest that waits: then new names can come
# before others for a while.
ONLY_ONE = "SELECT pg_try_advisory_xact_lock(76, 1) AS mine"  # two auditors at once could give two records of one user the same round
AT_ONCE = 2000
PLACE = f"""
    WITH new AS MATERIALIZED (
        SELECT *, row_number() OVER (PARTITION BY app, user_id, priority, quiet ORDER BY id) AS nth FROM (
            SELECT id, app, user_id, priority, quiet FROM auditor.review_queue WHERE round IS NULL ORDER BY id LIMIT {AT_ONCE} FOR UPDATE SKIP LOCKED) AS part
    ), lanes AS MATERIALIZED (
        SELECT app, priority, quiet, greatest(0, taken.round, (
            SELECT q.round FROM auditor.review_queue q WHERE q.app = l.app AND q.priority = l.priority AND q.quiet = l.quiet AND q.round IS NOT NULL
            ORDER BY q.round, q.id LIMIT 1)) AS round
        FROM (SELECT DISTINCT app, priority, quiet FROM new) AS l
            LEFT JOIN unnest(%(apps)s::text[], %(kinds)s::smallint[], %(quiets)s::boolean[], %(rounds)s::bigint[]) AS taken (app, priority, quiet, round)
            USING (app, priority, quiet)
    ), users AS MATERIALIZED (
        SELECT app, user_id, priority, quiet, (
            SELECT q.round FROM auditor.review_queue q
            WHERE q.app = u.app AND q.user_id = u.user_id AND q.priority = u.priority AND q.quiet = u.quiet AND q.round IS NOT NULL
            ORDER BY q.round DESC LIMIT 1) AS round
        FROM (SELECT DISTINCT app, user_id, priority, quiet FROM new) AS u)
    UPDATE auditor.review_queue q SET round = greatest(lanes.round, users.round) + new.nth
    FROM new JOIN lanes USING (app, priority, quiet) JOIN users USING (app, user_id, priority, quiet)
    WHERE q.id = new.id
"""

# Takes the next record of one lane: by round, or the one that is there longest. Each has an index that only it can use: ordered by a bare id, Postgres prefers the
# primary key and reads past the flood of another kind (as in P-155). A record that was tried is no longer taken as the oldest: else each one that fails would take that
# place three times, and those behind it would wait three times as long. Not of a user who had enough in the last 60 seconds.
# A not_before that is further away than any that is set here comes from a clock that was ahead, so it doesn't count.
# The 5 seconds keep other auditors away until LOCK holds the record.
# The try is counted before the review starts, so that a record that stops the auditor doesn't come back forever.
CLAIM, CLAIM_OLDEST = (f"""
    WITH at_the_limit AS MATERIALIZED (
        SELECT user_id FROM auditor.reviews
        WHERE app = %(app)s AND created_at BETWEEN now() - interval '60 seconds' AND now() AND outcome NOT IN ('CLEARED', 'NOT_REVIEWED')
            AND CASE engine_decision WHEN 'BLOCK' THEN 1 WHEN 'CHALLENGE' THEN 2 ELSE 3 END = %(kind)s
        GROUP BY 1 HAVING count(*) >= {MAX_PER_USER})
    UPDATE auditor.review_queue SET tries = tries + 1, not_before = now() + interval '5 seconds'
    WHERE id = (
        SELECT id FROM auditor.review_queue
        WHERE app = %(app)s AND priority = %(kind)s AND quiet = %(quiet)s AND round IS NOT NULL
            AND (not_before <= now() OR not_before > now() + interval '15 minutes')
            AND NOT (needs_ai AND %(full)s) AND user_id NOT IN (SELECT user_id FROM at_the_limit){never_tried}
        ORDER BY {order} LIMIT 1 FOR UPDATE SKIP LOCKED)
    RETURNING id, round
""" for order, never_tried in (("round, id", ""), ("(id + 0)", " AND tries = 0")))

# It may have to wait a moment: another auditor that looks for its next record locks this one while it checks it.
# for_triage: what triage looks at (triage.py), also for a record that is too large to be read whole.
# The lock ends with the connection. If the auditor stops during a review, the record is free again.
LOCK = f"""
    SELECT id, app, event_id, user_id, tries, size, payload #>> '{{sentinel_analysis,decision}}' AS engine_decision,
        CASE WHEN created_at <= now() THEN extract(epoch FROM now() - created_at)::float ELSE 'infinity' END AS waited, -- else the clock was ahead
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
# As above. For a quiet record that needs the AI when its app is at the upper end. It keeps its round, so it comes first when there is room again
NO_ROOM = "UPDATE auditor.review_queue SET tries = tries - 1, needs_ai = true, not_before = now() WHERE id = %(id)s"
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


def place_new_ones(conn: Connection[DictRow], rounds: dict[tuple, int]) -> None:
    """Every new record gets its round. After a long pause there can be very many, so it stops after half a second and goes on before the next review."""
    end = time.monotonic() + 0.5
    lanes = {"apps": [n[0] for n in rounds], "kinds": [n[1] for n in rounds], "quiets": [n[2] for n in rounds], "rounds": list(rounds.values())}
    placed = AT_ONCE
    while placed == AT_ONCE and time.monotonic() < end:
        with conn.transaction():
            only_one = conn.execute(ONLY_ONE).fetchone()
            if not only_one or not only_one["mine"]:
                return
            placed = conn.execute(PLACE, lanes).rowcount


class Turns:
    """
    Who comes next (issue 76). The apps take turns, and in each app its four lanes: blocks, challenges, allowed actions with a sign, and quiet ones.

    A turn is one review by the AI, or 20 records that needed none. The app whose last turn is longest ago comes first. In an app every second turn is for blocks,
    because they are what a person most wants to see explained; the others go to the lane whose last turn is longest ago.
    In a lane the records go by round (PLACE). Every 4th goes to the one that is there longest instead: so what comes later can't put off a record for ever, also
    when many of the same user are before it and more and more new names join each round.
    Kept in memory only: after a start everybody is equal again, and two auditors each have their own turns.
    """

    def __init__(self) -> None:
        self.forget()

    def forget(self) -> None:
        self.number = 0
        self.last: Counter[tuple] = Counter()  # an app, or one of its lanes: the number of its last turn
        self.quick: Counter[tuple] = Counter()
        self.taken: Counter[tuple] = Counter()  # how many reviews of a lane
        self.rounds: dict[tuple, int] = {}  # the round of a lane that is on
        self.rests: dict[tuple, float] = {}  # until when a lane isn't looked at

    def order(self, apps: list[DictRow]) -> list[dict]:
        """The lanes, the next one first. An app at the upper end keeps only its quiet lane, where most records need no AI."""
        lanes = [{**app, "kind": kind, "quiet": quiet} for app in apps for kind, quiet in ((1, False), (2, False), (3, False), (3, True)) if quiet or not app["full"]]

        def place(lane: dict) -> tuple:
            of_app, of_lane = self.last[(lane["app"],)], self.last[self.name(lane)]
            blocks_turn = lane["kind"] == 1 and of_lane < of_app  # another lane had the app's last turn
            return of_app, lane["app"], not blocks_turn, of_lane, lane["kind"], lane["quiet"]
        return sorted((lane for lane in lanes if self.rests.get(self.name(lane), 0) <= time.monotonic()), key=place)

    @staticmethod
    def name(lane: dict) -> tuple:
        return lane["app"], lane["kind"], lane["quiet"]

    def claims(self, lane: dict) -> list[str]:
        """What to ask for, one after the other until there is a record."""
        return [CLAIM_OLDEST, CLAIM] if self.taken[self.name(lane)] % OLDEST_EVERY == OLDEST_EVERY - 1 else [CLAIM]

    def nothing_for(self, lane: dict, seconds: float) -> None:
        """
        A look that found nothing, and how long it took. That is long when everything there belongs to a user who had enough for now: 0.6 seconds for 800,000 records.
        Such a lane rests for ten times as long, so it can't take the time of the others.
        """
        if seconds > 0.05:
            self.rests[self.name(lane)] = time.monotonic() + 10 * seconds

    def claimed(self, lane: dict, number: int) -> None:
        name = self.name(lane)
        if self.claims(lane) == [CLAIM]:  # the oldest can be of a round that is far away
            self.rounds[name] = max(number, self.rounds.get(name, 0))

    def took(self, lane: dict, quick: bool, put_back: bool = False) -> None:
        """put_back: it was only looked at, and waits on. That isn't one of the four reviews of which one is for the oldest."""
        name = self.name(lane)
        self.taken[name] += not put_back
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
