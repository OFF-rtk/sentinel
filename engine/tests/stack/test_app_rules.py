"""
The second check of FR-003: Postgres itself keeps two apps apart, also when our own code asks for the wrong one (SC-001).

Our filter is switched off in the strongest way: every statement of the engine runs while it serves one app, and asks for the other one.
"""

import secrets
from datetime import datetime, timedelta, timezone

import psycopg
import pytest
from psycopg.types.json import Jsonb

from persistence import audit_logger, deletion, model_store, reports, repository
from persistence.apps import App, serving
from persistence.database import Database

HIDDEN = {"engine.user_behavior_models_before_proof", "engine.deletions"}  # no service may read it at all
WITHOUT_AN_APP = {"auditor.documents"}  # Sentinel's own policies
NOW = datetime.now(timezone.utc)


@pytest.fixture
def owner(database):
    with psycopg.connect(database["owner"], autocommit=True) as conn:
        yield conn


@pytest.fixture
def two(owner):
    """Two apps with one row each in every table, for the same user, session and device. Gives their names."""
    names = [f"{kind}-{secrets.token_hex(4)}" for kind in ("mine", "theirs")]
    for name in names:
        event = f"evt_{name}"
        owner.execute("SELECT engine.add_app(%s)", (name,))
        owner.execute("SELECT engine.add_key(%s, %s)", (name, secrets.token_bytes(32)))
        owner.execute("INSERT INTO engine.user_context (app, user_id, proven_devices) VALUES (%s, 'anna', '{laptop}')", (name,))
        for table in ("user_behavior_models", "user_behavior_models_before_proof"):
            owner.execute(f"INSERT INTO engine.{table} (app, user_id, model_type, model_blob, feature_window_count, model_version) "
                          "VALUES (%s, 'anna', 'keyboard_hst', 'blob', 7, 1)", (name,))
        owner.execute("INSERT INTO engine.audit_logs (app, event_id, payload) VALUES (%s, %s, %s)", (name, event, Jsonb({"actor": {"user_id": "anna"}})))
        owner.execute("INSERT INTO engine.blocks (app, event_id, session_id, user_id, device_id, reason, created_at, ends_at) "
                      "VALUES (%s, %s, 'session', 'anna', 'laptop', 'strikes', %s, %s)", (name, event, NOW, NOW + timedelta(hours=1)))
        owner.execute("INSERT INTO engine.outcomes (app, report, fingerprint, outcome) VALUES (%s, '1', '', 'login_failed')", (name,))
        owner.execute("INSERT INTO engine.app_settings (app, number, settings) VALUES (%s, 1, %s)", (name, Jsonb(
            {"actions": {"pay": {"strictness": "strict", "without_answer": "hold", "proofs": ["code"]}}})))
        owner.execute("INSERT INTO auditor.reviews (app, event_id, user_id, outcome) VALUES (%s, %s, 'anna', 'CLEARED')", (name, event))
        owner.execute("INSERT INTO auditor.agent_traces (app, event_id, agent_role, status) VALUES (%s, %s, 'JUDGE', 'COMPLETED')", (name, event))
    yield names
    for table in ("engine.blocks", "engine.audit_logs", "engine.user_context", "engine.user_behavior_models", "engine.user_behavior_models_before_proof",
                  "auditor.review_queue", "auditor.reviews", "auditor.agent_traces", "engine.outcomes", "engine.deletions", "engine.app_settings", "engine.app_keys", "engine.apps"):
        owner.execute(f"DELETE FROM {table} WHERE app = ANY(%s)", (names,))


def rows(owner, name):
    """Everything both schemas hold of this app."""
    tables = [t for (t,) in owner.execute("SELECT table_schema || '.' || table_name FROM information_schema.columns "
                                          "WHERE column_name = 'app' AND table_schema IN ('engine', 'auditor')")]
    return {t: [r for (r,) in owner.execute(f"SELECT to_jsonb(t)::text FROM {t} t WHERE app = %s ORDER BY 1", (name,))] for t in tables}


