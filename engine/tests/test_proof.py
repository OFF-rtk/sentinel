"""
A stranger does not become the owner (FR-007, FR-008, FR-009, FR-011, FR-022, US2, US4/4).

Everything goes through the real API, Redis and Postgres. The typing is made up, except where a test says "recorded".
"""

import json
import time

import psycopg
import pytest
from fastapi.testclient import TestClient

from main import app, state
from persistence.model_store import ModelType
from persistence.session_repository import KeyboardState
from tests.replay.sessions import _typing, keyboard_recording
from tests.test_app_keys import KEY, batch
from tests.test_bad_input import empty_redis, moves, new_id, stored, typing  # noqa: F401 (empty_redis runs by itself)
from tests.test_blocks import App, enter_clicks, jump, line, now_ms

import random

pytestmark = [pytest.mark.usefixtures("local_stack"), pytest.mark.integration]

LONDON, MILTON = (51.5, -0.1), (47.3, -122.3)
MINUTE = 60


@pytest.fixture(scope="module")
def client():
    with TestClient(app, raise_server_exceptions=False, headers=KEY) as client:
        yield client


@pytest.fixture(autouse=True)
def no_rate_limit(monkeypatch):
    """The tests type faster than a person."""
    for name in ("STREAM_RATE_LIMIT", "USER_STREAM_RATE_LIMIT", "EVAL_RATE_LIMIT", "USER_EVAL_RATE_LIMIT"):
        monkeypatch.setattr(state.repo, name, 100_000)


@pytest.fixture
def later(monkeypatch):
    """Moves the engine's clock."""
    real, ahead = time.time, [0.0]
    monkeypatch.setattr(time, "time", lambda: real() + ahead[0])

    def move(seconds):
        ahead[0] += seconds
    return move


def prove(session, user=None):
    return session.client.post(f"/sessions/{session.id}/proof", json={"user_id": user or session.user})


def proven(client, user, device="laptop"):
    session = App(client, user, device)
    assert prove(session).status_code == 204
    return session


def learned(user):
    """Windows in the typing model and in the identity model."""
    return tuple(state.orchestrator.model_store.get_sample_count(user, kind) for kind in (ModelType.HST, ModelType.IDENTITY))


def known_devices(user):
    return state.orchestrator.context_processor.repo.get_known_devices(user)


def robot(keys, seed=1):
    return _typing(random.Random(seed), keys, 50, 50, 0)


def trained(client, visits=8):
    """An owner with a known laptop, whose models learned 160 windows of made-up typing."""
    user = new_id("owner")
    proven(client, user).send("mouse", moves())
    for visit in range(visits):
        session = App(client, user).send("keyboard", typing(145, seed=visit))
        assert session.decision() == "ALLOW"
    return user


# --- The proof itself (FR-008) ------------------------------------------------------------

def test_only_the_app_can_say_it_for_the_sessions_own_user(client, database):
    session = App(client, new_id("user"))
    before = stored(database)
    assert client.post(f"/sessions/{session.id}/proof", json={"user_id": session.user}, headers={"Authorization": "Bearer x"}).status_code == 401
    assert prove(session, "someone_else").status_code == 403
    assert client.post("/sessions/nobody_started_this/proof", json={"user_id": session.user}).status_code == 404
    assert client.post(f"/sessions/{session.id}/proof", json={}).status_code == 422
    assert client.post(f"/sessions/{'x' * 300}/proof", json={"user_id": session.user}).status_code == 422
    assert stored(database) == before


def test_a_blocked_session_takes_no_proof(client):
    session = App(client, new_id("user")).send("mouse", line())
    assert session.decision() == "BLOCK"
    assert prove(session).status_code == 409
    assert not known_devices(session.user)
    assert session.ask().json()["mode"] == "BANNED"


def test_a_proof_that_cannot_be_saved_counts_for_nothing(client, monkeypatch):
    session = App(client, new_id("user")).like_a_person()

    def away(*args, **kwargs):
        raise psycopg.OperationalError("away")

    with monkeypatch.context() as broken:
        broken.setattr("persistence.database.Database.execute", away)
        assert prove(session).status_code == 503
    assert session.decision() == "CHALLENGE"
    assert not known_devices(session.user)


