"""The queue of records that wait for a review, and the one result each of them gets. Tables: db/migrations/0007_reviews.sql.

A result is a recommendation or a note that a person must look. Nothing here can set, lengthen or lift a block (D-060).
"""

from psycopg.rows import DictRow

from .database import execute
from .record import NOT_KNOWN

MAX_TRIES = 3
MAX_PER_USER = 5  # reviews by the AI per user of an app in 60 seconds, counted apart for blocks, challenges and allowed actions; what is over it waits
NO_ACCOUNT = "sentinel:no-account"  # logins with a name that the app doesn't know (engine/v1/forms.py). Nobody can type a code for them
CODE_LOOKS = (60, 600)  # seconds after a first login on a new device: was the code typed? After the last one it is reviewed as any other
MAX_FOR_MODELS = 64_000  # characters of a record; a normal one has about 1,000

# Takes the next record: blocks first. The 5 seconds keep other auditors away until LOCK holds the record.
# The try is counted before the review starts, so that a record that stops the auditor doesn't come back forever.
CLAIM = f"""
    UPDATE auditor.review_queue SET tries = tries + 1, not_before = now() + interval '5 seconds'
    WHERE id = (
        SELECT id FROM auditor.review_queue
        WHERE not_before <= now() AND (app, user_id, priority) NOT IN (  -- 1: the engine blocked, 2: it asked for a proof, 3: the rest
            SELECT app, user_id, CASE engine_decision WHEN 'BLOCK' THEN 1 WHEN 'CHALLENGE' THEN 2 ELSE 3 END FROM auditor.reviews
            WHERE created_at > now() - interval '60 seconds' AND outcome NOT IN ('CLEARED', 'NOT_REVIEWED')
            GROUP BY 1, 2, 3 HAVING count(*) >= {MAX_PER_USER})
        ORDER BY priority, id LIMIT 1 FOR UPDATE SKIP LOCKED)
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
NEW_DEVICE_PROVEN = "SELECT auditor.new_device_proven(%(event_id)s) AS proven"
BLOCK_REASON = "SELECT auditor.block_reason(%(event_id)s) AS reason"
REMOVE = "DELETE FROM auditor.review_queue WHERE id = %(id)s"

# The first result of a record stays
ADD_RESULT = """
    INSERT INTO auditor.reviews (app, event_id, user_id, engine_decision, outcome, recommendation, reason, model)
    VALUES (%(app)s, %(event_id)s, %(user_id)s, %(engine_decision)s, %(outcome)s, %(recommendation)s, %(reason)s, %(model)s)
    ON CONFLICT (event_id) DO NOTHING
"""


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
