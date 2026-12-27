"""The queue of records that wait for a review, and the one result each of them gets. Tables: db/migrations/0007_reviews.sql.

A result is a recommendation or a note that a person must look. Nothing here can set, lengthen or lift a block (D-060).
"""

from psycopg.rows import DictRow

from .database import execute

MAX_TRIES = 3
MAX_PER_USER = 5  # reviews by the AI per user in 60 seconds, counted apart for blocks and for the rest; what is over it waits
MAX_FOR_MODELS = 64_000  # characters of a record; a normal one has about 1,000

# Takes the next record: blocks first. The 5 seconds keep other auditors away until LOCK holds the record.
# The try is counted before the review starts, so that a record that stops the auditor doesn't come back forever.
CLAIM = f"""
    UPDATE auditor.review_queue SET tries = tries + 1, not_before = now() + interval '5 seconds'
    WHERE id = (
        SELECT id FROM auditor.review_queue
        WHERE not_before <= now() AND (user_id, priority = 1) NOT IN (  -- priority 1: the engine blocked
            SELECT user_id, engine_decision IS NOT DISTINCT FROM 'BLOCK' FROM auditor.reviews
            WHERE created_at > now() - interval '60 seconds' AND outcome <> 'CLEARED'
            GROUP BY 1, 2 HAVING count(*) >= {MAX_PER_USER})
        ORDER BY priority, id LIMIT 1 FOR UPDATE SKIP LOCKED)
    RETURNING id
"""

# It may have to wait a moment: another auditor that looks for its next record locks this one while it checks it.
# for_triage: what triage looks at (triage.py), also for a record that is too large to be read whole.
# The lock ends with the connection. If the auditor stops during a review, the record is free again.
LOCK = f"""
    SELECT id, event_id, user_id, tries, size, payload #>> '{{sentinel_analysis,decision}}' AS engine_decision,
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
REMOVE = "DELETE FROM auditor.review_queue WHERE id = %(id)s"

# The first result of a record stays
ADD_RESULT = """
    INSERT INTO auditor.reviews (event_id, user_id, engine_decision, outcome, recommendation, reason, model)
    VALUES (%(event_id)s, %(user_id)s, %(engine_decision)s, %(outcome)s, %(recommendation)s, %(reason)s, %(model)s)
    ON CONFLICT (event_id) DO NOTHING
"""


def as_text(value: object, most: int = 1000) -> str:
    """Any value as a text that Postgres can store: no NUL, no half characters."""
    return str(value).encode("utf-8", "replace").decode().replace("\x00", "")[:most]


def save_result(record: DictRow | dict, outcome: str, reason: object = "", recommendation: str | None = None,
                model: str | None = None) -> None:
    decision = record["engine_decision"]
    execute(ADD_RESULT, {
        "event_id": record["event_id"], "user_id": record["user_id"],
        "engine_decision": None if decision is None else as_text(decision, 100),
        "outcome": outcome, "recommendation": recommendation, "reason": as_text(reason), "model": model,
    })
    print(f" SAVED: {outcome} {recommendation or ''} for {record['event_id']}")