# --- A stranger stays a stranger (FR-007, FR-008, US2/1, SC-002) ------------------------------

@pytest.mark.parametrize("device", ["strangers_device", None, ""], ids=["own device", "no device", "empty device"])
def test_a_stranger_is_never_allowed_whatever_they_asked_before(client, later, device):
    user = trained(client)
    before, stranger = learned(user), App(client, user, device).send("mouse", moves())
    got = []
    for step in range(20):
        stranger.send("keyboard", typing(60, seed=500 + step))
        got.append(stranger.ask().json().get("decision", "refused"))  # refused: strange typing got the session blocked
        later(3)
    assert "ALLOW" not in got and got[0] == "CHALLENGE"
    assert known_devices(user) == ["laptop"]
    assert learned(user) == before
    assert state.repo.get_session(stranger.id).trust_score == 0


def test_the_first_device_of_an_account_needs_the_proof_too(client):
    session = App(client, new_id("user")).like_a_person()
    assert session.decision() == "CHALLENGE"
    assert not known_devices(session.user)
    assert learned(session.user) == (0, 0)


def test_a_device_remembered_without_proof_by_an_older_version_is_unknown(client, database):
    user = new_id("user")
    with psycopg.connect(database["owner"], autocommit=True) as conn:
        conn.execute("INSERT INTO engine.user_context (app, user_id, known_devices) VALUES ('first', %s, '{laptop}')", (user,))
    state.repo.client.sadd(f"PROFILE:{user}:devices", "laptop")
    assert App(client, user).like_a_person().decision() == "CHALLENGE"


# --- The owner gets in with one proof (US2/4) ------------------------------------------------

def test_one_proof_is_enough_for_several_actions_and_for_later_visits(client, database):
    session = App(client, trained(client), "new_laptop").like_a_person()
    assert session.decision() == "CHALLENGE"
    assert prove(session).status_code == 204
    assert [session.decision() for _ in range(6)] == ["ALLOW"] * 6
    assert sorted(known_devices(session.user)) == ["laptop", "new_laptop"]

    state.repo.client.flushdb()  # Postgres remembers it
    assert App(client, session.user, "new_laptop").like_a_person().decision() == "ALLOW"
    assert App(client, session.user, "another").like_a_person().decision() == "CHALLENGE"


def test_a_proof_in_another_session_also_lets_this_one_in_and_the_auditor_is_told_no_more(client, database):
    """The device is the user's from then on. The database can't say in which session the code was typed, so no text may claim it was this one."""
    first = App(client, new_id("user"), "new_phone").like_a_person()
    assert first.decision() == "CHALLENGE"
    second = proven(client, first.user, "new_phone")
    assert first.decision() == "ALLOW"  # nobody typed a code here
    assert second.id != first.id
    with psycopg.connect(database["owner"]) as conn:
        [[question], _] = conn.execute("SELECT event_id FROM engine.audit_logs WHERE payload->'actor'->>'user_id' = %s ORDER BY id", (first.user,)).fetchall()
    with psycopg.connect(database["auditor"]) as conn:
        assert conn.execute("SELECT auditor.new_device_proven(%s)", (question,)).fetchone() == (True,)


def test_an_owner_who_types_differently_on_a_new_device_gets_in(client):
    """Another keyboard, and three questions before the code is typed: no strike and no block."""
    session = App(client, trained(client), "new_laptop").send("mouse", moves())
    session.send("keyboard", robot(145))
    assert [session.decision() for _ in range(3)] == ["CHALLENGE"] * 3
    assert session.strikes() == 0
    assert prove(session).status_code == 204
    assert session.decision() == "ALLOW"
    assert App(client, session.user, "new_laptop").strikes() == 0


def test_a_session_without_a_device_can_be_proven_but_saves_none(client):
    user = new_id("user")
    session = proven(client, user, None).like_a_person()
    assert session.decision() == "ALLOW"
    assert not known_devices(user)
    assert App(client, user, None).like_a_person().decision() == "CHALLENGE"


