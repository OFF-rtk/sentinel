"""
An installation with data gets this version. A database of its own, first built by the migrations of an older version, then filled, then updated.
The engine runs on it.

- What the engine remembered or learned without a proof no longer counts (review of PR 40)
- What M1 kept, with one app and no name for it, is the first app's (issue 44)
"""

import base64
import gzip
import hashlib
import json
import os
import pickle
import shutil
import zlib

import psycopg
import pytest
from fastapi.testclient import TestClient

from conftest import REPO, SERVICES, load_migrate, local_address, with_database
from core.models import KeyboardAnomalyModel
from core.processors import KeyboardProcessor
from core.schemas.inputs import KeyboardEvent
from main import app, state
from persistence.database import Database
from persistence.model_store import ModelType
from tests.replay.sessions import keyboard_recording
from tests.test_app_keys import KEY, batch
from tests.test_bad_input import empty_redis, moves, new_id, typing  # noqa: F401 (empty_redis runs by itself)
from tests.test_blocks import App, records
from tests.test_proof import learned, no_rate_limit, prove  # noqa: F401 (no_rate_limit runs by itself)

pytestmark = [pytest.mark.usefixtures("local_stack"), pytest.mark.integration]


@pytest.fixture(scope="module")
def client():
    with TestClient(app, raise_server_exceptions=False, headers=KEY) as client:
        yield client


@pytest.fixture(autouse=True)
def started(client, empty_redis):  # noqa: F811
    """The engine's parts exist only while it runs."""


@pytest.fixture
def old(request, client, tmp_path, monkeypatch):
    """The engine on a database that has only the first migrations: 9, before models had to come from proven sessions, or as many as the test
    asks for. Gives the owner's address."""
    name, admin = f"sentinel_update_{os.getpid()}", local_address("ADMIN_DATABASE_URL")
    passwords = {s: os.environ[f"{s.upper()}_DB_PASSWORD"] for s in SERVICES}
    for file in sorted((REPO / "db" / "migrations").glob("*.sql"))[:getattr(request, "param", 9)]:
        shutil.copy(file, tmp_path)
    with psycopg.connect(admin, autocommit=True) as conn:
        conn.execute(f"CREATE DATABASE {name}")
    try:
        address = with_database(admin, name)
        load_migrate().migrate(address, passwords, folder=tmp_path)
        engine = Database(with_database(admin, name, "sentinel_engine", passwords["engine"]))
        for part in (state.orchestrator.model_store, state.orchestrator.context_processor.repo, state.audit_logger):
            monkeypatch.setattr(part, "db", engine)
        yield address
    finally:
        with psycopg.connect(admin, autocommit=True) as conn:
            conn.execute(f"DROP DATABASE {name} WITH (FORCE)")


def teach(address, user, seeds):
    """As versions before this did: anyone's typing, without a proof. Written as they wrote it: this one names an app, which the table doesn't know."""
    windows = []
    for seed in seeds:
        processor = KeyboardProcessor()
        windows += [w for e in typing(300, seed=seed) if (w := processor.process_event(KeyboardEvent(**e)))]

    model = KeyboardAnomalyModel()
    for window in windows:
        model.learn_one(window)
    blob = pickle.dumps(model)
    with psycopg.connect(address) as conn:
        for kind in ModelType:
            conn.execute("INSERT INTO engine.user_behavior_models (user_id, model_type, model_blob, feature_window_count, checksum, model_version) "
                         "VALUES (%s, %s, %s, %s, %s, 1)",
                         (user, kind.value, base64.b64encode(zlib.compress(blob)).decode(), len(windows), hashlib.sha256(blob).hexdigest()))
    return len(windows)


def rows(address, table):
    with psycopg.connect(address) as conn:
        return conn.execute(f"SELECT user_id, model_type, model_blob, feature_window_count, checksum FROM engine.{table} ORDER BY 1, 2").fetchall()


