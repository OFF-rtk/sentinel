-- New audit records wait here until the auditor takes them. This replaces the hosted database's webhook (D-045).
-- A trigger fills it, so the engine's own login still only adds its record.

CREATE TABLE auditor.review_queue (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    payload     jsonb NOT NULL,
    created_at  timestamptz NOT NULL DEFAULT now()
);

-- SECURITY DEFINER: runs with the rights of the table's owner, because the engine may not write here itself.
CREATE FUNCTION auditor.queue_review() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
BEGIN
    INSERT INTO auditor.review_queue (payload) VALUES (NEW.payload);
    RETURN NULL;
END
$$;
REVOKE EXECUTE ON FUNCTION auditor.queue_review() FROM PUBLIC;

CREATE TRIGGER queue_review AFTER INSERT ON engine.audit_logs
    FOR EACH ROW EXECUTE FUNCTION auditor.queue_review();

GRANT SELECT, UPDATE, DELETE ON auditor.review_queue TO sentinel_auditor; -- UPDATE: needed to lock a row while taking it