def test_a_proof_answers_a_challenge_for_five_minutes(client, later):
    session = proven(client, trained(client)).send("mouse", moves()).send("keyboard", robot(145))
    assert session.decision() == "ALLOW"
    later(4 * MINUTE)
    assert session.decision() == "ALLOW"
    later(2 * MINUTE)
    assert session.decision() == "CHALLENGE"
    assert prove(session).status_code == 204
    assert session.decision() == "ALLOW"


def test_a_proof_does_not_answer_a_block(client):
    session = proven(client, new_id("user")).send("mouse", line())
    assert session.decision() == "BLOCK"


def test_on_a_strict_device_one_code_is_enough_for_a_login(client, later):
    """One code per login, not one every 5 minutes. The device itself stays strict: the next login there is asked again."""
    user = new_id("user")
    assert App(client, user).send("mouse", line()).decision() == "BLOCK"
    for _ in range(2):
        session = App(client, user).like_a_person()
        assert session.decision() == "CHALLENGE"
        assert prove(session).status_code == 204
        for _ in range(6):
            assert session.decision() == "ALLOW"
            later(10 * MINUTE)
            session.send("mouse", moves())
    assert App(client, user).like_a_person().decision() == "CHALLENGE"


def test_a_block_ends_the_proof_of_its_own_session(client, later, place):
    """An app that keeps the session after the block: the code from before it answers nothing any more."""
    user = new_id("user")
    session = proven(client, user).send("mouse", moves())
    before = {**session.question(), "eval_id": new_id("eval")}
    assert session.ask(before).json()["decision"] == "ALLOW"
    kept_place = state.orchestrator.context_processor.repo.get_last_place(user, "laptop")
    place[0] = MILTON
    session.send("mouse", line())
    assert session.decision() == "BLOCK"
    assert session.ask(before).json()["decision"] != "ALLOW"  # the answer from before the block is not given again
    assert state.orchestrator.context_processor.repo.get_last_place(user, "laptop") == kept_place
    place[0] = LONDON
    state.repo.client.delete(state.repo._mouse_key(session.id))  # what blocked is gone, only the block itself is left to judge
    later(61 * MINUTE)
    session.send("mouse", moves())
    assert [session.decision() for _ in range(3)] == ["CHALLENGE"] * 3
    assert prove(session).status_code == 204
    assert session.decision() == "ALLOW"


def test_a_session_with_a_proof_goes_on_when_someone_elses_is_blocked_under_the_same_device(client, later):
    user = new_id("user")
    home = proven(client, user).like_a_person()
    later(6 * MINUTE)
    assert App(client, user).send("mouse", line()).decision() == "BLOCK"
    assert home.decision() == "ALLOW"
    assert App(client, user).like_a_person().decision() == "CHALLENGE"  # the stranger's next login


def test_a_proof_makes_a_strict_device_known(client, later):
    """Else a new user whose first device is strict stays unknown there for 24 hours."""
    user = new_id("user")
    assert App(client, user).send("mouse", line()).decision() == "BLOCK"
    home = App(client, user).send("mouse", moves())
    assert home.decision() == "CHALLENGE"
    assert prove(home).status_code == 204
    assert known_devices(user) == ["laptop"]
    assert home.decision() == "ALLOW"
    later(25 * 60 * MINUTE)
    assert App(client, user).send("mouse", moves()).decision() == "ALLOW"


@pytest.mark.parametrize("events", [[], [("mouse", moves())], [("keyboard", typing(150))], [("keyboard", typing(150)), ("mouse", moves())]],
                         ids=["nothing", "mouse", "keyboard", "both"])
def test_a_strict_device_gets_no_allow_in_a_login_without_a_proof(client, later, events):
    """Whatever would have been an ALLOW: ordinary use, a password manager. A login that ran before the block is no exception."""
    user = new_id("user")
    proven(client, user)
    old = App(client, user).send("mouse", moves())
    assert old.decision() == "ALLOW"
    assert App(client, user).send("mouse", line()).decision() == "BLOCK"
    later(6 * MINUTE)
    for session in (old, App(client, user)):
        for kind, sent in events:
            session.send(kind, sent)
        for _ in range(3):
            answer = session.ask().json()
            assert (answer["decision"], answer["mode"]) == ("CHALLENGE", "CHALLENGE")
    assert state.repo.get_session(old.id).mode == "NORMAL"  # nothing changed in the session itself