def test_a_model_that_a_stranger_taught_neither_judges_nor_learns_after_the_update(client, old):
    user = new_id("owner")
    taught = teach(old, user, range(7))
    before = rows(old, "user_behavior_models")
    assert taught > 300 and [row[3] for row in before] == [taught, taught]

    load_migrate().migrate(old, {})

    assert learned(user) == (0, 0)
    assert rows(old, "user_behavior_models_before_proof") == before  # set aside, nothing is lost
    recording, asked, count = keyboard_recording(), 0, []
    for visit in range(3):
        session = App(client, user)
        for at in range(0, len(recording), 128):
            session.send("keyboard", recording[at:at + 128])
            if session.decision() == "CHALLENGE":
                asked += 1
                assert prove(session).status_code == 204
        count.append(learned(user))
    assert asked == 1  # the first question on this device
    assert 100 < count[0][0] < count[1][0] < count[2][0]
    assert all(typing_model == identity for typing_model, identity in count)


def test_the_engine_cannot_reach_the_models_that_were_set_aside(database):
    with psycopg.connect(database["engine"]) as conn, pytest.raises(psycopg.errors.InsufficientPrivilege):
        conn.execute("SELECT * FROM engine.user_behavior_models_before_proof")


# --- From one app to many (issue 44) -------------------------------------------------------

BEFORE_APPS = REPO / "engine/tests/assets/before_apps.sql.gz"  # made by M1's own code: replay/fill_before_apps.py
APP_TABLES = ("engine.user_context", "engine.user_behavior_models", "engine.user_behavior_models_before_proof", "engine.audit_logs", "engine.blocks",
              "auditor.review_queue", "auditor.reviews", "auditor.agent_traces")


SINCE_V1 = ("settings_number", "typing_model_version", "typed_sentence")  # beside each record (issues 52 and 57)
SINCE_DELETION = ("signature", "quiet", "weight", "stands_for")  # of a model, a waiting record, a case (issue 55)
SINCE_TURNS = ("round", "needs_ai")  # of a waiting record (issue 76)


def content(conn, without=()):
    """Every row of the tables that belong to an app."""
    return {t: sorted(json.dumps({k: v for k, v in row.items() if k not in without}, sort_keys=True)
                      for (row,) in conn.execute(f"SELECT to_jsonb(t) FROM {t} t")) for t in APP_TABLES}


def load(conn):
    conn.execute("SET session_replication_role = replica")  # else the trigger fills the queue a second time
    conn.execute("\n".join(line for line in gzip.decompress(BEFORE_APPS.read_bytes()).decode().splitlines() if not line.startswith("\\")))
    conn.execute("RESET ALL")
    # The owner looks at a filled database, whose block has just begun
    conn.execute("UPDATE engine.blocks SET created_at = now(), ends_at = now() + interval '1 hour'")


@pytest.mark.parametrize("old", [10], indirect=True)
def test_everything_that_m1_kept_becomes_the_first_apps(client, old):
    migrate, key = load_migrate().migrate, hashlib.sha256(b"the key from the settings, as in M1").digest()
    with psycopg.connect(old, autocommit=True) as conn:
        load(conn)
        before = content(conn)
        assert [len(before[t]) for t in APP_TABLES] == [1, 2, 0, 3, 1, 1, 1, 1], "the file doesn't hold what it should"
        assert migrate(old, {}, first_key=key)
        assert content(conn, without=("app", "lifted_at", *SINCE_V1, *SINCE_DELETION, *SINCE_TURNS)) == before  # nothing is lost or changed
        assert conn.execute("SELECT DISTINCT settings_number, typing_model_version, typed_sentence FROM engine.audit_logs").fetchall() == [(None, None, False)]
        for table in APP_TABLES:
            assert conn.execute(f"SELECT DISTINCT app FROM {table}").fetchall() == ([("first",)] if before[table] else []), table

        after, keys = content(conn), "SELECT app, key_hash, revoked_at, created_at FROM engine.app_keys"
        kept = conn.execute(keys).fetchall()
        assert [k[:3] for k in kept] == [("first", key, None)]
        assert migrate(old, {}, first_key=key) == []  # a second time: nothing happens
        assert (content(conn), conn.execute(keys).fetchall()) == (after, kept)

        # And the engine goes on with it: the owner's device is known, the blocked session stays blocked. The models have no signature, so
        # they are not opened (issue 55, D-087): the owner is asked for one proof, and learning starts again
        assert min(learned("old_owner")) > 0
        session = App(client, "old_owner").send("mouse", moves())
        assert client.post("/stream/keyboard", json=batch(session.id, "old_owner", typing(60), 9)).status_code == 503
        assert session.decision() == "CHALLENGE" and min(learned("old_owner")) > 0
        assert prove(session).status_code == 204 and learned("old_owner") == (0, 0)
        for seed in (2, 3):  # the second time without another proof
            assert App(client, "old_owner").like_a_person(seed=seed).decision() == "ALLOW"
        assert min(learned("old_owner")) > 0
        assert App(client, "old_stranger").like_a_person().decision() == "CHALLENGE"
        robot = App(client, "old_robot")
        [robot.id] = conn.execute("SELECT session_id FROM engine.blocks").fetchone()
        assert robot.ask().json()["mode"] == "BANNED"
        assert [r[1] for r in records(conn, "old_robot")] == ["BLOCK", "BLOCK"]


