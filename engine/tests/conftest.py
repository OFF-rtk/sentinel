"""
Sentinel-ML Test Suite - Shared Fixtures

This module provides common fixtures used across all test modules.
Import these fixtures by simply including them as test function parameters.
"""

import csv
import hashlib
import importlib.util
import os
import secrets
import pytest
from contextvars import ContextVar
from pathlib import Path
from urllib.parse import urlsplit

import psycopg
import redis
from dotenv import load_dotenv

from core.processors.keyboard import KeyboardProcessor
from core.processors.mouse import MouseProcessor
from core.models.keyboard import KeyboardAnomalyModel
from core.models.mouse import PhysicsMouseModel, MouseSessionTracker
from core.models.navigator import NavigatorPolicyEngine
from core.schemas.inputs import KeyboardEvent, KeyEventType, MouseEvent, MouseEventType
from persistence import apps


# =============================================================================
# Path Constants
# =============================================================================

ASSETS_DIR = Path(__file__).parent / "assets"
HUMAN_KEYBOARD_CSV = ASSETS_DIR / "human_keyboard_recording.csv"
HUMAN_MOUSE_CSV = ASSETS_DIR / "human_mouse_recording.csv"


# =============================================================================
# The local stack: Postgres and Redis from the compose.yaml at the top of the repo
# =============================================================================

REPO = Path(__file__).resolve().parents[2]
LOCAL_HOSTS = {"127.0.0.1", "localhost"}
SERVICES = ("engine", "auditor", "dashboard")

load_dotenv(REPO / ".env")  # made by scripts/create-env.sh; variables that are already set win
# A new key for each run, not the one in .env. Some tests import this file as `tests.conftest`, so Python loads it twice: the second
# time must find the same key (P-053).
APP_KEY = os.environ["SENTINEL_APP_KEY"] = os.environ.setdefault("SENTINEL_TEST_APP_KEY", secrets.token_hex(24))

# Many tests look into the engine's storage themselves, outside of any request. There they are the first app, whose key APP_KEY is.
# In a request the engine sets the app from the key. test_apps.py tests that without this there is no app.
FIRST_APP = apps.App("first", 100_000, 100_000, 100_000)
apps._serving = ContextVar("app", default=FIRST_APP)


def app_client(device=None):
    """
    A client that behaves like an app: it sends the key, and a session the engine doesn't know yet is started first.
    
    The tests that use it choose the names of their sessions, so it starts them in the engine's storage and not with
    POST /sessions. `device` is the session's device when its first request names none. tests/test_app_keys.py tests
    the real way.
    """
    from fastapi.testclient import TestClient
    from main import app, state

    class AppClient(TestClient):
        def post(self, url, **request):
            reply = super().post(url, **request)
            body = request.get("json")
            if reply.status_code != 404 or not body:
                return reply
            user = body.get("user_id") or body["request_context"]["user_id"]
            named = body.get("client_fingerprint") if url == "/evaluate" else {"device_id": device}
            state.repo.start_session(body["session_id"], user, (named or {}).get("device_id"))
            return super().post(url, **request)

    return AppClient(app, raise_server_exceptions=False, headers={"Authorization": f"Bearer {APP_KEY}"})


def local_address(name):
    """An address from the settings. Tests never touch anything outside this computer."""
    address = os.environ.get(name)
    if not address:
        pytest.fail(f"{name} is not set: run scripts/create-env.sh and docker compose up (see README.md)")
    if urlsplit(address).hostname not in LOCAL_HOSTS:
        pytest.fail(f"{name} is not on this computer. The tests only use the local stack.")
    return address


