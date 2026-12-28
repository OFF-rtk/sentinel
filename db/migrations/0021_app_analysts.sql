-- Each app's own analysts (issue 59, system spec FR-019, D-037, D-124 to D-127). They see, judge and lift only the cases of their apps.
-- The dashboard names the visitor's open login for each transaction (`sentinel.login`), and the rules below look up whose it is. It can't just say a name or
-- an app: a query that names no login, or one that has ended, gets no row.

-- "viewer" could log in and see nothing. That is an analyst without an app, so one word is enough
UPDATE dashboard.users SET role = 'analyst' WHERE role = 'viewer';
ALTER TABLE dashboard.users ALTER COLUMN role SET DEFAULT 'analyst';
-- Only the functions below add, change or remove a person. The login library reads them
REVOKE INSERT, UPDATE, DELETE ON dashboard.users FROM sentinel_dashboard;

-- No service may read or change these two: only the functions below do
CREATE TABLE dashboard.app_analysts (
    user_id  uuid NOT NULL REFERENCES dashboard.users ON DELETE CASCADE,
    app      text NOT NULL REFERENCES engine.apps ON DELETE CASCADE,
    PRIMARY KEY (user_id, app)
);
CREATE TABLE dashboard.invitations (
    user_id     uuid PRIMARY KEY REFERENCES dashboard.users ON DELETE CASCADE, -- so a new link takes the place of the one before
    token_hash  bytea NOT NULL UNIQUE CHECK (length(token_hash) = 32), -- SHA-256. The link itself is stored nowhere
    ends_at     timestamptz NOT NULL
);

-- The one place in the database that says who a login is and what they may see. No row: there is no such login, or it has ended
-- ROWS 1: otherwise Postgres expects 1,000, and an analyst's long waiting list takes about 4 times as long
CREATE FUNCTION dashboard.who_is(login text) RETURNS TABLE (email text, all_apps boolean, apps text[])
LANGUAGE sql STABLE ROWS 1 SECURITY DEFINER SET search_path = '' AS $$
    SELECT u.email, u.role = 'admin',
        ARRAY(SELECT a.app FROM dashboard.app_analysts a WHERE a.user_id = u.id AND u.role = 'analyst' ORDER BY a.app)
    FROM dashboard.sessions s JOIN dashboard.users u ON u.id = s.user_id
    WHERE s.token = login AND s.expires_at > now()
$$;

-- The same for the login that this transaction was opened for
CREATE FUNCTION dashboard.who_asks() RETURNS TABLE (email text, all_apps boolean, apps text[])
LANGUAGE sql STABLE ROWS 1 SECURITY DEFINER SET search_path = '' AS $$
    SELECT * FROM dashboard.who_is(current_setting('sentinel.login', true))
$$;

-- As in 0019, but it asks who_is()
CREATE OR REPLACE FUNCTION dashboard.admin_of(login text) RETURNS text
LANGUAGE sql STABLE SET search_path = '' AS $$
    SELECT email FROM dashboard.who_is(login) WHERE all_apps
$$;

-- Postgres's own check of what the dashboard reads and writes. Each (SELECT ...) is asked once per query, not once per row
DO $$
DECLARE
    of_their_apps constant text := '((SELECT all_apps FROM dashboard.who_asks()) OR app IN (SELECT unnest(apps) FROM dashboard.who_asks()))';
    t text;
BEGIN
    FOREACH t IN ARRAY ARRAY['engine.audit_logs', 'engine.blocks', 'auditor.reviews', 'auditor.agent_traces'] LOOP
        EXECUTE format('DROP POLICY dashboard_all_apps ON %s', t);
    END LOOP;
    FOREACH t IN ARRAY ARRAY['dashboard.verdicts', 'dashboard.looks', 'dashboard.lifts'] LOOP
        EXECUTE format('ALTER TABLE %s ENABLE ROW LEVEL SECURITY', t);
    END LOOP;
    FOREACH t IN ARRAY ARRAY['engine.audit_logs', 'engine.blocks', 'auditor.reviews', 'auditor.agent_traces', 'dashboard.verdicts', 'dashboard.looks', 'dashboard.lifts'] LOOP
        EXECUTE format('CREATE POLICY dashboard_their_apps ON %s FOR SELECT TO sentinel_dashboard USING %s', t, of_their_apps);
    END LOOP;
    -- Only in the own name
    FOREACH t IN ARRAY ARRAY['dashboard.verdicts', 'dashboard.looks'] LOOP
        EXECUTE format('CREATE POLICY dashboard_own_name ON %s FOR INSERT TO sentinel_dashboard WITH CHECK (analyst = (SELECT email FROM dashboard.who_asks()) AND %s)', t, of_their_apps);
    END LOOP;
END
$$;

-- The newest records of one app, without reading those of all others
CREATE INDEX audit_logs_app_newest ON engine.audit_logs (app, created_at DESC);

