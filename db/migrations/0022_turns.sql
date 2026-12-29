-- Kinds, users and apps take turns for a review (issue 76, D-145): PLACE and CLAIM in auditor/api/agents/reviews.py

-- An auditor of the version before can be at work, and it holds its record until the review ends. Waiting for it in one go would stop the engine as well: whoever
-- comes after a waiting ALTER TABLE waits too. So each try is short, and between two tries the engine writes what it has
DO $$
DECLARE
    until CONSTANT timestamptz := clock_timestamp() + interval '3 minutes';
BEGIN
    LOOP
        BEGIN
            SET LOCAL lock_timeout = '300ms';
            LOCK TABLE auditor.review_queue IN ACCESS EXCLUSIVE MODE;
            EXIT;
        EXCEPTION WHEN lock_not_available THEN
            IF clock_timestamp() > until THEN
                RAISE EXCEPTION 'The auditor is still at work on a record, so the queue of reviews cannot be changed. Nothing was changed. Run "docker compose stop auditor" and start the update again';
            END IF;
        END;
        PERFORM pg_sleep(0.3);
    END LOOP;
END
$$;
SET LOCAL lock_timeout = 0;

-- round: the auditor fills it in, so nothing is worked out here for the records that wait already.
-- needs_ai: a quiet record that needs the AI although nothing is strange about it. At the upper end it is passed over without losing its place
ALTER TABLE auditor.review_queue
    ADD COLUMN round     bigint,
    ADD COLUMN needs_ai  boolean NOT NULL DEFAULT false;

DROP INDEX auditor.review_queue_order; -- by kind alone: nothing uses it any more
CREATE INDEX review_queue_new ON auditor.review_queue (id) WHERE round IS NULL;
CREATE INDEX review_queue_round ON auditor.review_queue (app, priority, quiet, round, id) WHERE round IS NOT NULL;
CREATE INDEX review_queue_oldest ON auditor.review_queue (app, priority, quiet, (id + 0)) WHERE round IS NOT NULL; -- "+ 0": see CLAIM_OLDEST
CREATE INDEX review_queue_last_round ON auditor.review_queue (app, user_id, priority, quiet, round) WHERE round IS NOT NULL;
