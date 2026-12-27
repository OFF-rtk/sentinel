"""
An installation with data gets this version: what the engine remembered or learned without a proof no longer counts (review of PR 40).

A database of its own, first built by the migrations before that change, then filled, then updated. The engine runs on it.
"""

import os
import shutil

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
from tests.test_app_keys import KEY
from tests.test_bad_input import empty_redis, new_id, typing  # noqa: F401 (empty_redis runs by itself)
from tests.test_blocks import App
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
def old(client, tmp_path, monkeypatch):
    """The engine on a database as it was before models had to come from proven sessions. Gives the owner's address."""
    name, admin = f"sentinel_update_{os.getpid()}", local_address("ADMIN_DATABASE_URL")
    passwords = {s: os.environ[f"{s.upper()}_DB_PASSWORD"] for s in SERVICES}
    for file in sorted((REPO / "db" / "migrations").glob("*.sql"))[:9]:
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


def teach(user, seeds):
    """As versions before this did: anyone's typing, without a proof."""
    windows = []
    for seed in seeds:
        processor = KeyboardProcessor()
        windows += [w for e in typing(300, seed=seed) if (w := processor.process_event(KeyboardEvent(**e)))]

    def learn(model):
        for window in windows:
            model.learn_one(window)
    for kind in ModelType:
        assert state.orchestrator.model_store.learn_with_retry(user, kind, learn, KeyboardAnomalyModel, len(windows))
    return len(windows)


def rows(address, table):
    with psycopg.connect(address) as conn:
        return conn.execute(f"SELECT user_id, model_type, model_blob, feature_window_count, checksum FROM engine.{table} ORDER BY 1, 2").fetchall()


def test_a_model_that_a_stranger_taught_neither_judges_nor_learns_after_the_update(client, old):
    user = new_id("owner")
    taught = teach(user, range(7))
    assert taught > 300 and learned(user) == (taught, taught)
    before = rows(old, "user_behavior_models")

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
