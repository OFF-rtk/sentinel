"""
The engine's three storage classes on a real Postgres, against the behaviour written down in
specs/001-foundation/trace-engine-storage.md.
"""

import base64
import hashlib
import pickle
import threading
import time
from types import SimpleNamespace

import fakeredis
import psycopg
import pytest

from core.rules import Rules
from core.schemas.outputs import Inside
from persistence import model_store, repository
from persistence.audit_logger import AuditLogger, RecordError
from persistence.database import Database
from persistence.model_store import DamagedModel, ModelStore, ModelType
from persistence.repository import SentinelStateRepository

NOBODY_HOME = "postgresql://sentinel_engine:x@127.0.0.1:1/sentinel"


@pytest.fixture
def memory(monkeypatch):
    """Redis in memory, so these tests are only about Postgres."""
    client = fakeredis.FakeRedis(decode_responses=True)
    monkeypatch.setattr(repository, "get_redis_client", lambda: client)
    return client


@pytest.fixture
def owner(database):
    """The database owner, to look at rows and damage them. Every test starts with empty tables."""
    with psycopg.connect(database["owner"], autocommit=True) as conn:
        # A trigger copies audit records to the review queue. Emptied afterwards too: other tests look at it.
        empty = "TRUNCATE engine.user_context, engine.user_behavior_models, engine.audit_logs, engine.blocks, auditor.review_queue"
        conn.execute(empty)
        yield conn
        conn.execute(empty)