def load_migrate():
    """db/migrate.py as a module."""
    spec = importlib.util.spec_from_file_location("migrate", REPO / "db" / "migrate.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def with_database(address, database, user=None, password=None):
    """The same address, for another database and login."""
    parts = urlsplit(address)
    login = f"{user}:{password}" if user else parts.netloc.rpartition("@")[0]
    return parts._replace(netloc=f"{login}@{parts.hostname}:{parts.port}", path=f"/{database}").geturl()


@pytest.fixture(scope="session")
def database():
    """A new database, built by the migrations and dropped at the end. Gives the address for each login."""
    owner = local_address("ADMIN_DATABASE_URL")
    name = f"sentinel_test_{os.getpid()}"
    with psycopg.connect(owner, autocommit=True, connect_timeout=5) as conn:
        conn.execute(f"CREATE DATABASE {name}")
    try:
        addresses = {"owner": with_database(owner, name)}
        passwords = {s: os.environ[f"{s.upper()}_DB_PASSWORD"] for s in SERVICES}
        load_migrate().migrate(addresses["owner"], passwords, first_key=hashlib.sha256(APP_KEY.encode()).digest())
        with psycopg.connect(addresses["owner"]) as conn:  # the tests ask faster than an app. test_apps.py is about these limits
            conn.execute("SELECT engine.set_limits('first', 100000, 100000, 100000)")
        for service in SERVICES:
            addresses[service] = with_database(owner, name, f"sentinel_{service}", passwords[service])
        yield addresses
    finally:
        with psycopg.connect(owner, autocommit=True) as conn:
            conn.execute(f"DROP DATABASE {name} WITH (FORCE)")


@pytest.fixture(scope="session")
def local_stack(database):
    """Point the engine at the test database, and at Redis database 15, which only the tests use."""
    os.environ["DATABASE_URL"] = database["engine"]
    os.environ["REDIS_URL"] = with_database(local_address("REDIS_URL"), "15")
    redis.Redis.from_url(os.environ["REDIS_URL"]).flushdb()
    from persistence.deletion import Cleaner
    Cleaner.FIRST_AFTER = 3600.0  # it would work in the middle of a test. test_old_data.py is about it


# =============================================================================
# An app that is connected through /v1 (tests/v1)
# =============================================================================

@pytest.fixture(scope="module")
def http(local_stack):
    from fastapi.testclient import TestClient
    from main import app
    with TestClient(app, raise_server_exceptions=False) as http:
        yield http


@pytest.fixture
def owner(database):
    """The database owner's login: the engine's own can't read the records."""
    with psycopg.connect(database["owner"], autocommit=True) as conn:
        yield conn


@pytest.fixture
def shop(http, owner, monkeypatch):
    """An app nobody has used yet, without a limit that a fast test would reach."""
    from main import state
    from tests.v1.helpers import Shop
    for name in ("STREAM_RATE_LIMIT", "USER_STREAM_RATE_LIMIT", "EVAL_RATE_LIMIT", "USER_EVAL_RATE_LIMIT"):
        monkeypatch.setattr(state.repo, name, 100_000)
    return Shop(http, owner)


# =============================================================================
# Processor Fixtures
# =============================================================================

@pytest.fixture
def keyboard_processor():
    """Fresh KeyboardProcessor for each test."""
    return KeyboardProcessor()


@pytest.fixture
def mouse_processor():
    """Fresh MouseProcessor for each test."""
    return MouseProcessor()


# =============================================================================
# Model Fixtures
# =============================================================================

@pytest.fixture
def keyboard_model():
    """Fresh KeyboardAnomalyModel for each test."""
    return KeyboardAnomalyModel()


@pytest.fixture
def mouse_model():
    """Fresh PhysicsMouseModel for each test."""
    return PhysicsMouseModel()


@pytest.fixture
def mouse_session_tracker():
    """Fresh MouseSessionTracker for each test."""
    return MouseSessionTracker()


@pytest.fixture
def navigator_engine():
    """Fresh NavigatorPolicyEngine for each test."""
    return NavigatorPolicyEngine()


# =============================================================================
# Human Data Fixtures
# =============================================================================

@pytest.fixture
def human_keyboard_events():
    """Load human keyboard recording from CSV."""
    if not HUMAN_KEYBOARD_CSV.exists():
        pytest.skip(f"Human keyboard recording not found: {HUMAN_KEYBOARD_CSV}")
    
    events = []
    with open(HUMAN_KEYBOARD_CSV, newline='') as f:
        reader = csv.DictReader(f)
        for row in reader:
            event_type = KeyEventType.DOWN if row['event_type'] == 'DOWN' else KeyEventType.UP
            events.append(KeyboardEvent(
                key=row['key'],
                event_type=event_type,
                timestamp=float(row['timestamp'])
            ))
    
    return events


@pytest.fixture
def human_mouse_events():
    """Load human mouse recording from CSV."""
    if not HUMAN_MOUSE_CSV.exists():
        pytest.skip(f"Human mouse recording not found: {HUMAN_MOUSE_CSV}")
    
    events = []
    with open(HUMAN_MOUSE_CSV, newline='') as f:
        reader = csv.DictReader(f)
        for row in reader:
            event_type = MouseEventType.CLICK if row['event_type'] == 'CLICK' else MouseEventType.MOVE
            events.append(MouseEvent(
                x=int(row['x']),
                y=int(row['y']),
                event_type=event_type,
                timestamp=float(row['timestamp'])
            ))
    
    return events


# =============================================================================
# Feature Extraction Fixtures
# =============================================================================

@pytest.fixture
def human_keyboard_features(keyboard_processor, human_keyboard_events):
    """Extract keyboard features from human recording."""
    features_list = []
    
    for event in human_keyboard_events:
        result = keyboard_processor.process_event(event)
        if result is not None:
            features_list.append(result)
    
    return features_list


@pytest.fixture
def human_mouse_features(mouse_processor, human_mouse_events):
    """Extract mouse stroke features from human recording."""
    features_list = []
    
    for event in human_mouse_events[:5000]:  # Limit for speed
        result = mouse_processor.process_event(event)
        if result is not None:
            features_list.append(result)
    
    return features_list


# =============================================================================
# Bot Pattern Generators
# =============================================================================

@pytest.fixture
def bot_keyboard_constant():
    """Bot keyboard features: perfect timing, zero variance."""
    return {
        "dwell_time_mean": 100.0,
        "dwell_time_std": 0.5,
        "flight_time_mean": 50.0,
        "flight_time_std": 0.5,
        "error_rate": 0.0
    }


@pytest.fixture
def bot_keyboard_fast():
    """Bot keyboard features: impossibly fast typing."""
    return {
        "dwell_time_mean": 1.0,
        "dwell_time_std": 0.1,
        "flight_time_mean": 1.0,
        "flight_time_std": 0.1,
        "error_rate": 0.0
    }


@pytest.fixture
def bot_mouse_teleport():
    """Bot mouse features: teleport speed (Tier 1 fail)."""
    return {
        "velocity_mean": 5.0,
        "velocity_std": 1.0,
        "velocity_max": 15.0,
        "path_distance": 200.0,
        "linearity_error": 5.0,
        "time_diff_std": 10.0,
        "segment_count": 20,
    }


@pytest.fixture
def bot_mouse_perfect_line():
    """Bot mouse features: impossibly straight line (Tier 1 fail)."""
    return {
        "velocity_mean": 2.0,
        "velocity_std": 0.5,
        "velocity_max": 3.0,
        "path_distance": 350.0,
        "linearity_error": 0.1,
        "time_diff_std": 5.0,
        "segment_count": 25,
    }


# =============================================================================
# Helper Functions
# =============================================================================

def make_keyboard_event(key: str, event_type: KeyEventType, timestamp: float) -> KeyboardEvent:
    """Helper to create KeyboardEvent."""
    return KeyboardEvent(key=key, event_type=event_type, timestamp=timestamp)


def make_mouse_event(x: int, y: int, event_type: MouseEventType, timestamp: float) -> MouseEvent:
    """Helper to create MouseEvent."""
    return MouseEvent(x=x, y=y, event_type=event_type, timestamp=timestamp)
