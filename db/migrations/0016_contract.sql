-- What the contract /v1 needs (issue 52, D-094 to D-098): settings per app, test keys, reports, and in each record which settings and model were used.
-- 0015 is left free for fixes of issue 44.

-- A test key gets fixed answers and reaches nothing of the app (engine/v1/trial.py)
ALTER TABLE engine.app_keys ADD COLUMN test boolean NOT NULL DEFAULT false;

CREATE FUNCTION engine.add_test_key(for_app text, new_hash bytea) RETURNS bigint
LANGUAGE sql SET search_path = '' AS $$
    INSERT INTO engine.app_keys (app, key_hash, test) VALUES (for_app, new_hash, true) RETURNING id
$$;

-- As in 0013, and a test key changes nothing either: with one in .env, every real login of the first app would get a fixed answer
CREATE OR REPLACE FUNCTION engine.use_key_from_settings(new_hash bytea) RETURNS text
LANGUAGE plpgsql SET search_path = '' AS $$
DECLARE
    known engine.app_keys;
BEGIN
    SELECT * INTO known FROM engine.app_keys WHERE key_hash = new_hash;
    IF known.app <> 'first' THEN RETURN 'of another app'; END IF;
    IF known.revoked_at IS NOT NULL THEN RETURN 'revoked'; END IF;
    IF known.test THEN RETURN 'for tests'; END IF;
    INSERT INTO engine.app_keys (app, key_hash, from_settings) VALUES ('first', new_hash, true) ON CONFLICT (key_hash) DO UPDATE SET from_settings = true;
    UPDATE engine.app_keys SET revoked_at = now() WHERE from_settings AND revoked_at IS NULL AND key_hash <> new_hash;
    RETURN CASE WHEN FOUND THEN 'replaced' ELSE 'fine' END;
END
$$;

-- What is wrong with an app's settings, or NULL. The rules are those of docs/api/settings.md, and they are only here.
CREATE FUNCTION engine.settings_problem(given jsonb) RETURNS text
LANGUAGE plpgsql IMMUTABLE SET search_path = '' AS $$
DECLARE
    named text;
    rules jsonb;
    plain text; -- as the auditor compares names: 'Log-in' and 'login' are the same to it
    seen text[] := '{}';
BEGIN
    IF given IS NULL OR jsonb_typeof(given) <> 'object' OR jsonb_typeof(given -> 'actions') IS DISTINCT FROM 'object' OR given - 'actions' <> '{}'
        OR given -> 'actions' = '{}' THEN
        RETURN 'The settings are one object with "actions", which names at least one action and nothing else';
    END IF;
    FOR named, rules IN SELECT key, value FROM jsonb_each(given -> 'actions') LOOP
        IF named !~ '^[A-Za-z][A-Za-z0-9 _-]{0,59}$' THEN
            RETURN 'The name of an action starts with a letter, and has at most 60 letters, digits, spaces, "_" and "-"';
        END IF;
        plain := regexp_replace(lower(named), '[^a-z0-9]', '', 'g');
        IF plain = 'login' AND named <> 'login' THEN
            RETURN format('"%s" looks like the login. That one is called "login"', named);
        END IF;
        IF plain = ANY (seen) THEN
            RETURN format('Another action is spelled almost alike: "%s"', named);
        END IF;
        seen := seen || plain;
        IF jsonb_typeof(rules) <> 'object' THEN
            RETURN format('"%s" needs strictness, without_answer and proofs', named);
        END IF;
        IF NOT rules ?& ARRAY['strictness', 'without_answer', 'proofs'] OR rules - ARRAY['strictness', 'without_answer', 'proofs'] <> '{}' THEN
            RETURN format('"%s" needs strictness, without_answer and proofs, and nothing else', named);
        END IF;
        IF rules -> 'strictness' NOT IN ('"strict"', '"normal"', '"relaxed"') THEN
            RETURN format('"%s": strictness is strict, normal or relaxed', named);
        END IF;
        IF rules -> 'without_answer' NOT IN ('"ask_for_proof"', '"hold"', '"go_on"') THEN
            RETURN format('"%s": without_answer is ask_for_proof, hold or go_on', named);
        END IF;
        IF jsonb_typeof(rules -> 'proofs') <> 'array' OR rules -> 'proofs' = '[]' OR NOT rules -> 'proofs' <@ '["code", "email", "passkey"]' THEN
            RETURN format('"%s": proofs is a list with at least one of code, email and passkey', named);
        END IF;
    END LOOP;
    RETURN NULL;
