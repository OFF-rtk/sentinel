"""The migrations build everything from nothing, and each login reaches only its own data (FR-004, FR-005)."""

import psycopg
import pytest

from conftest import REPO, load_migrate

ALLOWED = {
    "engine": {
        "engine.user_context": "SELECT INSERT UPDATE",
        "engine.user_behavior_models": "SELECT INSERT UPDATE DELETE",
        "engine.audit_logs": "INSERT",
        "engine.blocks": "SELECT INSERT",  # and one column to update, see test_blocks.py
        "engine.apps": "SELECT",
        "engine.app_keys": "SELECT",
        "engine.app_settings": "SELECT",
        "engine.outcomes": "INSERT",  # and to see whether a report came before: three columns
    },
    "auditor": {
        "auditor.agent_traces": "SELECT INSERT",
        "auditor.documents": "SELECT INSERT UPDATE DELETE",
        "auditor.review_queue": "SELECT UPDATE DELETE",
        "auditor.reviews": "SELECT INSERT",
    },
    "dashboard": {
        "dashboard.users": "SELECT",  # only the admin's functions add, change or remove a person (issue 59)
        "dashboard.sessions": "SELECT INSERT UPDATE DELETE",
        "dashboard.accounts": "SELECT INSERT UPDATE DELETE",
        "dashboard.verifications": "SELECT INSERT UPDATE DELETE",
        "dashboard.verdicts": "SELECT INSERT",  # what a person did is never changed
        "dashboard.looks": "SELECT INSERT",
        "dashboard.lifts": "SELECT",  # only the function that lifts a block adds one. And some columns of engine.blocks, see test_app_rules.py
        "engine.audit_logs": "SELECT",
        "auditor.agent_traces": "SELECT",
        "auditor.reviews": "SELECT",
    },
}


def every_table(conn):
    return [r[0] for r in conn.execute(
        "SELECT schemaname || '.' || tablename FROM pg_tables "
        "WHERE schemaname NOT IN ('pg_catalog', 'information_schema') ORDER BY 1"
    )]


@pytest.mark.parametrize("service", ALLOWED)
def test_each_login_can_do_only_what_its_service_needs(database, service):
    with psycopg.connect(database[service]) as conn:
        found = {}
        for table in every_table(conn):
            rights = [r for r in ("SELECT", "INSERT", "UPDATE", "DELETE", "TRUNCATE")
                      if conn.execute("SELECT has_schema_privilege(split_part(%s, '.', 1), 'USAGE') "
                                      "AND has_table_privilege(%s, %s)", (table, table, r)).fetchone()[0]]
            if rights:
                found[table] = " ".join(rights)
        assert found == ALLOWED[service]
        for schema in ("engine", "auditor", "dashboard", "public"):
            assert not conn.execute("SELECT has_schema_privilege(%s, 'CREATE')", (schema,)).fetchone()[0]


def test_a_login_is_really_refused(database):
    with psycopg.connect(database["engine"]) as conn, pytest.raises(psycopg.errors.InsufficientPrivilege):
        conn.execute("SELECT * FROM dashboard.users")


def test_a_new_audit_record_waits_for_its_review(database):
    """The engine only adds its record, as before; the auditor finds it in the queue (issue 4)."""
    with psycopg.connect(database["engine"]) as conn:
        conn.execute("SET sentinel.app = 'first'")
        conn.execute("INSERT INTO engine.audit_logs (app, event_id, payload) VALUES ('first', 'evt_queue', '{\"a\": 1}')")
    with psycopg.connect(database["auditor"]) as conn:
        assert conn.execute("DELETE FROM auditor.review_queue RETURNING payload").fetchall() == [({"a": 1},)]
    with psycopg.connect(database["owner"]) as conn:
        conn.execute("DELETE FROM engine.audit_logs WHERE event_id = 'evt_queue'")


def test_example_data_is_not_reviewed(database):
    load_migrate().migrate(database["owner"], {}, seed=True)
    with psycopg.connect(database["owner"]) as conn:
        assert conn.execute("SELECT count(*) FROM auditor.review_queue").fetchone()[0] == 0


def test_policy_search_works(database):
    """What issue 4 needs: the nearest policy to a question, with 384 numbers per text."""
    near, far = [1.0] + [0.0] * 383, [0.0] * 383 + [1.0]
    with psycopg.connect(database["auditor"]) as conn:
        for name, vector in (("near", near), ("far", far)):
            conn.execute("INSERT INTO auditor.documents (content, embedding) VALUES (%s, %s::vector)",
                         (name, str(vector)))
        best = conn.execute("SELECT content FROM auditor.documents ORDER BY embedding <=> %s::vector LIMIT 1",
                            (str(near),)).fetchone()[0]
        conn.rollback()
    assert best == "near"


def test_running_again_changes_nothing(database):
    assert load_migrate().migrate(database["owner"], {}) == []


def test_a_changed_migration_is_refused(database, tmp_path):
    migrate = load_migrate()
    files = sorted((REPO / "db" / "migrations").glob("*.sql"))
    for file in files:
        (tmp_path / file.name).write_text(file.read_text())
    (tmp_path / files[0].name).write_text(files[0].read_text() + "\n-- edited later")
    with pytest.raises(SystemExit, match=files[0].name):
        migrate.migrate(database["owner"], {}, folder=tmp_path)


def test_a_broken_migration_leaves_nothing_behind(database, tmp_path):
    for file in (REPO / "db" / "migrations").glob("*.sql"):
        (tmp_path / file.name).write_text(file.read_text())
    (tmp_path / "9999_broken.sql").write_text("CREATE TABLE engine.half (id int); SELECT nonsense;")
    with pytest.raises(psycopg.Error):
        load_migrate().migrate(database["owner"], {}, folder=tmp_path)
    with psycopg.connect(database["owner"]) as conn:
        assert "engine.half" not in every_table(conn)
        assert not conn.execute("SELECT 1 FROM public.schema_migrations WHERE name LIKE '9999%'").fetchone()


def test_example_data_can_be_added_twice(database):
    migrate, counts = load_migrate(), []
    for _ in range(2):
        migrate.migrate(database["owner"], {}, seed=True)
        with psycopg.connect(database["owner"]) as conn:
            counts.append([conn.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
                           for t in ("engine.audit_logs", "auditor.agent_traces", "dashboard.users")])
    assert counts[0] == counts[1]
    assert all(counts[0])
