-- One schema and one login per service (D-014, D-017). A login reaches only what later migrations grant it.
-- Passwords are not here: db/migrate.py sets them from the environment.

CREATE EXTENSION IF NOT EXISTS vector;

-- Logins belong to the whole Postgres server, not to one database, so they may exist already.
DO $$
DECLARE
    service text;
BEGIN
    EXECUTE format('REVOKE ALL ON DATABASE %I FROM PUBLIC', current_database());
    FOREACH service IN ARRAY ARRAY['engine', 'auditor', 'dashboard'] LOOP
        IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'sentinel_' || service) THEN
            EXECUTE format('CREATE ROLE %I LOGIN', 'sentinel_' || service);
        END IF;
        EXECUTE format('GRANT CONNECT ON DATABASE %I TO %I', current_database(), 'sentinel_' || service);
        EXECUTE format('CREATE SCHEMA %I', service);
        EXECUTE format('GRANT USAGE ON SCHEMA %I TO %I', service, 'sentinel_' || service);
    END LOOP;
END
$$;