def test_every_table_names_its_app_and_has_the_rule(owner):
    """A table that comes later is not forgotten."""
    found = owner.execute("""
        SELECT n.nspname || '.' || c.relname, c.relrowsecurity,
            EXISTS (SELECT FROM pg_attribute a WHERE a.attrelid = c.oid AND a.attname = 'app' AND a.attnotnull AND NOT a.atthasdef)
        FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace WHERE c.relkind = 'r' AND n.nspname IN ('engine', 'auditor')""").fetchall()
    assert len(found) == 14
    assert {table for table, rule, app in found if not (rule and app)} == WITHOUT_AN_APP


# --- The engine's login ---------------------------------------------------------------------

P = {"user_id": "anna", "device_id": "laptop", "session_id": "session", "model_type": "keyboard_hst", "most": 20}
READS = {
    "devices": (repository.SELECT_DEVICES, {}), "read model": (model_store.SELECT_MODEL, {}), "both models": (model_store.SELECT_MODELS, {}),
    "block": (audit_logger.SELECT_BLOCK, {"now": NOW, "strict_since": NOW - timedelta(hours=24), "any_user": True}),
    "earlier report": (reports.SELECT_REPORT, {"report": "1"}),
}
USED = {"settings_number": 1, "typing_model_version": None, "typed_sentence": False}
MODEL = {"model_blob": "stolen", "feature_window_count": 1, "checksum": None, "signature": "", "replace": True}
WRITES = {
    "device": (repository.SAVE_DEVICE, {"device_id": "phone"}), "new model": (model_store.INSERT_MODEL, MODEL),
    "model": (model_store.UPDATE_MODEL, {**MODEL, "expected_version": 1}), "delete model": (model_store.DELETE_MODEL, {}),
    "record": (audit_logger.INSERT_LOG, {"payload": {}, **USED}),
    "record and block": (audit_logger.INSERT_LOG_AND_BLOCK, {"payload": {}, **USED, "reason": "strikes", "now": NOW, "ends_at": NOW + timedelta(hours=1)}),
    "try during a block": (audit_logger.INSERT_BLOCKED_TRY, {"payload": {}, **USED, "now": NOW, "answered_before": NOW}),
    "proof": (reports.INSERT_PROOF, {"report": "3", "fingerprint": "00", "outcome": "proof_passed", "device_id": "tablet", "damaged": ["hst"], **dict.fromkeys(
        ("user", "session", "reference", "action", "proof", "did"))}),
    "delete a user": (deletion.DELETE_USER, {}),
    "report": (reports.INSERT_REPORT, {"report": "2", "fingerprint": "00", "outcome": "login_failed", **dict.fromkeys(
        ("user", "session", "reference", "action", "proof", "did"))}),
}


@pytest.fixture
def engine(database):
    return Database(database["engine"])


def test_every_statement_of_the_engine_is_tried():
    """A statement that comes later is not forgotten: all of them are tried below."""
    written = {value for module in (repository, model_store, audit_logger, reports, deletion) for name, value in vars(module).items()
               if isinstance(value, str) and name.split("_")[0] in ("SELECT", "INSERT", "UPDATE", "DELETE", "SAVE")}
    assert written == {sql for sql, _ in (READS | WRITES).values()}
    assert all("app = %(app)s" in sql or "%(app)s" in sql for sql in written)  # the first check


@pytest.mark.parametrize("sql, more", READS.values(), ids=READS)
def test_the_engine_reads_nothing_of_another_app(engine, two, sql, more):
    mine, theirs = two
    with serving(App(mine)):
        assert engine.execute(sql, {**P, **more})
        assert engine.execute(sql, {**P, **more, "app": theirs}) == []  # our own filter asks for the other app


