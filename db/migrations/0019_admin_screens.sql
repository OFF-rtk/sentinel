-- The admin's screens for apps, keys, limits and settings (issue 58, FR-001, system spec FR-033, D-115 to D-117).
-- Each change below checks the admin's open login itself and then calls the same function as the admin's command (0013, 0016), so the rules stay in one place.

-- The one place in the database that says whether a login is an admin's. Gives their email, or NULL
CREATE FUNCTION dashboard.admin_of(login text) RETURNS text
LANGUAGE sql STABLE SET search_path = '' AS $$
    SELECT u.email FROM dashboard.sessions s JOIN dashboard.users u ON u.id = s.user_id
    WHERE s.token = login AND s.expires_at > now() AND u.role = 'admin'
$$;

-- As in 0017, but it asks admin_of()
CREATE OR REPLACE FUNCTION dashboard.lift_block(login text, event text, why text) RETURNS text
LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
DECLARE
    person text := dashboard.admin_of(login);
    of_app text;
BEGIN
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

-- Who changed what. Triggers write it, so a change by the command is noted too, and none that comes later is forgotten.
CREATE TABLE dashboard.app_changes (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    app         text NOT NULL,
    what        text NOT NULL,
    details     jsonb NOT NULL, -- numbers only, never a key or its hash
    analyst     text, -- the email, as in dashboard.lifts. NULL: a command on the server, where nobody logs in
    changed_at  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX app_changes_app ON dashboard.app_changes (app, id);

CREATE FUNCTION dashboard.note_app_change() RETURNS trigger
LANGUAGE plpgsql SET search_path = '' AS $$
DECLARE
    done text;
    more jsonb := '{}';
BEGIN
    IF TG_TABLE_NAME = 'app_settings' THEN
        done := 'settings';
        more := jsonb_build_object('number', NEW.number);
    ELSIF TG_TABLE_NAME = 'app_keys' THEN
        IF TG_OP = 'INSERT' THEN
            done := 'key_added';
            more := jsonb_build_object('key', NEW.id, 'test', NEW.test);
        ELSIF OLD.revoked_at IS NULL AND NEW.revoked_at IS NOT NULL THEN
            done := 'key_revoked';
            more := jsonb_build_object('key', NEW.id);
        END IF;
    ELSIF TG_OP = 'INSERT' THEN
        done := 'app_added';
    ELSE -- each limit that is another one now: [before, after]
        SELECT jsonb_object_agg(name, jsonb_build_array(before, after)) INTO more FROM (VALUES
            ('behaviour', OLD.behaviour_per_second, NEW.behaviour_per_second), ('questions', OLD.questions_per_second, NEW.questions_per_second),
            ('sessions', OLD.sessions_per_second, NEW.sessions_per_second)) AS limits(name, before, after) WHERE before <> after;
        IF more IS NOT NULL THEN done := 'limits'; END IF;
    END IF;
    IF done IS NOT NULL THEN
        INSERT INTO dashboard.app_changes (app, what, details, analyst) VALUES (NEW.app, done, more, nullif(current_setting('sentinel.person', true), ''));
    END IF;
    RETURN NULL;
END
$$;
CREATE TRIGGER note_change AFTER INSERT OR UPDATE ON engine.apps FOR EACH ROW EXECUTE FUNCTION dashboard.note_app_change();
CREATE TRIGGER note_change AFTER INSERT OR UPDATE ON engine.app_keys FOR EACH ROW EXECUTE FUNCTION dashboard.note_app_change();
CREATE TRIGGER note_change AFTER INSERT ON engine.app_settings FOR EACH ROW EXECUTE FUNCTION dashboard.note_app_change();

-- Every change starts here: finds the admin, and tells the trigger above who it is, until this transaction ends. False without an open admin login
CREATE FUNCTION dashboard.acts_as_admin(login text) RETURNS boolean
LANGUAGE plpgsql SET search_path = '' AS $$
DECLARE
    person text := dashboard.admin_of(login);
BEGIN
    PERFORM set_config('sentinel.person', coalesce(person, ''), true);
    RETURN person IS NOT NULL;
END
$$;

-- What the screens call. Each says in "result" what happened, or why nothing did.

CREATE FUNCTION dashboard.list_apps(login text) RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = '' AS $$
BEGIN
    IF dashboard.admin_of(login) IS NULL THEN RETURN '{"result": "no_login"}'; END IF;
    RETURN jsonb_build_object('result', 'ok', 'apps', (
        SELECT coalesce(jsonb_agg(jsonb_build_object('app', a.app,
            'limits', jsonb_build_object('behaviour', a.behaviour_per_second, 'questions', a.questions_per_second, 'sessions', a.sessions_per_second),
            'keys', (SELECT count(*) FROM engine.app_keys k WHERE k.app = a.app AND k.revoked_at IS NULL AND NOT k.test),
            'settings', (SELECT max(number) FROM engine.app_settings s WHERE s.app = a.app)) ORDER BY a.created_at, a.app), '[]')
        FROM engine.apps a));
END
$$;

CREATE FUNCTION dashboard.show_app(login text, for_app text) RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = '' AS $$
BEGIN
    IF dashboard.admin_of(login) IS NULL THEN RETURN '{"result": "no_login"}'; END IF;
    RETURN coalesce((
        SELECT jsonb_build_object('result', 'ok', 'app', a.app, 'created_at', a.created_at,
            'limits', jsonb_build_object('behaviour', a.behaviour_per_second, 'questions', a.questions_per_second, 'sessions', a.sessions_per_second),
            'keys', (SELECT coalesce(jsonb_agg(jsonb_build_object('id', k.id, 'test', k.test, 'from_settings', k.from_settings, 'created_at', k.created_at,
                'revoked_at', k.revoked_at) ORDER BY k.id), '[]') FROM engine.app_keys k WHERE k.app = a.app), -- not the hash
            'settings', (SELECT jsonb_build_object('number', s.number, 'settings', s.settings, 'created_at', s.created_at)
                FROM engine.app_settings s WHERE s.app = a.app ORDER BY s.number DESC LIMIT 1),
            'changes', (SELECT coalesce(jsonb_agg(jsonb_build_object('what', c.what, 'details', c.details, 'analyst', c.analyst, 'at', c.changed_at) ORDER BY c.id DESC), '[]')
                FROM (SELECT * FROM dashboard.app_changes WHERE app = a.app ORDER BY id DESC LIMIT 100) AS c))
        FROM engine.apps a WHERE a.app = for_app), '{"result": "no_app"}');
END
$$;

-- With its first key, or not at all
CREATE FUNCTION dashboard.add_app(login text, new_app text, new_hash bytea) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
DECLARE
    refused_by text;
BEGIN
    IF NOT dashboard.acts_as_admin(login) THEN RETURN '{"result": "no_login"}'; END IF;
    PERFORM engine.add_app(new_app);
    RETURN jsonb_build_object('result', 'added', 'number', engine.add_key(new_app, new_hash));
EXCEPTION
    WHEN unique_violation OR check_violation THEN
        GET STACKED DIAGNOSTICS refused_by = CONSTRAINT_NAME;
        IF refused_by = 'apps_pkey' THEN RETURN '{"result": "exists"}'; END IF;
        IF refused_by = 'apps_app_check' THEN RETURN '{"result": "bad_name"}'; END IF;
        RAISE;
END
$$;

CREATE FUNCTION dashboard.add_key(login text, for_app text, new_hash bytea, for_tests boolean) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
BEGIN
    IF NOT dashboard.acts_as_admin(login) THEN RETURN '{"result": "no_login"}'; END IF;
    RETURN jsonb_build_object('result', 'added', 'number', CASE WHEN for_tests THEN engine.add_test_key(for_app, new_hash) ELSE engine.add_key(for_app, new_hash) END);
EXCEPTION
    WHEN foreign_key_violation THEN RETURN '{"result": "no_app"}';
END
$$;

-- With the app, so that a wrong address can't stop another app's key
CREATE FUNCTION dashboard.revoke_key(login text, for_app text, key_id bigint) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
BEGIN
    IF NOT dashboard.acts_as_admin(login) THEN RETURN '{"result": "no_login"}'; END IF;
    IF NOT EXISTS (SELECT FROM engine.app_keys WHERE id = key_id AND app = for_app) THEN RETURN '{"result": "no_key"}'; END IF;
    RETURN jsonb_build_object('result', CASE WHEN engine.revoke_key(key_id) THEN 'revoked' ELSE 'revoked_before' END);
END
$$;

-- A limit that is NULL stays as it is
CREATE FUNCTION dashboard.set_limits(login text, for_app text, behaviour integer, questions integer, sessions integer) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
BEGIN
    IF NOT dashboard.acts_as_admin(login) THEN RETURN '{"result": "no_login"}'; END IF;
    IF coalesce(behaviour, questions, sessions) IS NULL THEN RETURN '{"result": "no_limit"}'; END IF;
    RETURN jsonb_build_object('result', CASE WHEN engine.set_limits(for_app, behaviour, questions, sessions) THEN 'saved' ELSE 'no_app' END);
EXCEPTION
    WHEN check_violation THEN RETURN '{"result": "bad_limit"}';
END
$$;

-- based_on: the number of the settings that the admin started from, NULL when there were none. Else the second of two people would undo what the first one saved.
-- What is wrong with the settings is said by engine.settings_problem(), and nowhere else
CREATE FUNCTION dashboard.save_settings(login text, for_app text, given jsonb, based_on integer) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
BEGIN
    IF NOT dashboard.acts_as_admin(login) THEN RETURN '{"result": "no_login"}'; END IF;
    PERFORM FROM engine.apps WHERE app = for_app FOR UPDATE; -- a second person waits here for the first
    IF NOT FOUND THEN RETURN '{"result": "no_app"}'; END IF;
    IF (SELECT max(number) FROM engine.app_settings WHERE app = for_app) IS DISTINCT FROM based_on THEN RETURN '{"result": "changed_before"}'; END IF;
    RETURN jsonb_build_object('result', 'saved', 'number', engine.add_settings(for_app, given));
EXCEPTION
    WHEN invalid_parameter_value THEN RETURN jsonb_build_object('result', 'wrong_settings', 'problem', SQLERRM);
END
$$;

REVOKE EXECUTE ON FUNCTION dashboard.admin_of(text), dashboard.acts_as_admin(text), dashboard.note_app_change(), dashboard.list_apps(text), dashboard.show_app(text, text),
    dashboard.add_app(text, text, bytea), dashboard.add_key(text, text, bytea, boolean), dashboard.revoke_key(text, text, bigint),
    dashboard.set_limits(text, text, integer, integer, integer), dashboard.save_settings(text, text, jsonb, integer) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION dashboard.list_apps(text), dashboard.show_app(text, text), dashboard.add_app(text, text, bytea), dashboard.add_key(text, text, bytea, boolean),
    dashboard.revoke_key(text, text, bigint), dashboard.set_limits(text, text, integer, integer, integer), dashboard.save_settings(text, text, jsonb, integer) TO sentinel_dashboard;
