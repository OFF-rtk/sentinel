"""The auditor's tests run on the local stack (compose.yaml), in a database of their own. No hosted service, no keys."""

import importlib.util
import os
import sys
import uuid
from pathlib import Path
from urllib.parse import urlsplit

import psycopg
import pytest
from dotenv import load_dotenv

REPO = Path(__file__).resolve().parents[3]
SERVICES = ("engine", "auditor", "dashboard")
sys.path.insert(0, str(REPO / "auditor" / "api"))

load_dotenv(REPO / ".env")  # made by scripts/create-env.sh; variables that are already set win


def local_address(name):
    address = os.environ.get(name)
    if not address:
        pytest.exit(f"{name} is not set: run scripts/create-env.sh and docker compose up (see README.md)")
    if urlsplit(address).hostname not in ("127.0.0.1", "localhost"):
        pytest.exit(f"{name} is not on this computer. The tests only use the local stack.")
    return address


def with_database(address, database, user=None, password=None):
    parts = urlsplit(address)
    login = f"{user}:{password}" if user else parts.netloc.rpartition("@")[0]
    return parts._replace(netloc=f"{login}@{parts.hostname}:{parts.port}", path=f"/{database}").geturl()


OWNER = local_address("ADMIN_DATABASE_URL")
TEST_DATABASE = f"sentinel_auditor_test_{os.getpid()}"
ADDRESS = {s: with_database(OWNER, TEST_DATABASE, f"sentinel_{s}", os.environ[f"{s.upper()}_DB_PASSWORD"])
           for s in SERVICES} | {"owner": with_database(OWNER, TEST_DATABASE)}

# Before the auditor is imported: it reads these once.
os.environ["DATABASE_URL"] = ADDRESS["auditor"]
os.environ["REDIS_URL"] = with_database(local_address("REDIS_URL"), "14")  # only these tests use 14
os.environ["GROQ_API_KEY"] = ""


@pytest.fixture(scope="session", autouse=True)
def database():
    """Built by the migrations, dropped at the end."""
    spec = importlib.util.spec_from_file_location("migrate", REPO / "db" / "migrate.py")
    migrate = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migrate)
    with psycopg.connect(OWNER, autocommit=True, connect_timeout=5) as conn:
        conn.execute(f"CREATE DATABASE {TEST_DATABASE}")
    try:
        migrate.migrate(ADDRESS["owner"], {s: os.environ[f"{s.upper()}_DB_PASSWORD"] for s in SERVICES})
        yield
    finally:
        with psycopg.connect(OWNER, autocommit=True) as conn:
            conn.execute(f"DROP DATABASE {TEST_DATABASE} WITH (FORCE)")


@pytest.fixture(autouse=True)
def clean(database):
    """Every test starts with empty tables and an empty Redis."""
    import redis
    redis.Redis.from_url(os.environ["REDIS_URL"]).flushdb()
    with psycopg.connect(ADDRESS["owner"], autocommit=True) as conn:
        conn.execute("TRUNCATE engine.audit_logs, auditor.agent_traces, auditor.documents")
        if conn.execute("SELECT to_regclass('auditor.review_queue')").fetchone()[0]:
            conn.execute("TRUNCATE auditor.review_queue")


def query(sql, params=(), login="owner"):
    with psycopg.connect(ADDRESS[login], autocommit=True) as conn:
        cursor = conn.execute(sql, params)
        return cursor.fetchall() if cursor.description else []


@pytest.fixture
def evaluate():
    """What the engine does after /evaluate: add one audit record, with its own login."""
    def add(user="maker", risk=0.9, decision="BLOCK", signs=("mouse_teleportation_1.00",)):
        event = f"evt_{uuid.uuid4()}"
        payload = {"event_id": event, "actor": {"user_id": user},
                   "sentinel_analysis": {"risk_score": risk, "decision": decision, "anomaly_vectors": list(signs)}}
        query("INSERT INTO engine.audit_logs (event_id, payload) VALUES (%s, %s)",
              (event, psycopg.types.json.Jsonb(payload)), "engine")
        return event
    return add


class FakeEmbeddings:
    """Turns a text into 384 numbers without the real model: each known word is one direction."""
    WORDS = ("travel", "transfer", "simulator", "nothing")

    def embed_query(self, text):
        vector = [1.0 if word in text.lower() else 0.0 for word in self.WORDS] + [0.0] * 380
        return vector if any(vector) else [0.0] * 383 + [1.0]

    def embed_documents(self, texts):
        return [self.embed_query(t) for t in texts]


@pytest.fixture
def fake_embeddings(monkeypatch):
    from agents import intel, policies
    for module in (intel, policies):
        monkeypatch.setattr(module, "get_embeddings", FakeEmbeddings)