@pytest.mark.parametrize("sql, more", WRITES.values(), ids=WRITES)
def test_the_engine_writes_nothing_of_another_app(engine, owner, two, sql, more):
    mine, theirs = two
    before = rows(owner, theirs)
    [block] = owner.execute("SELECT id FROM engine.blocks WHERE app = %s", (theirs,)).fetchone()
    asked = {**P, **more, "app": theirs, "event_id": f"evt_{secrets.token_hex(4)}", "block_id": block}
    with serving(App(mine)):
        try:
            assert engine.execute(sql, asked) == []
        except psycopg.errors.InsufficientPrivilege as e:
            assert "row-level security" in str(e)
    assert rows(owner, theirs) == before
    with serving(App(theirs)):  # the same statement, from the app itself
        engine.execute(sql, asked)
    assert rows(owner, theirs) != before


def test_without_any_filter_the_engine_sees_only_the_app_it_serves(engine, two):
    mine, theirs = two
    for table in ("engine.user_context", "engine.user_behavior_models", "engine.blocks", "engine.outcomes"):
        for name in (mine, theirs):  # over the same kept connection
            with serving(App(name)):
                assert {r["app"] for r in engine.execute(f"SELECT app FROM {table}", {})} == {name}, table


def test_a_kept_connection_forgets_the_app_it_served(engine, two):
    mine, theirs = two
    who = "SELECT pg_backend_pid() AS pid, current_setting('sentinel.app', true) AS app, (SELECT count(*) FROM engine.blocks) AS blocks"
    with serving(App(mine)):
        [first] = engine.execute(who, {})
        with pytest.raises(psycopg.Error):
            engine.execute("SELECT 1 / 0", {})  # also after an error
    with serving(App(theirs)):
        [second] = engine.execute(who, {})
    [none] = engine.execute_for_no_app(who)
    kept = engine._idle.get_nowait()
    [raw] = kept.execute(who).fetchall()  # as if a statement got past our code
    kept.close()
    assert first["pid"] == second["pid"] == none["pid"] == raw["pid"]
    assert [(r["app"], r["blocks"]) for r in (first, second, none, raw)] == [(mine, 1), (theirs, 1), ("", 0), ("", 0)]


def test_a_new_connection_that_serves_nobody_sees_and_writes_nothing(database, two):
    mine, _ = two
    with psycopg.connect(database["engine"], autocommit=True) as conn:
        for table in ("engine.user_context", "engine.user_behavior_models", "engine.blocks"):
            assert conn.execute(f"SELECT count(*) FROM {table}").fetchone() == (0,), table
        with pytest.raises(psycopg.errors.InsufficientPrivilege, match="row-level security"):
            conn.execute("INSERT INTO engine.audit_logs (app, event_id, payload) VALUES (%s, 'evt_x', '{}')", (mine,))


def test_the_engine_reads_apps_and_keys_before_it_knows_the_app_and_changes_none(database, two):
    with psycopg.connect(database["engine"], autocommit=True) as conn:
        for table in ("engine.apps", "engine.app_keys"):
            assert conn.execute(f"SELECT count(DISTINCT app) FROM {table} WHERE app = ANY(%s)", (two,)).fetchone() == (2,)
            for change in (f"DELETE FROM {table}", f"UPDATE {table} SET created_at = now()", f"INSERT INTO {table} DEFAULT VALUES"):
                with pytest.raises(psycopg.errors.InsufficientPrivilege):
                    conn.execute(change)


FUNCTIONS = {"add_app('x')": 0, "add_key('first', '\\x00')": 0, "revoke_key(1)": 0, "set_limits('first', 1, 1, 1)": 0, "use_key_from_settings('\\x00')": 0}


@pytest.mark.parametrize("service", ["engine", "auditor", "dashboard"])
@pytest.mark.parametrize("call", FUNCTIONS)
def test_no_service_can_change_apps_keys_or_limits(database, service, call):
    with psycopg.connect(database[service]) as conn, pytest.raises(psycopg.errors.InsufficientPrivilege):
        conn.execute(f"SELECT engine.{call}")


# --- The auditor's and the dashboard's logins ------------------------------------------------

SEEN = {"auditor": ["auditor.review_queue", "auditor.reviews", "auditor.agent_traces"],
        "dashboard": ["engine.audit_logs", "auditor.reviews", "auditor.agent_traces"]}