# --- Missing or unusable information (FR-007, P-041) --------------------------------------------

def without_every_4th_key_up(events):
    downs = 0
    kept = []
    for event in events:
        downs += event["event_type"] == "DOWN"
        if event["event_type"] == "DOWN" or downs % 4:
            kept.append(event)
    return kept


def test_typing_that_gives_no_window_asks_for_proof(client):
    user = trained(client)
    session, got = App(client, user).send("mouse", moves()), []
    for step in range(6):
        session.send("keyboard", without_every_4th_key_up(robot(60, step)))
        got.append(session.decision())
    assert got == ["CHALLENGE"] * 6
    assert session.strikes() == 0
    assert prove(session).status_code == 204
    assert session.send("keyboard", without_every_4th_key_up(robot(60))).decision() == "ALLOW"  # an odd keyboard: one proof


def test_holding_a_key_is_no_unusable_typing(client):
    """Backspace held for 2 seconds repeats its key down about 60 times and goes up once."""
    user = trained(client)
    events = typing(80, seed=77)
    at = events[-1]["timestamp"] + 100
    held = [{"key": "Backspace", "event_type": "DOWN", "timestamp": at + i * 33} for i in range(60)]
    session = App(client, user).send("keyboard", [*events, *held, {**held[-1], "event_type": "UP"}])
    assert session.decision() == "ALLOW"


def test_a_password_manager_user_needs_no_proof_on_a_known_device(client):
    user = new_id("user")
    first = App(client, user).send("mouse", moves())
    assert first.decision() == "CHALLENGE"
    assert prove(first).status_code == 204
    for _ in range(3):
        session = App(client, user).send("mouse", moves())
        assert [session.decision() for _ in range(8)] == ["ALLOW"] * 8
        assert state.repo.get_session(session.id).trust_score == 0  # nothing was judged, so no trust is earned
    assert learned(user) == (0, 0)


def test_a_touch_user_needs_one_proof_per_session(client, later):
    """A tap is a click without movement, as is Enter on a button."""
    user = new_id("user")
    proven(client, user)
    session = App(client, user).send("mouse", enter_clicks())
    assert session.decision() == "CHALLENGE"
    assert prove(session).status_code == 204
    for _ in range(4):
        later(4 * MINUTE)
        assert session.send("mouse", enter_clicks()).decision() == "ALLOW"


def test_a_session_from_which_nothing_came_asks_for_proof(client):
    """The script in the page is blocked, or there is no page."""
    session = App(client, trained(client))
    assert [session.decision() for _ in range(3)] == ["CHALLENGE"] * 3
    assert session.send("mouse", moves()).decision() == "ALLOW"


# --- Strange typing: a long run, not one moment (P-039, PRIV-35) ------------------------------------

@pytest.mark.parametrize("size", [6, 100, 290])
def test_strange_typing_asks_for_proof_at_once_and_is_not_learned(client, later, size):
    user = trained(client)
    before, session, events = learned(user), App(client, user).send("mouse", moves()), robot(145)
    for at in range(0, len(events), size):
        session.send("keyboard", events[at:at + size])
    assert session.decision() == "CHALLENGE"
    later(20 * MINUTE)
    assert session.decision() == "CHALLENGE"  # waiting doesn't make it better
    assert session.strikes() == 0
    assert learned(user) == before


def test_a_bot_on_the_owners_device_is_not_learned_while_it_becomes_strange(client):
    user = trained(client)
    before, session, got = learned(user), App(client, user).send("mouse", moves()), []
    for step in range(9):
        session.send("keyboard", robot(60, step))
        got.append(session.decision())
    assert got[-6:] == ["CHALLENGE"] * 6
    assert learned(user) == before


def test_ordinary_typing_ends_a_strange_run(client):
    user = trained(client)
    session = App(client, user).send("keyboard", robot(145))
    assert session.decision() == "CHALLENGE"
    assert session.send("keyboard", typing(300, seed=88)).decision() == "ALLOW"


