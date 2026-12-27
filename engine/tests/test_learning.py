"""
The typing model keeps learning, however much is typed and however it is sent (FR-010, SC-004).

Everything goes through the real orchestrator, Redis and Postgres. The typing is made up.
"""

import base64
import pickle
import random
import subprocess
import sys
import time
import uuid

import pytest

from core.orchestrator import SentinelOrchestrator
from core.schemas.inputs import EvaluatePayload, KeyboardStreamPayload
from persistence.model_store import ModelStore, ModelType
from persistence.session_repository import SessionRepository
from tests.test_same_decisions import old_engine

pytestmark = [pytest.mark.usefixtures("local_stack"), pytest.mark.integration]


@pytest.fixture
def orchestrator():
    return SentinelOrchestrator(repo=SessionRepository(), model_store=ModelStore())


def new_id(kind):
    return f"learning_{kind}_{uuid.uuid4().hex[:8]}"


def typing(keys, seed=1):
    """Made-up typing with human-like variation: DOWN and UP of every key, in the order they happen."""
    rng = random.Random(seed)
    events, t = [], time.time() * 1000 - keys * 220
    for _ in range(keys):
        key, hold = rng.choice("abcdefghijklmnopqrstuvwxyz "), max(40, rng.gauss(95, 18))
        events += [{"key": key, "event_type": "DOWN", "timestamp": t}, {"key": key, "event_type": "UP", "timestamp": t + hold}]
        t += hold + rng.gauss(90, 60)  # sometimes the next key goes down before this one is up
    return sorted(events, key=lambda e: e["timestamp"])


def send(orchestrator, user, session, events, batch=1):
    orchestrator.process_keyboard_stream(
        KeyboardStreamPayload(session_id=session, user_id=user, batch_id=batch, events=events))


def ask(orchestrator, user, session):
    return orchestrator.evaluate(EvaluatePayload(
        session_id=session, role="seller", mfa_status="verified", session_start_time=time.time() * 1000 - 60_000,
        client_fingerprint={"device_id": "laptop"},
        request_context={"ip_address": "192.168.1.100", "user_agent": "Mozilla/5.0 (X11; Linux x86_64) Firefox/140.0",
                         "endpoint": "/withdraw", "method": "POST", "user_id": user},
        business_context={"service": "payouts", "action_type": "view", "resource_target": "demo_account"}))


def learned(orchestrator, user):
    stored = orchestrator.model_store.load_model(user, ModelType.HST)
    return stored.feature_window_count if stored else 0


# --- PRIV-1: exactly 50 windows ------------------------------------------------

@pytest.mark.parametrize("batches", [(145, 145, 95), (145, 145, 145)], ids=["exactly 50", "control: jumps from 40 to 60"])
def test_typing_is_accepted_past_50_windows(orchestrator, batches):
    user = new_id("user")
    for i, keys in enumerate(batches):  # 145 keys in one batch give 20 windows, 95 give 10
        session = new_id("session")
        send(orchestrator, user, session, typing(keys, seed=i))
        ask(orchestrator, user, session)
    before = learned(orchestrator, user)
    assert before == (50 if batches[-1] == 95 else 60)

    session = new_id("session")
    send(orchestrator, user, session, typing(145, seed=9))
    ask(orchestrator, user, session)
    assert learned(orchestrator, user) > before


def test_a_model_that_got_stuck_on_v2_1_works_again(orchestrator, tmp_path):
    """A model made and saved by the code of v2.1, with 50 windows, as it stands in a database today."""
    made_by_v2_1 = subprocess.run([sys.executable, "-c", """
import base64, pickle, random, sys, types
sys.modules["supabase"] = types.SimpleNamespace(create_client=None, Client=None)  # hosted storage, not used here
from core.models.keyboard import KeyboardAnomalyModel
rng, model = random.Random(3), KeyboardAnomalyModel()
for _ in range(50):
    model.learn_one({"dwell_time_mean": rng.gauss(95, 5), "dwell_time_std": rng.gauss(18, 2),
                     "flight_time_mean": rng.gauss(90, 8), "flight_time_std": rng.gauss(60, 4), "error_rate": 0.0})
print(base64.b64encode(pickle.dumps(model)).decode())
"""], cwd=old_engine(tmp_path / "v2.1"), capture_output=True, text=True, check=True).stdout
    user, session = new_id("stuck"), new_id("session")
    assert orchestrator.model_store.save_model(user, pickle.loads(base64.b64decode(made_by_v2_1)), 50, ModelType.HST)

    send(orchestrator, user, session, typing(145))
    ask(orchestrator, user, session)
    assert learned(orchestrator, user) > 50
