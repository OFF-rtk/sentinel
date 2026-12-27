-- The AI recommends, fixed rules decide (issue 24, D-060). A review ends in one result, and changes nobody's access.

-- The engine sets this to false for a record that is no new case, such as a try made while blocked (issue 22).
ALTER TABLE engine.audit_logs ADD COLUMN needs_review boolean NOT NULL DEFAULT true;

CREATE TABLE auditor.reviews (
    id               bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_id         text NOT NULL UNIQUE, -- one result per record; no foreign key, as in agent_traces
    user_id          text NOT NULL, -- for the limit per user
    engine_decision  text,
    outcome          text NOT NULL CHECK (outcome IN ('CLEARED', 'RECOMMENDED', 'WAITS_FOR_PERSON')),
    recommendation   text CHECK (recommendation IN ('ALLOW', 'BLOCK')),
    confidence       smallint, -- the AI's own number, 0 to 100
    reason           text NOT NULL DEFAULT '',
    model            text,
    created_at       timestamptz NOT NULL DEFAULT now(),
    CHECK ((outcome = 'RECOMMENDED') = (recommendation IS NOT NULL))
);
CREATE INDEX reviews_newest ON auditor.reviews (created_at);
CREATE INDEX reviews_waiting ON auditor.reviews (created_at) WHERE outcome = 'WAITS_FOR_PERSON';

GRANT SELECT, INSERT ON auditor.reviews TO sentinel_auditor; -- it can add a result, not change one
GRANT SELECT ON auditor.reviews TO sentinel_dashboard;

-- Blocks first, then challenges. Postgres fills in the columns that are worked out, also for records that wait already.
ALTER TABLE auditor.review_queue
    ADD COLUMN event_id    text,
    ADD COLUMN user_id     text NOT NULL GENERATED ALWAYS AS (coalesce(payload #>> '{actor,user_id}', '')) STORED,
    ADD COLUMN priority    smallint NOT NULL GENERATED ALWAYS AS (
        CASE payload #>> '{sentinel_analysis,decision}' WHEN 'BLOCK' THEN 1 WHEN 'CHALLENGE' THEN 2 ELSE 3 END) STORED,
    ADD COLUMN tries       smallint NOT NULL DEFAULT 0,
    ADD COLUMN not_before  timestamptz NOT NULL DEFAULT now();
UPDATE auditor.review_queue SET event_id = coalesce(payload->>'event_id', 'unknown_' || id);
ALTER TABLE auditor.review_queue ALTER COLUMN event_id SET NOT NULL;
CREATE INDEX review_queue_order ON auditor.review_queue (priority, id);

CREATE OR REPLACE FUNCTION auditor.queue_review() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
BEGIN
    INSERT INTO auditor.review_queue (event_id, payload) VALUES (NEW.event_id, NEW.payload);
    RETURN NULL;
END
$$;

DROP TRIGGER queue_review ON engine.audit_logs;
CREATE TRIGGER queue_review AFTER INSERT ON engine.audit_logs
    FOR EACH ROW WHEN (NEW.needs_review) EXECUTE FUNCTION auditor.queue_review();
