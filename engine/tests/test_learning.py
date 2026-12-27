"""
The typing model keeps learning, however much is typed and however it is sent (FR-010, SC-004).

Everything goes through the real orchestrator, Redis and Postgres. The typing is made up.
"""

import base64
import json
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
    if orchestrator.repo.get_session(session) is None:
        orchestrator.repo.start_session(session, user, "laptop")
    orchestrator.process_keyboard_stream(
        KeyboardStreamPayload(session_id=session, user_id=user, batch_id=batch, events=events))


def ask(orchestrator, user, session):
    orchestrator.context_processor.repo.save_known_device(user, "laptop")  # only proven sessions teach (FR-009)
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


# --- P-037: the size of a batch --------------------------------------------------

def cut(events, sizes):
    """The events in pieces of these sizes, over and over. An odd size cuts a key press in two."""
    pieces, at = [], 0
    while at < len(events):
        size = sizes[len(pieces) % len(sizes)]
        pieces.append(events[at:at + size])
        at += size
    return pieces


@pytest.mark.parametrize("sizes", [[1], [2], [6], [7, 1, 30], [99], [100], [250]], ids=str)
def test_the_same_typing_gives_the_same_windows_in_batches_of_any_size(orchestrator, sizes):
    events, whole, pieces = typing(300), new_id("whole"), new_id("pieces")
    send(orchestrator, whole, whole, events)
    for number, piece in enumerate(cut(events, sizes), start=1):
        send(orchestrator, pieces, pieces, piece, batch=number)

    one, many = (orchestrator.repo.get_keyboard_state(s).completed_windows for s in (whole, pieces))
    assert [w["features"] for w in many] == [w["features"] for w in one]
    counts = [orchestrator.repo.get_session(s).keyboard_window_count for s in (whole, pieces)]
    assert counts == [51, 51]


def test_an_answer_between_two_batches_loses_no_window(orchestrator):
    """300 keys give 51 windows. They are all learned, each once, when a question comes in between."""
    user, session = new_id("user"), new_id("session")
    for number, piece in enumerate(cut(typing(300), [100]), start=1):
        send(orchestrator, user, session, piece, batch=number)
        ask(orchestrator, user, session)
    assert learned(orchestrator, user) == 51


def test_five_users_go_on_learning_past_50_windows_in_small_batches(orchestrator):
    """SC-004 in short. In full, with 3,060 keys each, it is an attack test against a running engine."""
    counts = []
    for person in range(5):
        user = new_id("user")
        for visit, (keys, size) in enumerate([(145, 290), (145, 290), (120, 6)]):  # 20 + 20 windows, then 3 keys at a time
            session = new_id("session")
            for number, piece in enumerate(cut(typing(keys, seed=person * 10 + visit), [size]), start=1):
                send(orchestrator, user, session, piece, batch=number)
                if size == 290 or number % 20 == 0:
                    ask(orchestrator, user, session)
        counts.append(learned(orchestrator, user))
    assert min(counts) > 50, counts


def test_no_typed_character_waits_in_redis_after_its_key_is_up(orchestrator):
    session = new_id("session")
    send(orchestrator, session, session, [{"key": k, "event_type": kind, "timestamp": 1000.0 + i * 100 + (50 if kind == "UP" else 0)}
                                          for i, k in enumerate("\u00e9\u00df\u00e7") for kind in ("DOWN", "UP")])
    stored = orchestrator.repo.client.get(orchestrator.repo._keyboard_key(session))
    assert not any(json.dumps(k)[1:-1] in stored for k in "\u00e9\u00df\u00e7")


def test_a_session_saved_by_the_version_before_goes_on(orchestrator):
    """It was saved with the raw events that waited. They are left out, and typing goes on."""
    session = new_id("session")
    orchestrator.repo.client.set(orchestrator.repo._keyboard_key(session), json.dumps({
        "completed_windows": [], "pending_events": typing(10), "last_score": 0.0, "last_event_ts": 1.0}))
    send(orchestrator, session, session, typing(50))
    assert len(orchestrator.repo.get_keyboard_state(session).completed_windows) == 1