@pytest.fixture
def on(database, owner, memory, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", database["engine"])


@pytest.fixture
def down(memory, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", NOBODY_HOME)


@pytest.fixture
def off(memory, monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)


def evaluation(details=None):
    """What main.py hands to the audit logger."""
    payload = SimpleNamespace(
        rules=Rules(), eval_id="e1", session_id="s1", session_start_time=0, role="analyst", mfa_status="verified",
        client_fingerprint=None,
        request_context=SimpleNamespace(user_id="u1", ip_address="127.0.0.1", user_agent="test"),
        business_context=SimpleNamespace(
            service="bank", action_type="transfer", resource_target="a1", transaction_details=details or {}
        ),
    )
    return payload, SimpleNamespace(decision="ALLOW", risk=0.12345, anomaly_vectors=["x"], block_reason=None, inside=Inside())


class TestKnownDevices:
    def test_unknown_user(self, on):
        assert SentinelStateRepository().get_known_devices("new") == []

    def test_saved_once_and_read_back_without_redis(self, on, memory):
        repo = SentinelStateRepository()
        for device in ("laptop", "phone", "laptop"):
            repo.save_known_device("u1", device)
        memory.flushall()
        assert repo.get_known_devices("u1") == ["phone", "laptop"]
        assert repo.get_known_devices("u2") == []

    def test_the_newest_20_stay(self, on):
        repo = SentinelStateRepository()
        for n in [*range(20), 0, 20, 21]:  # d0 was proven again, so d1 and d2 are the oldest
            repo.save_known_device("u1", f"d{n}")
        assert repo.get_known_devices("u1") == [f"d{n}" for n in [*range(3, 20), 0, 20, 21]]

    def test_two_saves_at_once_keep_both_devices(self, on):
        repo = SentinelStateRepository()
        threads = [threading.Thread(target=repo.save_known_device, args=("u1", f"d{n}")) for n in range(12)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        assert sorted(repo.get_known_devices("u1")) == sorted(f"d{n}" for n in range(12))


class TestLastPlace:
    def test_one_place_for_each_user_and_device(self, off, memory):
        repo = SentinelStateRepository()
        assert repo.get_last_place("u1", "laptop") is None
        repo.save_last_place("u1", "laptop", (51.5, -0.1))
        repo.save_last_place("u1", "laptop", (47.3, -122.3))
        repo.save_last_place("u1", "phone", (51.5, -0.1))
        assert repo.get_last_place("u1", "laptop").coords == (47.3, -122.3)
        assert repo.get_last_place("u1", "phone").coords == (51.5, -0.1)
        assert repo.get_last_place("u2", "laptop") is None
        for key in memory.keys("*"):
            assert "u1" not in key and 0 < memory.ttl(key) <= 25 * 3600


class TestModels:
    def test_round_trip(self, on):
        store = ModelStore()
        assert store.load_model("u1", ModelType.HST) is None
        assert store.save_model("u1", {"a": 1}, 7, ModelType.HST)
        found = store.load_model("u1", ModelType.HST)
        assert (found.model, found.feature_window_count, found.model_version) == ({"a": 1}, 7, 1)
        assert store.load_model("u1", ModelType.IDENTITY) is None
        assert store.get_sample_count("u1", ModelType.HST) == 7
        assert store.get_sample_count("u1", ModelType.IDENTITY) == 0

    def test_a_save_with_an_old_version_is_refused(self, on):
        store = ModelStore()
        store.save_model("u1", "first", 1, ModelType.HST)
        assert store.save_model("u1", "second", 2, ModelType.HST, expected_version=1)
        assert not store.save_model("u1", "late", 3, ModelType.HST, expected_version=1)
        found = store.load_model("u1", ModelType.HST)
        assert (found.model, found.model_version) == ("second", 2)

    def test_a_save_without_a_version_starts_again_at_one(self, on):
        store = ModelStore()
        store.save_model("u1", "first", 1, ModelType.HST)
        store.save_model("u1", "second", 2, ModelType.HST, expected_version=1)
        assert store.save_model("u1", "new", 1, ModelType.HST)
        found = store.load_model("u1", ModelType.HST)
        assert (found.model, found.feature_window_count, found.model_version) == ("new", 1, 1)

    def test_learning_continues_from_the_stored_model(self, on):
        store = ModelStore()
        for n in range(3):
            assert store.learn_with_retry("u1", ModelType.HST, lambda m, n=n: m.append(n), list, 5)
        found = store.load_model("u1", ModelType.HST)
        assert (found.model, found.feature_window_count, found.model_version) == ([0, 1, 2], 15, 3)

    def test_old_uncompressed_blob_still_loads(self, on, owner):
        blob = pickle.dumps("old")
        ModelStore().save_model("u1", "x", 1, ModelType.HST)
        owner.execute("UPDATE engine.user_behavior_models SET model_blob = %s, checksum = %s",
                      (base64.b64encode(blob).decode(), hashlib.sha256(blob).hexdigest()))
        assert ModelStore().load_model("u1", ModelType.HST).model == "old"

    @pytest.mark.parametrize("damage", [
        "model_blob = model_blob || 'x'", "checksum = 'wrong'", "model_blob = 'bm90IGEgcGlja2xl', checksum = NULL",
    ])
    def test_damaged_model(self, on, owner, damage):
        """It is no "nothing there" (until issue 25 it was), and only replace_damaged() deletes it."""
        ModelStore().save_model("u1", "x", 1, ModelType.HST)
        owner.execute(f"UPDATE engine.user_behavior_models SET {damage}")
        left = lambda: owner.execute("SELECT count(*) FROM engine.user_behavior_models").fetchone()[0]
        for work in (lambda: ModelStore().load_model("u1", ModelType.HST),
                     lambda: ModelStore().learn_with_retry("u1", ModelType.HST, lambda m: None, list)):
            with pytest.raises(DamagedModel):
                work()
        assert left() == 1
        ModelStore().replace_damaged("u1")
        assert left() == 0

    def test_many_threads_at_once(self, on, owner):
        """Readers and writers together: no damaged blob, and few connections left open."""
        store, bad = ModelStore(), []
        store.save_model("u1", ["x" * 50_000], 1, ModelType.HST)

        def work():
            for _ in range(5):
                store.learn_with_retry("u1", ModelType.HST, lambda m: m.append("y" * 1000), list, 1)
                if store.load_model("u1", ModelType.HST) is None:
                    bad.append(1)

        threads = [threading.Thread(target=work) for _ in range(20)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        assert not bad
        left = owner.execute(
            "SELECT count(*) FROM pg_stat_activity WHERE usename = 'sentinel_engine' AND datname = current_database()"
        ).fetchone()[0]
        assert left <= 5


class TestAuditLog:
    def test_record_is_stored(self, on, owner):
        AuditLogger().save(*evaluation({"to": "o'brien", "amount": 1.5}))
        event_id, payload = owner.execute("SELECT event_id, payload FROM engine.audit_logs").fetchone()
        assert payload["event_id"] == event_id
        assert payload["action_context"]["details"] == {"to": "o'brien", "amount": 1.5}
        assert payload["sentinel_analysis"]["risk_score"] == 0.1235

    def test_a_record_postgres_refuses_is_an_error(self, on, owner):
        """Then the question gets no answer (FR-013). Before issue 22 this was only a line in the log."""
        with pytest.raises(RecordError):
            AuditLogger().save(*evaluation({"to": "\0"}))
        assert owner.execute("SELECT count(*) FROM engine.audit_logs").fetchone()[0] == 0


class TestTrouble:
    def test_database_down(self, down, memory):
        """Every read and write raises (FR-017). Until issue 25 most of them said "nothing there", and it doesn't take long."""
        began = time.monotonic()
        repo, store, audit = SentinelStateRepository(), ModelStore(), AuditLogger()
        for lost in (
            lambda: repo.save_known_device("u1", "laptop"), lambda: repo.get_known_devices("u1"),
            lambda: store.load_model("u1"), lambda: store.save_model("u1", "x", 1), lambda: store.get_sample_count("u1"),
            lambda: store.learn_with_retry("u1", ModelType.HST, lambda m: None, list),
        ):
            with pytest.raises(psycopg.Error):
                lost()
        for lost in (lambda: audit.save(*evaluation()), lambda: audit.find_block("s", "u", None)):
            with pytest.raises(RecordError):
                lost()
        assert time.monotonic() - began < 5

    def test_a_failed_read_never_replaces_a_learned_model(self, on, monkeypatch):
        """Only the read fails, the write after it would work. Then a model that learned 500 windows became one with 5."""
        store = ModelStore()
        store.save_model("u1", ["learned"], 500, ModelType.HST)
        real = Database.execute

        def read_fails(self, sql, params):
            if sql == model_store.SELECT_MODEL:
                raise psycopg.OperationalError("away")
            return real(self, sql, params)

        with monkeypatch.context() as broken:
            broken.setattr(Database, "execute", read_fails)  # the class: undone on the shared object it would hide later changes of the class
            with pytest.raises(psycopg.Error):
                store.learn_with_retry("u1", ModelType.HST, lambda m: m.append("new"), list, 5)
        found = store.load_model("u1", ModelType.HST)
        assert (found.model, found.feature_window_count) == (["learned"], 500)

    def test_two_threads_that_teach_at_once_both_count(self, on):
        store = ModelStore()
        store.save_model("u1", [], 0, ModelType.HST)

        def learn(model):
            time.sleep(0.05)
            model.append("x")

        threads = [threading.Thread(target=store.learn_with_retry, args=("u1", ModelType.HST, learn, list, 1)) for _ in range(5)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        found = store.load_model("u1", ModelType.HST)
        assert (len(found.model), found.feature_window_count) == (5, 5)

    def test_no_address(self, off, caplog):
        repo, store, audit = SentinelStateRepository(), ModelStore(), AuditLogger()
        assert caplog.text.count("DATABASE_URL is not set") == 3
        assert repo.get_known_devices("u1") == []
        assert store.load_model("u1") is None
        assert store.save_model("u1", "x", 1) is False
        assert store.get_sample_count("u1") == 0
        with pytest.raises(RecordError):
            audit.save(*evaluation())

    def test_a_restarted_database_is_not_a_failed_read(self, on, owner):
        """A connection that died while idle is replaced: the model must not look missing."""
        store = ModelStore()
        store.save_model("u1", "x", 1, ModelType.HST)
        owner.execute(
            "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
            "WHERE usename = 'sentinel_engine' AND datname = current_database()"
        )
        time.sleep(0.2)
        assert store.load_model("u1", ModelType.HST).model == "x"