-- As in 0019, but an analyst lifts the blocks of their apps too. A block of another app is 'no_block', like one that doesn't exist
CREATE OR REPLACE FUNCTION dashboard.lift_block(login text, event text, why text) RETURNS text
LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
DECLARE
    person record;
    of_app text;
BEGIN
    SELECT * INTO person FROM dashboard.who_is(login) WHERE all_apps OR cardinality(apps) > 0;
    IF NOT FOUND THEN RETURN 'no_login'; END IF;
    IF why IS NULL OR why !~ '\S' OR length(why) > 500 THEN RETURN 'no_reason'; END IF;

    -- A second person waits here for the first, and then finds it lifted. After its hour a block still makes the device strict, until it is
    -- 24 hours old (STRICT_FOR in engine/persistence/audit_logger.py)
    UPDATE engine.blocks SET lifted_at = now() WHERE event_id = event AND lifted_at IS NULL AND created_at > now() - interval '24 hours'
        AND (person.all_apps OR app = ANY (person.apps))
    RETURNING app INTO of_app;
    IF NOT FOUND THEN
        RETURN coalesce((SELECT CASE WHEN lifted_at IS NULL THEN 'over' ELSE 'lifted_before' END FROM engine.blocks
            WHERE event_id = event AND (person.all_apps OR app = ANY (person.apps))), 'no_block');
    END IF;
    INSERT INTO dashboard.lifts (event_id, app, reason, analyst) VALUES (event, of_app, why, person.email);
    RETURN 'lifted';
END
$$;

-- Who may see an app stands in its list of changes (D-117). Beside numbers, "details" now holds the email of that person
CREATE FUNCTION dashboard.note_analyst_change() RETURNS trigger
LANGUAGE plpgsql SET search_path = '' AS $$
DECLARE
    changed dashboard.app_analysts := CASE TG_OP WHEN 'INSERT' THEN NEW ELSE OLD END;
BEGIN
    INSERT INTO dashboard.app_changes (app, what, details, analyst) VALUES (changed.app, CASE TG_OP WHEN 'INSERT' THEN 'analyst_added' ELSE 'analyst_removed' END,
        jsonb_build_object('person', (SELECT email FROM dashboard.users WHERE id = changed.user_id)), nullif(current_setting('sentinel.person', true), ''));
    RETURN NULL;
END
$$;
CREATE TRIGGER note_change AFTER INSERT OR DELETE ON dashboard.app_analysts FOR EACH ROW EXECUTE FUNCTION dashboard.note_analyst_change();

-- What the admin's screen for people calls. As in 0019: each finds the admin's open login itself, and says in "result" what happened

CREATE FUNCTION dashboard.list_people(login text) RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = '' AS $$
BEGIN
    IF dashboard.admin_of(login) IS NULL THEN RETURN '{"result": "no_login"}'; END IF;
    RETURN jsonb_build_object('result', 'ok',
        'apps', (SELECT coalesce(jsonb_agg(app ORDER BY app), '[]') FROM engine.apps),
        'people', (SELECT coalesce(jsonb_agg(jsonb_build_object('id', u.id, 'email', u.email, 'role', u.role,
                'apps', (SELECT coalesce(jsonb_agg(a.app ORDER BY a.app), '[]') FROM dashboard.app_analysts a WHERE a.user_id = u.id),
                'invited_until', i.ends_at,
                'can_log_in', EXISTS (SELECT FROM dashboard.accounts c WHERE c.user_id = u.id)) ORDER BY u.role, u.email), '[]')
            FROM dashboard.users u LEFT JOIN dashboard.invitations i ON i.user_id = u.id));
END
$$;

-- A new analyst with their apps and a link, or nothing at all
CREATE FUNCTION dashboard.invite(login text, new_email text, for_apps text[], new_hash bytea) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
DECLARE
    address text := lower(btrim(new_email)); -- the login ignores case too
    person uuid;
    ends timestamptz := now() + interval '3 days';
BEGIN
    IF NOT dashboard.acts_as_admin(login) THEN RETURN '{"result": "no_login"}'; END IF;
    IF address IS NULL OR length(address) > 254 OR address !~ '^[^\s@]+@[^\s@]+$' THEN RETURN '{"result": "bad_email"}'; END IF;
    INSERT INTO dashboard.users (email, role) VALUES (address, 'analyst') RETURNING id INTO person;
    INSERT INTO dashboard.app_analysts (user_id, app) SELECT DISTINCT person, unnest(for_apps);
    INSERT INTO dashboard.invitations (user_id, token_hash, ends_at) VALUES (person, new_hash, ends);
    RETURN jsonb_build_object('result', 'invited', 'ends_at', ends);
EXCEPTION
    WHEN unique_violation THEN RETURN '{"result": "known_email"}';
    WHEN foreign_key_violation THEN RETURN '{"result": "no_app"}';
END
$$;

-- For somebody who hasn't chosen a password yet. Else a link would be a second way to an account that is in use
CREATE FUNCTION dashboard.new_link(login text, person uuid, new_hash bytea) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
DECLARE
    ends timestamptz := now() + interval '3 days';
