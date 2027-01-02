-- Every row belongs to one app, and Postgres checks that a second time (issue 44, FR-003, D-082). What is there already becomes the first app's.
-- No link to engine.apps: Postgres would lock the app's one row for every record, and the rule below lets the engine write only the app it serves.

DO $$
DECLARE
    t text;
BEGIN
    FOREACH t IN ARRAY ARRAY['engine.user_context', 'engine.user_behavior_models', 'engine.user_behavior_models_before_proof', 'engine.audit_logs',
                             'engine.blocks', 'auditor.review_queue', 'auditor.reviews', 'auditor.agent_traces'] LOOP
        EXECUTE format('ALTER TABLE %s ADD COLUMN app text NOT NULL DEFAULT ''first''', t);
        EXECUTE format('ALTER TABLE %s ALTER COLUMN app DROP DEFAULT', t); -- from now on whoever writes has to name the app
        EXECUTE format('ALTER TABLE %s ENABLE ROW LEVEL SECURITY', t); -- without a rule for its login, nobody but the owner sees a row
    END LOOP;

    -- The engine sees and writes only the app that it set for this transaction (engine/persistence/database.py), and nothing when it set none
    FOREACH t IN ARRAY ARRAY['engine.user_context', 'engine.user_behavior_models', 'engine.audit_logs', 'engine.blocks'] LOOP
        EXECUTE format('CREATE POLICY one_app ON %s TO sentinel_engine USING (app = current_setting(''sentinel.app'', true)) '
                       'WITH CHECK (app = current_setting(''sentinel.app'', true))', t);
    END LOOP;

    -- One auditor reviews for all apps, and one admin sees all (D-083). What each may do stays a matter of its rights
    FOREACH t IN ARRAY ARRAY['auditor.review_queue', 'auditor.reviews', 'auditor.agent_traces'] LOOP
        EXECUTE format('CREATE POLICY auditor_all_apps ON %s TO sentinel_auditor USING (true) WITH CHECK (true)', t);
    END LOOP;
    FOREACH t IN ARRAY ARRAY['engine.audit_logs', 'auditor.reviews', 'auditor.agent_traces'] LOOP
        EXECUTE format('CREATE POLICY dashboard_all_apps ON %s FOR SELECT TO sentinel_dashboard USING (true)', t);
    END LOOP;
END
$$;

-- The same user name in two apps is two people
ALTER TABLE engine.user_context DROP CONSTRAINT user_context_pkey, ADD PRIMARY KEY (app, user_id);
ALTER TABLE engine.user_behavior_models DROP CONSTRAINT user_behavior_models_pkey, ADD PRIMARY KEY (app, user_id, model_type);
ALTER TABLE engine.user_behavior_models_before_proof DROP CONSTRAINT user_behavior_models_before_proof_pkey, ADD PRIMARY KEY (app, user_id, model_type);
DROP INDEX engine.blocks_session, engine.blocks_device;
CREATE INDEX blocks_session ON engine.blocks (app, session_id);
CREATE INDEX blocks_device ON engine.blocks (app, user_id, device_id, created_at);

-- A lifted block no longer counts. Nothing can set this yet: how a person lifts a block comes with issue 4 of M2a (D-086)
ALTER TABLE engine.blocks ADD COLUMN lifted_at timestamptz;

-- The queue gets the app from the record's row, never from what the record says
CREATE OR REPLACE FUNCTION auditor.queue_review() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
BEGIN
    INSERT INTO auditor.review_queue (app, event_id, payload) VALUES (NEW.app, NEW.event_id, NEW.payload);
    RETURN NULL;
END
$$;

-- As in 0011, and now a session, a user and a proof of another app don't count
CREATE OR REPLACE FUNCTION auditor.new_device_proven(asked text) RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = '' AS $$
    WITH this AS (
        SELECT id, app, payload #>> '{actor,session_id}' AS session, payload #>> '{actor,user_id}' AS person
        FROM engine.audit_logs WHERE event_id = asked
    ), of_session AS MATERIALIZED (
        SELECT l.id, l.payload #>> '{sentinel_analysis,decision}' AS decision,
            l.payload #> '{sentinel_analysis,anomaly_vectors}' ? 'unknown_device' AS new_device
        FROM engine.audit_logs l JOIN this
            ON l.payload #>> '{actor,session_id}' = this.session AND l.payload #>> '{actor,user_id}' = this.person AND l.app = this.app
    )
    SELECT EXISTS (
        SELECT FROM this
            JOIN of_session question ON question.id <= this.id AND question.decision = 'CHALLENGE' AND question.new_device
            JOIN of_session answer ON answer.id >= this.id AND answer.id > question.id AND answer.decision = 'ALLOW'
    ) AND NOT EXISTS (SELECT FROM of_session WHERE decision = 'BLOCK')
$$;

-- As in 0012, and only a block of the record's own app
CREATE OR REPLACE FUNCTION auditor.block_reason(asked text) RETURNS text
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = '' AS $$
    SELECT b.reason FROM engine.blocks b JOIN engine.audit_logs l ON l.event_id = b.event_id AND l.app = b.app WHERE b.event_id = asked
$$;