END
$$;

-- Every version stays, because records name the one they were made with
CREATE TABLE engine.app_settings (
    app         text NOT NULL REFERENCES engine.apps,
    number      integer NOT NULL,
    settings    jsonb NOT NULL CHECK (engine.settings_problem(settings) IS NULL),
    created_at  timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (app, number)
);

-- Gives the new number. The app's row is locked, so two at once get two numbers
CREATE FUNCTION engine.add_settings(for_app text, given jsonb) RETURNS integer
LANGUAGE plpgsql SET search_path = '' AS $$
DECLARE
    problem text := engine.settings_problem(given);
    new_number integer;
BEGIN
    IF problem IS NOT NULL THEN
        RAISE EXCEPTION USING ERRCODE = 'invalid_parameter_value', MESSAGE = problem;
    END IF;
    PERFORM FROM engine.apps WHERE app = for_app FOR UPDATE;
    INSERT INTO engine.app_settings (app, number, settings)
        SELECT for_app, coalesce(max(number), 0) + 1, given FROM engine.app_settings WHERE app = for_app RETURNING number INTO new_number;
    RETURN new_number;
END
$$;

REVOKE EXECUTE ON FUNCTION engine.add_test_key(text, bytea), engine.settings_problem(jsonb), engine.add_settings(text, jsonb) FROM PUBLIC;

-- Read together with the keys, before the app is known. It holds no secret
ALTER TABLE engine.app_settings ENABLE ROW LEVEL SECURITY;
CREATE POLICY engine_reads_all ON engine.app_settings FOR SELECT TO sentinel_engine USING (true);
GRANT SELECT ON engine.app_settings TO sentinel_engine;

-- What an app reported: the login worked, the code was right, it was fraud (FR-008). Issue 5 of M2a has to delete these like records.
CREATE TABLE engine.outcomes (
    id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    app          text NOT NULL,
    report       text NOT NULL, -- the app's own number for it. Sent twice, it counts once
    fingerprint  bytea NOT NULL,
    outcome      text NOT NULL,
    user_id      text, -- NULL: a name that the app doesn't know
    session_id   text,
    reference    text, -- the event_id of a record. No link: the check of one would also find records of other apps
    action       text,
    proof        text,
    did          text,
    created_at   timestamptz NOT NULL DEFAULT now(),
    UNIQUE (app, report)
);
ALTER TABLE engine.outcomes ENABLE ROW LEVEL SECURITY;
CREATE POLICY one_app ON engine.outcomes TO sentinel_engine USING (app = current_setting('sentinel.app', true))
    WITH CHECK (app = current_setting('sentinel.app', true));
GRANT INSERT, SELECT (app, report, fingerprint) ON engine.outcomes TO sentinel_engine; -- only whether a report came before

-- Beside the record, whose own form is frozen (FR-017). NULL: asked at an old address; no typing was compared with a learned model
ALTER TABLE engine.audit_logs ADD COLUMN settings_number integer, ADD COLUMN typing_model_version integer;

-- As in 0014, and for a question of /v1 only an ALLOW of the same action counts. There an action may take a weaker proof than another one,
-- so an ALLOW for "language" after an email code doesn't say that the login's device was proven.
CREATE OR REPLACE FUNCTION auditor.new_device_proven(asked text) RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = '' AS $$
    WITH this AS (
        SELECT id, app, settings_number, payload #>> '{action_context,action_type}' AS action, payload #>> '{actor,session_id}' AS session, payload #>> '{actor,user_id}' AS person
        FROM engine.audit_logs WHERE event_id = asked
    ), of_session AS MATERIALIZED (
        SELECT l.id, l.payload #>> '{action_context,action_type}' AS action, l.payload #>> '{sentinel_analysis,decision}' AS decision,
            l.payload #> '{sentinel_analysis,anomaly_vectors}' ? 'unknown_device' AS new_device
        FROM engine.audit_logs l JOIN this
            ON l.payload #>> '{actor,session_id}' = this.session AND l.payload #>> '{actor,user_id}' = this.person AND l.app = this.app
    )
    SELECT EXISTS (
        SELECT FROM this
            JOIN of_session question ON question.id <= this.id AND question.decision = 'CHALLENGE' AND question.new_device
            JOIN of_session answer ON answer.id >= this.id AND answer.id > question.id AND answer.decision = 'ALLOW'
                AND (this.settings_number IS NULL OR answer.action = this.action)
    ) AND NOT EXISTS (SELECT FROM of_session WHERE decision = 'BLOCK')
$$;
