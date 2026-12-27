"""The queue of records that wait for a review, and the one result each of them gets. Tables: db/migrations/0007_reviews.sql.

A result is a recommendation or a note that a person must look. Nothing here can set, lengthen or lift a block (D-060).
"""

from psycopg.rows import DictRow

from .database import execute

MAX_TRIES = 3
MAX_PER_USER = 5  # reviews by the AI per user in 60 seconds; what is over it waits
MAX_FOR_MODELS = 64_000  # characters of a record; a normal one has about 1,000

# Takes the next record: blocks first. The 5 seconds keep other auditors away until LOCK holds the record.
# The try is counted before the review starts, so that a record that stops the auditor doesn't come back forever.
CLAIM = f"""
    UPDATE auditor.review_queue SET tries = tries + 1, not_before = now() + interval '5 seconds'
    WHERE id = (
        SELECT id FROM auditor.review_queue
        WHERE not_before <= now() AND user_id <> ALL (
            SELECT user_id FROM auditor.reviews
            WHERE created_at > now() - interval '60 seconds' AND outcome <> 'CLEARED'
            GROUP BY user_id HAVING count(*) >= {MAX_PER_USER})
        ORDER BY priority, id LIMIT 1 FOR UPDATE SKIP LOCKED)
    RETURNING id
"""

# It may have to wait a moment: another auditor that looks for its next record locks this one while it checks it.
# The lock ends with the connection. If the auditor stops during a review, the record is free again.
LOCK = f"""
    SELECT id, event_id, user_id, tries, size, analysis, analysis->>'decision' AS engine_decision,
        CASE WHEN size <= {MAX_FOR_MODELS} THEN payload END AS payload,
        EXISTS (SELECT FROM auditor.reviews r WHERE r.event_id = q.event_id) AS has_result
    FROM auditor.review_queue q,
        LATERAL (SELECT length(q.payload::text) AS size, q.payload->'sentinel_analysis' AS analysis) AS about
    WHERE id = %(id)s FOR UPDATE OF q
"""
LATER = "UPDATE auditor.review_queue SET not_before = now() + %(seconds)s * interval '1 second' WHERE id = %(id)s"
REMOVE = "DELETE FROM auditor.review_queue WHERE id = %(id)s"

# The first result of a record stays
ADD_RESULT = """
    INSERT INTO auditor.reviews (event_id, user_id, engine_decision, outcome, recommendation, confidence, reason, model)
    VALUES (%(event_id)s, %(user_id)s, %(engine_decision)s, %(outcome)s, %(recommendation)s, %(confidence)s, %(reason)s, %(model)s)
    ON CONFLICT (event_id) DO NOTHING
"""


def as_text(value: object, most: int = 1000) -> str:
    """Any value as a text that Postgres can store: no NUL, no half characters."""
    return str(value).encode("utf-8", "replace").decode().replace("\x00", "")[:most]


def as_percent(value: object) -> int | None:
    """0 to 100, or None when it is anything else."""
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value <= 100:
        return None
    return round(value)


def save_result(record: DictRow | dict, outcome: str, reason: object = "", recommendation: str | None = None,
                confidence: object = None, model: str | None = None) -> None:
    decision = record["engine_decision"]
    execute(ADD_RESULT, {
        "event_id": record["event_id"], "user_id": record["user_id"],
        "engine_decision": None if decision is None else as_text(decision, 100),
        "outcome": outcome, "recommendation": recommendation, "confidence": as_percent(confidence),
        "reason": as_text(reason), "model": model,
    })
    print(f" RESULT: {outcome} {recommendation or ''} for {record['event_id']}")
