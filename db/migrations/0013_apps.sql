-- Apps, their keys and their limits (issue 44, D-082, D-085). M1 had one key in .env: it becomes the first app's, see db/migrate.py.
-- Only the functions below change these tables. Today the admin's command calls them (db/apps.py); a screen can call the same ones later.

CREATE TABLE engine.apps (
    app                   text PRIMARY KEY CHECK (app ~ '^[a-z][a-z0-9-]{0,39}$'), -- it starts every Redis name, so no colon
    behaviour_per_second  integer NOT NULL DEFAULT 300 CHECK (behaviour_per_second > 0),
    questions_per_second  integer NOT NULL DEFAULT 50 CHECK (questions_per_second > 0),
    sessions_per_second   integer NOT NULL DEFAULT 20 CHECK (sessions_per_second > 0), -- new ones
    created_at            timestamptz NOT NULL DEFAULT now(),
    limits_set_at         timestamptz
);

CREATE TABLE engine.app_keys (
    id             bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    app            text NOT NULL REFERENCES engine.apps,
    key_hash       bytea NOT NULL UNIQUE CHECK (length(key_hash) = 32), -- SHA-256. The key itself is stored nowhere
    from_settings  boolean NOT NULL DEFAULT false, -- the one in .env
    created_at     timestamptz NOT NULL DEFAULT now(),
    revoked_at     timestamptz
);

INSERT INTO engine.apps (app) VALUES ('first');

CREATE FUNCTION engine.add_app(new_app text) RETURNS void
LANGUAGE sql SET search_path = '' AS $$
    INSERT INTO engine.apps (app) VALUES (new_app)
$$;

CREATE FUNCTION engine.add_key(for_app text, new_hash bytea) RETURNS bigint
LANGUAGE sql SET search_path = '' AS $$
    INSERT INTO engine.app_keys (app, key_hash) VALUES (for_app, new_hash) RETURNING id
$$;

-- False when there is no such key, or it was revoked before
CREATE FUNCTION engine.revoke_key(key_id bigint) RETURNS boolean
LANGUAGE sql SET search_path = '' AS $$
    WITH done AS (UPDATE engine.app_keys SET revoked_at = now() WHERE id = key_id AND revoked_at IS NULL RETURNING id)
    SELECT EXISTS (SELECT FROM done)
$$;

-- A limit that is NULL stays as it is. False when there is no such app
CREATE FUNCTION engine.set_limits(for_app text, behaviour integer, questions integer, sessions integer) RETURNS boolean
LANGUAGE sql SET search_path = '' AS $$
    WITH done AS (
        UPDATE engine.apps SET behaviour_per_second = coalesce(behaviour, behaviour_per_second), questions_per_second = coalesce(questions, questions_per_second),
            sessions_per_second = coalesce(sessions, sessions_per_second), limits_set_at = now()
        WHERE app = for_app RETURNING app)
    SELECT EXISTS (SELECT FROM done)
$$;

-- The key in .env belongs to the first app. Another one there takes the place of the one before, as in M1.
-- One that was revoked, or that belongs to another app, changes nothing: else the first app would be left without a key.
-- Says what the admin has to hear: 'revoked', 'of another app', 'replaced', or 'fine'.
CREATE FUNCTION engine.use_key_from_settings(new_hash bytea) RETURNS text
LANGUAGE plpgsql SET search_path = '' AS $$
DECLARE
    known engine.app_keys;
BEGIN
    SELECT * INTO known FROM engine.app_keys WHERE key_hash = new_hash;
    IF known.app <> 'first' THEN RETURN 'of another app'; END IF;
    IF known.revoked_at IS NOT NULL THEN RETURN 'revoked'; END IF;
    -- A key made by the command counts as one of .env from now on: else it would go on working after another one took its place
    INSERT INTO engine.app_keys (app, key_hash, from_settings) VALUES ('first', new_hash, true) ON CONFLICT (key_hash) DO UPDATE SET from_settings = true;
    UPDATE engine.app_keys SET revoked_at = now() WHERE from_settings AND revoked_at IS NULL AND key_hash <> new_hash;
    RETURN CASE WHEN FOUND THEN 'replaced' ELSE 'fine' END;
END
$$;

REVOKE EXECUTE ON FUNCTION engine.add_app(text), engine.add_key(text, bytea), engine.revoke_key(bigint),
    engine.set_limits(text, integer, integer, integer), engine.use_key_from_settings(bytea) FROM PUBLIC;

-- The engine looks a key up before it knows the app, so it may read all rows. It can change none.
ALTER TABLE engine.apps ENABLE ROW LEVEL SECURITY;
ALTER TABLE engine.app_keys ENABLE ROW LEVEL SECURITY;
CREATE POLICY engine_reads_all ON engine.apps FOR SELECT TO sentinel_engine USING (true);
CREATE POLICY engine_reads_all ON engine.app_keys FOR SELECT TO sentinel_engine USING (true);
GRANT SELECT ON engine.apps, engine.app_keys TO sentinel_engine;