def open_login(owner, role, *apps):
    """The token of somebody who is logged in to the dashboard. An analyst gets the apps."""
    token = secrets.token_hex(16)
    [person] = owner.execute("INSERT INTO dashboard.users (email, role) VALUES (%s, %s) RETURNING id", (f"{token}@example.com", role)).fetchone()
    owner.execute("INSERT INTO dashboard.sessions (user_id, token, expires_at) VALUES (%s, %s, now() + interval '1 hour')", (person, token))
    for app in apps:
        owner.execute("INSERT INTO engine.apps (app) VALUES (%s) ON CONFLICT DO NOTHING", (app,))
        owner.execute("INSERT INTO dashboard.app_analysts (user_id, app) VALUES (%s, %s)", (person, app))
    return token


@pytest.mark.parametrize("service", SEEN)
def test_the_auditor_and_the_dashboard_see_all_apps(database, owner, two, service):
    """One auditor reviews for all. The dashboard sees all only while it asks for an admin who is logged in (D-037, issue 59). Nothing else is open to them."""
    with psycopg.connect(database[service], autocommit=True) as conn:
        if service == "dashboard":
            conn.execute("SELECT set_config('sentinel.login', %s, false)", (open_login(owner, "admin"),))
        for table in SEEN[service]:
            assert conn.execute(f"SELECT count(DISTINCT app) FROM {table} WHERE app = ANY(%s)", (two,)).fetchone() == (2,), table
        for table in ("engine.apps", "engine.app_keys", "engine.user_context", "engine.user_behavior_models", *HIDDEN):
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                conn.execute(f"SELECT * FROM {table}")


def test_the_dashboard_sees_the_apps_of_the_analyst_it_asks_for(database, owner, two):
    """Without a login, with a made-up one, and with one that has ended it sees nothing: a forgotten filter or a forgotten login shows no row (issue 59, D-082)."""
    mine, _ = two
    ended, analyst = open_login(owner, "admin"), open_login(owner, "analyst", mine)
    owner.execute("UPDATE dashboard.sessions SET expires_at = now() - interval '1 second' WHERE token = %s", (ended,))
    with psycopg.connect(database["dashboard"], autocommit=True) as conn:
        for login, seen in ((None, []), ("made up", []), (ended, []), (analyst, [(mine,)])):
            if login:
                conn.execute("SELECT set_config('sentinel.login', %s, false)", (login,))
            for table in (*SEEN["dashboard"], "engine.blocks"):
                assert conn.execute(f"SELECT DISTINCT app FROM {table}").fetchall() == seen, (table, login)


def test_the_dashboard_sees_a_block_but_not_whose_it_is_and_changes_none(database, owner, two):
    """The person and the device are in the record. Only the function lifts a block, and only for somebody who is logged in (D-086)."""
    with psycopg.connect(database["dashboard"], autocommit=True) as conn:
        conn.execute("SELECT set_config('sentinel.login', %s, false)", (open_login(owner, "admin"),))
        seen = "SELECT count(DISTINCT app) FROM engine.blocks WHERE app = ANY(%s) AND lifted_at IS NULL AND reason = 'strikes'"
        assert conn.execute(seen, (two,)).fetchone() == (2,)
        for wrong in ("SELECT user_id FROM engine.blocks", "SELECT device_id FROM engine.blocks", "UPDATE engine.blocks SET lifted_at = now()",
                      "INSERT INTO dashboard.lifts (event_id, app, analyst, reason) VALUES ('x', 'first', 'x', 'x')", "DELETE FROM dashboard.verdicts"):
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                conn.execute(wrong)
        assert conn.execute("SELECT dashboard.lift_block('no login', %s, 'x')", (f"evt_{two[0]}",)).fetchone() == ("no_login",)
        assert conn.execute(seen, (two,)).fetchone() == (2,)


@pytest.mark.parametrize("service", ["engine", "auditor"])
def test_no_other_service_can_lift_a_block(database, service):
    """Not the engine, and not the auditor, whose AI only recommends."""
    with psycopg.connect(database[service]) as conn, pytest.raises(psycopg.errors.InsufficientPrivilege):
        conn.execute("SELECT dashboard.lift_block('x', 'x', 'x')")