BEGIN
    IF NOT dashboard.acts_as_admin(login) THEN RETURN '{"result": "no_login"}'; END IF;
    PERFORM FROM dashboard.users WHERE id = person AND role = 'analyst' FOR UPDATE;
    IF NOT FOUND THEN RETURN '{"result": "no_person"}'; END IF;
    IF EXISTS (SELECT FROM dashboard.accounts WHERE user_id = person) THEN RETURN '{"result": "has_password"}'; END IF;
    INSERT INTO dashboard.invitations (user_id, token_hash, ends_at) VALUES (person, new_hash, ends)
        ON CONFLICT (user_id) DO UPDATE SET token_hash = excluded.token_hash, ends_at = excluded.ends_at;
    RETURN jsonb_build_object('result', 'invited', 'ends_at', ends);
END
$$;

-- One app at a time, so that a page that has been open for long can't give back what somebody else took away
CREATE FUNCTION dashboard.assign_app(login text, person uuid, for_app text, may boolean) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
BEGIN
    IF NOT dashboard.acts_as_admin(login) THEN RETURN '{"result": "no_login"}'; END IF;
    PERFORM FROM dashboard.users WHERE id = person AND role = 'analyst' FOR UPDATE;
    IF NOT FOUND THEN RETURN '{"result": "no_person"}'; END IF;
    IF may IS NULL THEN RETURN '{"result": "bad_value"}'; END IF; -- neither yes nor no
    IF may THEN
        INSERT INTO dashboard.app_analysts (user_id, app) VALUES (person, for_app) ON CONFLICT DO NOTHING;
    ELSE
        DELETE FROM dashboard.app_analysts WHERE user_id = person AND app = for_app;
    END IF;
    RETURN '{"result": "saved"}';
EXCEPTION
    WHEN foreign_key_violation THEN RETURN '{"result": "no_app"}';
END
$$;

-- Their logins, password, apps and invitation go too. What they did keeps their email. Not for an admin: nobody can lock everybody out here
CREATE FUNCTION dashboard.remove_person(login text, person uuid) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
BEGIN
    IF NOT dashboard.acts_as_admin(login) THEN RETURN '{"result": "no_login"}'; END IF;
    PERFORM FROM dashboard.users WHERE id = person AND role <> 'admin' FOR UPDATE;
    IF NOT FOUND THEN RETURN '{"result": "no_person"}'; END IF;
    DELETE FROM dashboard.app_analysts WHERE user_id = person; -- first, while the note can still name them
    DELETE FROM dashboard.users WHERE id = person;
    RETURN '{"result": "removed"}';
END
$$;

-- The two that need no login: whoever has the link is the person it was made for

CREATE FUNCTION dashboard.open_invitation(given bytea) RETURNS jsonb
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = '' AS $$
    SELECT coalesce((
        SELECT jsonb_build_object('result', 'open', 'email', u.email, 'apps', (SELECT coalesce(jsonb_agg(a.app ORDER BY a.app), '[]') FROM dashboard.app_analysts a WHERE a.user_id = u.id))
        FROM dashboard.invitations i JOIN dashboard.users u ON u.id = i.user_id
        WHERE i.token_hash = given AND i.ends_at > now() AND NOT EXISTS (SELECT FROM dashboard.accounts c WHERE c.user_id = u.id)), '{"result": "no_invitation"}')
$$;

-- Uses the link up. Two at the same moment: the second waits, and then finds none. It never replaces a password
CREATE FUNCTION dashboard.accept_invitation(given bytea, password_hash text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
DECLARE
    person uuid;
BEGIN
    DELETE FROM dashboard.invitations WHERE token_hash = given AND ends_at > now() RETURNING user_id INTO person;
    IF NOT FOUND THEN RETURN '{"result": "no_invitation"}'; END IF;
    INSERT INTO dashboard.accounts (user_id, account_id, provider_id, password) VALUES (person, person::text, 'credential', password_hash) ON CONFLICT DO NOTHING;
    RETURN jsonb_build_object('result', CASE WHEN FOUND THEN 'accepted' ELSE 'no_invitation' END);
END
$$;

REVOKE EXECUTE ON FUNCTION dashboard.who_is(text), dashboard.who_asks(), dashboard.note_analyst_change(), dashboard.list_people(text), dashboard.invite(text, text, text[], bytea),
    dashboard.new_link(text, uuid, bytea), dashboard.assign_app(text, uuid, text, boolean), dashboard.remove_person(text, uuid), dashboard.open_invitation(bytea),
    dashboard.accept_invitation(bytea, text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION dashboard.who_is(text), dashboard.who_asks(), dashboard.list_people(text), dashboard.invite(text, text, text[], bytea),
    dashboard.new_link(text, uuid, bytea), dashboard.assign_app(text, uuid, text, boolean), dashboard.remove_person(text, uuid), dashboard.open_invitation(bytea),
    dashboard.accept_invitation(bytea, text) TO sentinel_dashboard;