@pytest.mark.parametrize("old", [10], indirect=True)
@pytest.mark.parametrize("breaks", ["0014_app_on_every_row.sql", "0016_contract.sql"])
def test_an_update_that_fails_leaves_m1s_database_as_it_was(old, tmp_path, breaks):
    """With 0016 broken: as the updates before it left it."""
    folder, until = tmp_path / "broken", tmp_path / "until"
    shutil.copytree(REPO / "db" / "migrations", folder)
    shutil.copytree(folder, until, ignore=lambda _, names: [n for n in names if n >= breaks])
    (folder / breaks).write_text((folder / breaks).read_text() + "\nSELECT nonsense;")
    with psycopg.connect(old, autocommit=True) as conn:
        load(conn)
        load_migrate().migrate(old, {}, folder=until)
        before = content(conn)
        with pytest.raises(psycopg.Error):
            load_migrate().migrate(old, {}, folder=folder)
        assert content(conn) == before


# --- From main as it was before M1 (issue 74) ----------------------------------------------

@pytest.mark.parametrize("old", [6], indirect=True)
def test_what_an_installation_from_before_m1_kept_is_still_there(old):
    """All migrations of M1, M1b and M2a at once, as the merge of issue 74 brings them. What was kept is the first app's, and the admin stays one."""
    migrate, key = load_migrate().migrate, hashlib.sha256(b"the key from the settings").digest()
    payload = json.dumps({"event_id": "evt_old", "actor": {"user_id": "old_user", "session_id": "old_session"}, "sentinel_analysis": {"decision": "CHALLENGE"}})
    teach(old, "old_user", [1])
    with psycopg.connect(old, autocommit=True) as conn:
        conn.execute("INSERT INTO engine.audit_logs (event_id, payload) VALUES ('evt_old', %s)", (payload,))
        conn.execute("INSERT INTO engine.user_context (user_id, known_devices) VALUES ('old_user', '{laptop}')")
        conn.execute("INSERT INTO auditor.agent_traces (event_id, agent_role, status) VALUES ('evt_old', 'JUDGE', 'COMPLETED')")
        conn.execute("INSERT INTO dashboard.users (email, role) VALUES ('admin@example.com', 'admin')")
        before = rows(old, "user_behavior_models")
        assert migrate(old, {}, first_key=key)[0].startswith("0007")
        assert conn.execute("SELECT app, event_id, payload, typed_sentence FROM engine.audit_logs").fetchall() == [("first", "evt_old", json.loads(payload), False)]
        assert conn.execute("SELECT app, user_id FROM engine.user_context").fetchall() == [("first", "old_user")]
        assert conn.execute("SELECT app, event_id, agent_role FROM auditor.agent_traces").fetchall() == [("first", "evt_old", "JUDGE")]
        assert conn.execute("SELECT email, role FROM dashboard.users").fetchall() == [("admin@example.com", "admin")]
        assert rows(old, "user_behavior_models_before_proof") == before  # taught without a proof, so set aside
        assert conn.execute("SELECT app, key_hash FROM engine.app_keys").fetchall() == [("first", key)]
        assert migrate(old, {}, first_key=key) == []