@pytest.mark.parametrize("service", SEEN)
def test_neither_can_move_a_row_to_another_app(database, two, service):
    mine, theirs = two
    with psycopg.connect(database[service], autocommit=True) as conn:
        for table in ("auditor.reviews", "auditor.agent_traces"):
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                conn.execute(f"UPDATE {table} SET app = %s WHERE app = %s", (mine, theirs))


def test_a_login_without_a_rule_sees_nothing_even_with_the_right_to_read(database, owner, two):
    """Rights alone are not enough: a new service has to get its own rule."""
    name = f"newcomer_{secrets.token_hex(4)}"
    with owner.transaction(force_rollback=True):
        owner.execute(f"CREATE ROLE {name}")
        owner.execute(f"GRANT USAGE ON SCHEMA engine, auditor TO {name}")
        owner.execute(f"GRANT SELECT ON ALL TABLES IN SCHEMA engine, auditor TO {name}")
        owner.execute(f"SET LOCAL ROLE {name}")
        for table in {t for tables in SEEN.values() for t in tables} | {"engine.blocks", "engine.app_keys", "engine.apps"}:
            assert owner.execute(f"SELECT count(*) FROM {table}").fetchone() == (0,), table


def test_the_queue_gets_the_app_from_the_record(owner, two):
    """The engine doesn't write there, the trigger does. What the record says about itself doesn't count."""
    mine, theirs = two
    owner.execute("INSERT INTO engine.audit_logs (app, event_id, payload) VALUES (%s, %s, %s)", (mine, f"evt_2_{mine}", Jsonb({"app": theirs})))
    assert owner.execute("SELECT app FROM auditor.review_queue WHERE event_id = %s", (f"evt_2_{mine}",)).fetchone() == (mine,)


# --- The admin's screens (issue 58) ----------------------------------------------------------

SCREENS = ["list_apps('x')", "show_app('x', 'first')", "add_app('x', 'shop', sha256('x'))", "add_key('x', 'first', sha256('x'), false)", "revoke_key('x', 'first', 1)",
           "set_limits('x', 'first', 1, 1, 1)", "save_settings('x', 'first', '{}', NULL)",
           # People and invitations, and who somebody is (issue 59)
           "list_people('x')", "invite('x', 'x', '{}', sha256('x'))", "new_link('x', gen_random_uuid(), sha256('x'))", "assign_app('x', gen_random_uuid(), 'first', true)",
           "remove_person('x', gen_random_uuid())", "open_invitation(sha256('x'))", "accept_invitation(sha256('x'), 'x')", "who_is('x')", "who_asks()"]


@pytest.mark.parametrize("service", ["engine", "auditor"])
@pytest.mark.parametrize("call", SCREENS)
def test_only_the_dashboard_may_ask_for_what_the_screens_do(database, service, call):
    """The engine can't make its own keys, also not through the screens' functions."""
    with psycopg.connect(database[service]) as conn, pytest.raises(psycopg.errors.InsufficientPrivilege):
        conn.execute(f"SELECT dashboard.{call}")


def test_every_function_that_runs_as_the_owner_is_known(owner):
    """One that comes later is not forgotten: who may call it, and that it names its schemas itself."""
    found = owner.execute("""
        SELECT p.proname, p.proconfig, has_function_privilege('sentinel_engine', p.oid, 'EXECUTE'), has_function_privilege('sentinel_auditor', p.oid, 'EXECUTE'),
            has_function_privilege('sentinel_dashboard', p.oid, 'EXECUTE')
        FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace WHERE n.nspname = 'dashboard'""").fetchall()
    assert all(settings == ['search_path=""'] for _, settings, *_ in found)
    assert {name for name, _, engine, auditor, _ in found if engine or auditor} == set()
    assert {name for name, *_, dashboard in found if dashboard} == {call.split("(")[0] for call in SCREENS} | {"lift_block"}