@pytest.mark.parametrize("size, every", [(6, 128), (64, 128), (512, 512)], ids=["small batches", "medium", "large"])
def test_the_recorded_person_is_allowed_over_the_whole_recording(client, size, every):
    """Three visits, always the same recorded text: an example, not a rate."""
    user, keys, got = new_id("person"), keyboard_recording(), []
    proven(client, user)
    for _ in range(3):
        session = App(client, user)
        for part in range(0, len(keys), every):
            for at in range(part, min(part + every, len(keys)), size):
                session.send("keyboard", keys[at:min(at + size, part + every)])
            got.append(session.decision())
    assert got == ["ALLOW"] * len(got)
    assert learned(user)[0] > 100 if size < 512 else learned(user)[0] > 50


@pytest.mark.parametrize("size", [2, 100, 400])
def test_a_score_fades_once_however_the_typing_was_cut_into_batches(client, monkeypatch, size):
    """37 seconds of typing. Each window of a batch used to fade the score again: 0.94, 0.03 and 0.00 (P-071)."""
    session, events, clock = App(client, new_id("user")), _typing(random.Random(1), 200, 95, 90, 20), [time.time()]
    monkeypatch.setattr(time, "time", lambda: clock[0])
    start = clock[0]
    state.repo._save_keyboard_state(session.id, KeyboardState(last_score=1.0, score_at=start * 1000))
    for at in range(0, len(events), size):
        part = events[at:at + size]
        clock[0] = start + part[-1]["timestamp"] / 1000
        session.send("keyboard", part)
    # What is left is the first windows' own score at most, or the old score faded once: e^(-37/45)
    kept = state.repo.get_keyboard_state(session.id)
    own = max(w["score"] for w in kept.completed_windows)
    assert kept.last_score == pytest.approx(max(own, 0.44), abs=0.05)


# --- Learning only in proven sessions, each window once (FR-009, FR-011, US4/4) ----------------------

def test_both_models_learn_the_same_windows_each_once(client):
    user = new_id("user")
    session = proven(client, user).send("keyboard", typing(145, seed=3))
    assert learned(user) == (0, 0)
    for _ in range(4):
        assert session.decision() == "ALLOW"
        assert learned(user) == (20, 20)
    session.send("keyboard", typing(50, seed=4))
    assert session.decision() == "ALLOW"
    assert learned(user) == (30, 30)


def test_typing_from_before_the_proof_is_not_learned(client):
    """Someone else may have typed it."""
    session = App(client, new_id("user")).send("keyboard", typing(145))
    assert session.decision() == "CHALLENGE"
    assert prove(session).status_code == 204
    assert session.decision() == "ALLOW"
    assert learned(session.user) == (0, 0)


def test_failed_challenges_do_not_teach(client):
    user = new_id("owner")
    assert proven(client, user).send("keyboard", typing(145)).decision() == "ALLOW"
    before, stranger = learned(user), App(client, user, "strangers_device").send("keyboard", typing(145, seed=9))
    assert [stranger.decision() for _ in range(3)] == ["CHALLENGE"] * 3
    assert learned(user) == before == (20, 20)


def test_nothing_is_learned_next_to_another_bad_sign(client):
    user = new_id("user")
    proven(client, user)
    session = App(client, user).send("keyboard", typing(145)).send("mouse", jump())
    assert session.decision() == "CHALLENGE"
    assert learned(user) == (0, 0)


# --- The last place (FR-022, PRIV-2) -------------------------------------------------------------

@pytest.fixture
def place(monkeypatch):
    """Where the location file says the next question comes from."""
    here = [LONDON]
    monkeypatch.setattr(state.orchestrator.context_processor, "_resolve_ip",
                        lambda ip: {"coords": here[0], "city": "Somewhere", "country": "XX"})
    return here


def test_impossible_travel_asks_for_proof_and_then_goes_on(client, later, place):
    user = new_id("user")
    session = proven(client, user).send("mouse", moves())
    assert session.decision() == "ALLOW"
    later(10 * MINUTE)
    assert session.decision() == "ALLOW"
    place[0] = MILTON
    later(10 * MINUTE)
    assert [session.decision() for _ in range(3)] == ["CHALLENGE"] * 3
    assert prove(session).status_code == 204
    assert session.decision() == "ALLOW"
    later(10 * MINUTE)
    assert App(client, user).send("mouse", moves()).decision() == "ALLOW"  # Milton is the last place now


