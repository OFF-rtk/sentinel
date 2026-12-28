-- A person has the last word (issue 54, FR-016, SC-008, D-086): a verdict on a case, lifting a block, and who looked.
-- Each row names the person by their email, so it still says who it was when the account is gone. The dashboard can add rows, and change none.

-- Compared with the AI's recommendation, so it uses the same two words. The first verdict stays
CREATE TABLE dashboard.verdicts (
    event_id   text PRIMARY KEY,
    app        text NOT NULL,
    verdict    text NOT NULL CHECK (verdict IN ('ALLOW', 'BLOCK')),
    reason     text NOT NULL CHECK (reason ~ '\S' AND length(reason) <= 500),
    analyst    text NOT NULL,
    judged_at  timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE dashboard.looks (
    id         bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_id   text NOT NULL,
    app        text NOT NULL,
    analyst    text NOT NULL,
    looked_at  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX looks_case ON dashboard.looks (event_id, looked_at);

CREATE TABLE dashboard.lifts (
    event_id   text PRIMARY KEY, -- of the block, so none is lifted twice
    app        text NOT NULL,
    reason     text NOT NULL CHECK (reason ~ '\S' AND length(reason) <= 500),
    analyst    text NOT NULL,
    lifted_at  timestamptz NOT NULL DEFAULT now()
);

GRANT SELECT, INSERT ON dashboard.verdicts, dashboard.looks TO sentinel_dashboard;
GRANT SELECT ON dashboard.lifts TO sentinel_dashboard;

-- Whether a case has a block, and until when. Whose it is stands in the record
GRANT SELECT (app, event_id, session_id, reason, created_at, ends_at, lifted_at) ON engine.blocks TO sentinel_dashboard;
CREATE POLICY dashboard_all_apps ON engine.blocks FOR SELECT TO sentinel_dashboard USING (true);

-- The only way to lift a block. It checks the admin's login itself, so a mistake in a page or a route lifts nothing.
-- Whoever controls the dashboard's server could still use somebody's open login: D-086 is about that.
-- Says what happened: 'lifted', or why not: 'no_login', 'no_reason', 'no_block', 'lifted_before', 'over'.
CREATE FUNCTION dashboard.lift_block(login text, event text, why text) RETURNS text
LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
DECLARE
    person text;
    of_app text;
BEGIN
    SELECT u.email INTO person FROM dashboard.sessions s JOIN dashboard.users u ON u.id = s.user_id
    WHERE s.token = login AND s.expires_at > now() AND u.role = 'admin';
    IF person IS NULL THEN RETURN 'no_login'; END IF;
    IF why IS NULL OR why !~ '\S' OR length(why) > 500 THEN RETURN 'no_reason'; END IF;

    -- A second person waits here for the first, and then finds it lifted. After its hour a block still makes the device strict, until it is
    -- 24 hours old (STRICT_FOR in engine/persistence/audit_logger.py)
    UPDATE engine.blocks SET lifted_at = now() WHERE event_id = event AND lifted_at IS NULL AND created_at > now() - interval '24 hours'
    RETURNING app INTO of_app;
    IF NOT FOUND THEN
        RETURN coalesce((SELECT CASE WHEN lifted_at IS NULL THEN 'over' ELSE 'lifted_before' END FROM engine.blocks WHERE event_id = event), 'no_block');
    END IF;
    INSERT INTO dashboard.lifts (event_id, app, reason, analyst) VALUES (event, of_app, why, person);
    RETURN 'lifted';
END
$$;
REVOKE EXECUTE ON FUNCTION dashboard.lift_block(text, text, text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION dashboard.lift_block(text, text, text) TO sentinel_dashboard;
