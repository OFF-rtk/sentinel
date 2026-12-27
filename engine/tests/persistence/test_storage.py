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

from persistence import repository
from persistence.audit_logger import AuditLogger, RecordError
from persistence.model_store import ModelStore, ModelType
from persistence.repository import SentinelStateRepository

NOBODY_HOME = "postgresql://sentinel_engine:x@127.0.0.1:1/sentinel"
PLACE = {"city": "London", "country": "GB", "coords": [51.5, -0.1]}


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
        eval_id="e1", session_id="s1", session_start_time=0, role="analyst", mfa_status="verified",
        client_fingerprint=None,
        request_context=SimpleNamespace(user_id="u1", ip_address="127.0.0.1", user_agent="test"),
        business_context=SimpleNamespace(
            service="bank", action_type="transfer", resource_target="a1", transaction_details=details or {}
        ),
    )
    return payload, SimpleNamespace(decision="ALLOW", risk=0.12345, anomaly_vectors=["x"], block_reason=None)


class TestKnownDevices:
    def test_unknown_user(self, on):
        assert SentinelStateRepository().get_trusted_context("new") is None

    def test_saved_and_read_back_without_redis(self, on, memory):
        repo = SentinelStateRepository()
        repo.save_trusted_context("u1", "laptop", "10.0.0.1", PLACE)
        repo.save_trusted_context("u1", "phone", "10.0.0.2", PLACE)
        repo.save_trusted_context("u1", "phone", "10.0.0.3", None)
        assert repo.get_trusted_context("u1")["source"] == "redis"

        memory.flushall()
        assert repo.get_trusted_context("u1") == {
            "known_devices": ["laptop", "phone"], "last_ip": "10.0.0.3", "last_geo_data": {}, "source": "postgres",
        }
        assert memory.smembers("PROFILE:u1:devices") == {"laptop", "phone"}

    def test_empty_device(self, on, memory):
        repo = SentinelStateRepository()
        repo.save_trusted_context("u1", "", "10.0.0.1", PLACE)
        assert repo.get_trusted_context("u1") is None
        repo.save_trusted_context("u1", "", "10.0.0.1", PLACE)
        assert repo.get_trusted_context("u1")["known_devices"] == [""]

    def test_two_saves_at_once_keep_both_devices(self, on, owner):
        repo = SentinelStateRepository()
        threads = [threading.Thread(target=repo.save_trusted_context, args=("u1", f"d{n}", "10.0.0.1", PLACE))
                   for n in range(12)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        saved = owner.execute("SELECT known_devices FROM engine.user_context WHERE user_id = 'u1'").fetchone()[0]
        assert sorted(saved) == sorted(f"d{n}" for n in range(12))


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

    @pytest.mark.parametrize("damage, row_stays", [
        ("model_blob = model_blob || 'x'", False),
        ("checksum = 'wrong'", True),
        ("model_blob = 'bm90IGEgcGlja2xl', checksum = NULL", False),
    ])
    def test_damaged_model(self, on, owner, damage, row_stays):
        ModelStore().save_model("u1", "x", 1, ModelType.HST)
        owner.execute(f"UPDATE engine.user_behavior_models SET {damage}")
        assert ModelStore().load_model("u1", ModelType.HST) is None
        assert owner.execute("SELECT count(*) FROM engine.user_behavior_models").fetchone()[0] == row_stays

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
        """Only a lost record raises, the other answers are the ones in the trace, and it doesn't take long."""
        began = time.monotonic()
        repo, store, audit = SentinelStateRepository(), ModelStore(), AuditLogger()
        repo.save_trusted_context("u1", "laptop", "10.0.0.1", PLACE)
        assert memory.smembers("PROFILE:u1:devices") == {"laptop"}
        assert repo.get_trusted_context("u2") is None
        assert store.load_model("u1") is None
        assert store.save_model("u1", "x", 1) is False
        assert store.learn_with_retry("u1", ModelType.HST, lambda m: None, list) is False
        assert store.get_sample_count("u1") == 0
        for lost in (lambda: audit.save(*evaluation()), lambda: audit.find_block(evaluation()[0])):
            with pytest.raises(RecordError):
                lost()
        assert time.monotonic() - began < 5

    def test_no_address(self, off, caplog):
        repo, store, audit = SentinelStateRepository(), ModelStore(), AuditLogger()
        assert caplog.text.count("DATABASE_URL is not set") == 3
        repo.save_trusted_context("u1", "laptop", "10.0.0.1", PLACE)
        assert repo.get_trusted_context("u2") is None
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