def test_a_phone_and_a_laptop_may_be_in_two_places(client, later, place):
    user = new_id("user")
    assert proven(client, user).send("mouse", moves()).decision() == "ALLOW"
    place[0] = MILTON
    phone = proven(client, user, "phone").send("mouse", moves())
    assert phone.decision() == "ALLOW"
    later(6 * MINUTE)
    assert phone.decision() == "ALLOW"
    place[0] = LONDON
    assert App(client, user).send("mouse", moves()).decision() == "ALLOW"


def test_a_short_way_is_no_travel(client, later, place):
    """The places of addresses are wrong by tens of miles, and two questions can be a second apart."""
    user = new_id("user")
    proven(client, user)
    session = App(client, user).send("mouse", moves())
    assert session.decision() == "ALLOW"
    place[0] = (51.9, -0.4)
    later(2)
    assert session.decision() == "ALLOW"


def test_a_stranger_does_not_move_the_owner(client, later, place):
    user = new_id("user")
    proven(client, user).send("mouse", moves()).decision()
    place[0] = MILTON
    App(client, user, "strangers_device").send("mouse", moves()).decision()
    place[0] = LONDON
    later(MINUTE)
    assert App(client, user).send("mouse", moves()).decision() == "ALLOW"


def test_no_place_is_kept_without_the_location_file(client):
    session = proven(client, new_id("user")).send("mouse", moves())
    assert session.decision() == "ALLOW"
    assert not state.repo.client.keys("*LAST_PLACE:*")


# --- Nothing that can never appear is left ------------------------------------------------------------

def test_the_network_type_sign_is_gone():
    from conftest import REPO
    code = "".join(f.read_text() for part in ("core", "persistence") for f in (REPO / "engine" / part).rglob("*.py"))
    assert not [word for word in ("infra_mismatch", "device_ip_mismatch", "asn_type", "ip_reputation") if word in code.replace("ip_reputation: str", "")]


def test_a_session_saved_by_the_version_before_goes_on(client):
    session = App(client, new_id("user"))
    kept = json.loads(state.repo.client.get(f"first:SESSION:{session.id}"))
    kept.pop("proven_at", None)
    state.repo.client.set(f"first:SESSION:{session.id}", json.dumps({**kept, "identity_ready": True, "keyboard_first_window_ts": now_ms()}))
    state.repo.client.set(f"first:KEYBOARD_STATE:{session.id}", json.dumps({"last_score": 0.4, "last_batch_at": now_ms(), "completed_windows": [
        {"features": {}, "score": 0.4, "event_ts": 1.0, "vectors": []}]}))
    reply = client.post("/stream/keyboard", json=batch(session.id, session.user, typing(60)))
    assert reply.status_code == 204
    assert session.decision() == "CHALLENGE"


# --- After the review of PR 40 ------------------------------------------------------------------------

def test_a_copied_device_name_does_not_move_the_owner(client, later, place):
    """They may cost the owner a code, never a BLOCK."""
    user = new_id("user")
    assert proven(client, user).send("mouse", moves()).decision() == "ALLOW"
    place[0] = MILTON
    later(26 * 60 * MINUTE)  # the owner's own place is forgotten
    assert App(client, user).send("mouse", moves()).decision() == "ALLOW"  # someone with a copied number, or the owner
    place[0] = LONDON
    later(MINUTE)
    home = App(client, user).send("mouse", enter_clicks())
    assert home.decision() == "CHALLENGE"
    assert prove(home).status_code == 204
    assert home.decision() == "ALLOW"


@pytest.mark.parametrize("miles", [300, 3000])
@pytest.mark.parametrize("sign", ["taps", "a jump"])
def test_an_owner_who_moved_is_never_blocked(client, later, place, miles, sign):
    """A touch screen: every tap comes without movement. Mobile data or a VPN: the address is somewhere else. Both are the owner."""
    user = new_id("user")
    assert proven(client, user, "phone").send("mouse", moves()).decision() == "ALLOW"
    place[0] = (LONDON[0], LONDON[1] + miles / 43.0)  # a degree of longitude at London is about 43 miles
    for login in range(3):
        later(20 * MINUTE)
        phone = App(client, user, "phone").send("mouse", enter_clicks() if sign == "taps" else jump())
        assert phone.decision() == "CHALLENGE"
        assert phone.strikes() == 0
        if login:  # the first time the owner gives up
            assert prove(phone).status_code == 204
            assert phone.decision() == "ALLOW"


def test_after_one_code_an_owner_with_a_jump_and_clicks_without_movement_goes_on(client, later):
    """Enter or taps, and one jump of the cursor, in one login: one code is enough for all of it (P-078)."""
    user = new_id("user")
    proven(client, user)
    session = App(client, user).send("mouse", jump()).send("mouse", enter_clicks(4))
    assert session.decision() == "CHALLENGE"
    assert prove(session).status_code == 204
    for _ in range(3):
        assert session.decision() == "ALLOW"
        later(6 * MINUTE)  # longer than a proof answers new signs
        session.send("mouse", enter_clicks())
    assert App(client, user).send("mouse", moves()).decision() == "ALLOW"  # the device isn't strict


@pytest.mark.parametrize("device", ["new_phone", None, ""], ids=["new device", "no device", "empty device"])
@pytest.mark.parametrize("more", ["mouse", "clicks", "jump"])
def test_an_owner_who_types_strangely_on_a_new_device_is_never_blocked(client, database, device, more):
    """Another keyboard, a phone, an injured hand. Typing asks for proof, however often and whatever comes with it."""
    user = trained(client)
    session, events = App(client, user, device), {"mouse": moves(), "clicks": enter_clicks(), "jump": jump()}[more]
    for step in range(6):
        session.send("mouse", events).send("keyboard", robot(150, step))
        assert session.decision() == "CHALLENGE"
    assert session.strikes() == 0
    assert prove(session).status_code == 204
    assert session.decision() == "ALLOW"
    with psycopg.connect(database["owner"]) as conn:
        assert conn.execute("SELECT count(*) FROM engine.blocks WHERE user_id = %s", (user,)).fetchone()[0] == 0


@pytest.mark.parametrize("new_user", [True, False])
def test_after_a_block_another_device_name_or_none_never_gets_an_allow(client, new_user):
    user = new_id("user") if new_user else trained(client)
    blocked = App(client, user, "strangers_device").send("mouse", line())
    assert blocked.decision() == "BLOCK"
    for device in ("strangers_device", "another_name", None, ""):
        session = App(client, user, device)
        for step in range(3):
            assert session.send("mouse", moves()).send("keyboard", typing(60, seed=step)).decision() == "CHALLENGE"


def codes_in_an_hour(session, later, jumps_at):
    """A question every 2 minutes. The user types a code whenever they are asked."""
    codes = 0
    for minute in range(0, 60, 2):
        session.send("mouse", jump() if minute in jumps_at else moves())
        if session.decision() == "CHALLENGE":
            codes += 1
            assert prove(session).status_code == 204
            assert session.decision() == "ALLOW"
        later(2 * MINUTE)
    return codes


def test_one_jump_of_the_cursor_costs_the_owner_one_code(client, later):
    user = new_id("user")
    proven(client, user)
    assert codes_in_an_hour(App(client, user), later, jumps_at=[0]) == 1


def test_a_jump_right_after_a_proof_is_answered_by_it(client, later):
    session = proven(client, new_id("user"))
    assert session.send("mouse", jump()).decision() == "ALLOW"
    later(6 * MINUTE)
    assert session.send("mouse", moves()).decision() == "ALLOW"
    assert session.send("mouse", jump()).decision() == "CHALLENGE"  # a new one, after the proof's 5 minutes


@pytest.mark.parametrize("jumps", ["before the line", "after the line"])
def test_a_proof_does_not_forget_a_robots_line(client, jumps):
    session = App(client, new_id("user"))
    for events in ([jump(), line()] if jumps == "before the line" else [line(), jump()]):
        session.send("mouse", events)
    assert prove(session).status_code == 204
    assert session.decision() == "BLOCK"
