"""
A block stops the attacker, not the owner (FR-003, FR-005, FR-006, FR-013, FR-014, US1, US3/3).

Everything goes through the real API, Redis and Postgres. The typing and the mouse events are made up.
"""

import random
import re
import time

import psycopg
import pytest
from fastapi.testclient import TestClient
from redis.exceptions import ConnectionError as RedisIsAway

from conftest import REPO
from main import app, state
from persistence.session_repository import KeyboardState
from tests.replay.sessions import _corner
from tests.test_app_keys import KEY, ask, batch, start
from tests.test_bad_input import changed, empty_redis, moves, new_id, typing  # noqa: F401 (empty_redis runs by itself)

pytestmark = [pytest.mark.usefixtures("local_stack"), pytest.mark.integration]

HOUR = 3600


@pytest.fixture(scope="module")
def client():
    with TestClient(app, raise_server_exceptions=False, headers=KEY) as client:
        yield client


@pytest.fixture
def owner(database):
    """The database owner's login: the engine's own can't read the records."""
    with psycopg.connect(database["owner"], autocommit=True) as conn:
        yield conn


def now_ms():
    return time.time() * 1000


def line(points=60):
    """A perfectly straight line of 850 pixels, then a click: no hand can do that. Twice, as the first may join earlier movement."""
    events, at = [], now_ms() - 10_000
    for start_at in (at, at + 5000):
        events += [{"x": 100 + i * 10, "y": 100 + i * 10, "event_type": "MOVE", "timestamp": start_at + i * 10} for i in range(points)]
        events.append({**events[-1], "event_type": "CLICK", "timestamp": start_at + 1000})
    return events


def edge(side="left", length=600, off=0):
    """The cursor pushed along an edge of the screen by a hand: uneven steps. Every tenth point is `off` pixels away from the edge."""
    events, done, at = [], 0, now_ms() - 5000
    for step in range(200):
        done, at = done + 5 + step * 7 % 19, at + 15 + step * 5 % 9
        if done > length:
            break
        away = off if step % 10 == 5 else 0
        x, y = {"left": (away, done), "right": (1919 - away, done), "top": (done, away), "bottom": (done, 1079 - away)}[side]
        events.append({"x": x, "y": y, "event_type": "MOVE", "timestamp": at})
    return [*events, {**events[-1], "event_type": "CLICK", "timestamp": at + 120}]


def enter_clicks(count=2):
    """Enter on a button makes the browser report a click, without any movement."""
    return [{"x": 200, "y": 200, "event_type": "CLICK", "timestamp": now_ms() - 3000 + i * 400} for i in range(count)]


def jump():
    """Normal movement, then 1,900 pixels in 5 ms, a bit more movement, and a click."""
    events = moves(12)
    events.append({"x": 1920, "y": 900, "event_type": "MOVE", "timestamp": events[-1]["timestamp"] + 5})
    for i in range(1, 5):
        events.append({"x": 1920 - i * 3, "y": 900 + i % 2, "event_type": "MOVE", "timestamp": events[-1]["timestamp"] + 17 + i})
    return [*events, {**events[-1], "event_type": "CLICK", "timestamp": events[-1]["timestamp"] + 90}]


class App:
    """What an app does for one session: start it, pass events on, ask."""

    def __init__(self, client, user, device="laptop"):
        self.client, self.user, self.device = client, user, device
        self.id, self.batches = start(client, user, device), {"keyboard": 0, "mouse": 0}

    def send(self, kind, events, skip=0):
        self.batches[kind] += 1 + skip
        reply = self.client.post(f"/stream/{kind}", json=batch(self.id, self.user, events, self.batches[kind]))
        assert reply.status_code == 204, reply.text
        return self

    def question(self, **more):
        return ask(self.id, self.user, self.device, **more)

    def ask(self, body=None):
        return self.client.post("/evaluate", json=body or self.question())

    def decision(self, body=None):
        reply = self.ask(body)
        assert reply.status_code == 200, reply.text
        return reply.json()["decision"]

    def like_a_person(self, seed=1):
        return self.send("keyboard", typing(145, seed=seed)).send("mouse", moves())

    def strikes(self):
        return state.repo.get_session(self.id).strikes


def records(owner, user):
    """Every record of this user, first one first: (session, decision, waits for a review)."""
    return owner.execute(
        "SELECT payload #>> '{actor,session_id}', payload #>> '{sentinel_analysis,decision}', needs_review FROM engine.audit_logs "
        "WHERE payload #>> '{actor,user_id}' = %s ORDER BY id", (user,)).fetchall()


def blocks(owner, user):
    return owner.execute("SELECT session_id, device_id, reason, extract(epoch FROM ends_at - created_at)::int, event_id FROM engine.blocks "
                         "WHERE user_id = %s ORDER BY id", (user,)).fetchall()


def known(user, device="laptop"):
    state.orchestrator.context_processor.repo.save_known_device(user, device)


def bad_typing(session):
    """As if the session's typing had looked strange for long enough to count."""
    state.repo._save_keyboard_state(session.id, KeyboardState(
        last_score=1.0, strange_run=20, score_at=now_ms(), processor={"keystroke_count": 145}))


# --- A block stops one session (FR-005, US1/1, US1/4) ---------------------------------

def test_the_owner_goes_on_while_another_session_is_blocked(client, owner):
    user = new_id("owner")
    known(user)
    home = App(client, user).like_a_person()
    assert home.decision() == "ALLOW"

    stranger = App(client, user, "strangers_device").send("mouse", line())
    assert stranger.decision() == "BLOCK"
    assert stranger.ask().json()["mode"] == "BANNED"

    assert home.like_a_person(seed=2).ask().json()["decision"] == "ALLOW"
    again = App(client, user).like_a_person(seed=3).ask().json()  # a new login on the owner's own device
    assert (again["decision"], again["ban_expires_in_seconds"]) == ("ALLOW", None)
    assert [b[:2] for b in blocks(owner, user)] == [(stranger.id, "strangers_device")]


def test_the_auditor_can_ask_why_this_record_blocked(client, owner, database):
    """The reason is not in the record. The auditor's login gets it for one record, also when the block is over, and nothing else (P-098)."""
    user = new_id("user")
    session = App(client, user).send("mouse", line())
    assert session.decision() == "BLOCK"
    [(*_, event)] = blocks(owner, user)
    with psycopg.connect(database["auditor"], autocommit=True) as auditor:
        def why(record):
            return auditor.execute("SELECT auditor.block_reason(%s)", (record,)).fetchone()[0]
        assert why(event) == "robot_mouse"
        assert session.ask().json()["mode"] == "BANNED"
        [[tried]] = owner.execute("SELECT event_id FROM engine.audit_logs WHERE payload->'actor'->>'user_id' = %s AND event_id <> %s", (user, event)).fetchall()
        assert why(tried) is None  # a try during the block, which has no block of its own
        owner.execute("UPDATE engine.blocks SET ends_at = now() - interval '1 second', created_at = now() - interval '1 hour' WHERE user_id = %s", (user,))
        assert why(event) == "robot_mouse"
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            auditor.execute("SELECT reason FROM engine.blocks")


def test_a_block_has_a_reason_an_end_and_its_record(client, owner):
    user = new_id("user")
    session = App(client, user).send("mouse", line())
    assert session.decision() == "BLOCK"
    [(blocked, device, reason, seconds, event)] = blocks(owner, user)
    assert (blocked, device, reason, seconds) == (session.id, "laptop", "robot_mouse", HOUR)
    assert owner.execute("SELECT payload #>> '{sentinel_analysis,decision}' FROM engine.audit_logs WHERE event_id = %s", (event,)).fetchone() == ("BLOCK",)
    left = session.ask().json()
    assert (left["decision"], left["risk"], left["mode"]) == ("BLOCK", 1.0, "BANNED")
    assert HOUR - 60 < left["ban_expires_in_seconds"] <= HOUR


def test_a_block_ends_by_itself(client, owner):
    user = new_id("user")
    session = App(client, user).send("mouse", moves())
    assert session.decision() == "CHALLENGE"
    assert App(client, user, "other").send("mouse", line()).decision() == "BLOCK"
    owner.execute("UPDATE engine.blocks SET session_id = %s WHERE user_id = %s", (session.id, user))
    assert session.ask().json()["mode"] == "BANNED"
    owner.execute("UPDATE engine.blocks SET ends_at = now() - interval '1 second', created_at = now() - interval '1 hour' WHERE user_id = %s", (user,))
    after = session.ask().json()
    assert (after["decision"], after["ban_expires_in_seconds"]) == ("CHALLENGE", None)


def test_an_old_account_ban_has_no_effect(client):
    user = new_id("user")
    known(user)
    state.repo.client.set(f"blacklist:{user}", "provisional_sentinel_block", ex=300)
    assert App(client, user).like_a_person().decision() == "ALLOW"


def test_no_ban_on_a_user_is_left_in_the_code():
    for file in (REPO / "engine").rglob("*.py"):
        if not {".venv", "tests"} & set(file.relative_to(REPO / "engine").parts):
            assert "blacklist" not in file.read_text(), file


# --- One sign asks for more proof, it never blocks (FR-006, US1/2) ---------------------

@pytest.mark.parametrize("device_is_known", [True, False])
def test_a_keyboard_user_is_never_blocked_for_clicks(client, owner, device_is_known):
    user = new_id("user")
    if device_is_known:
        known(user)
    session, got = App(client, user), []
    for step in range(8):
        session.send("mouse", enter_clicks())
        if step % 2:
            session.send("keyboard", typing(60, seed=step))
        got.append(session.decision())
    assert "BLOCK" not in got
    assert "CHALLENGE" in got  # the sign still counts
    assert session.strikes() == 0
    assert not blocks(owner, user)


def test_a_mouse_jump_alone_asks_for_more_proof(client):
    session = App(client, new_id("user")).send("keyboard", typing(145)).send("mouse", jump())
    assert [session.decision() for _ in range(6)] == ["CHALLENGE"] * 6
    assert session.strikes() == 0


@pytest.mark.parametrize("step", [(500, 1), (1000, 5), (1900, 15)], ids=["500px-1ms", "1000px-5ms", "1900px-15ms"])
def test_a_jump_is_seen_however_short_the_stroke(client, step):
    """A bot that moves little: two events are enough."""
    far, wait = step
    events = [{"x": 0, "y": 0, "event_type": "MOVE", "timestamp": now_ms()}, {"x": far, "y": 0, "event_type": "MOVE", "timestamp": now_ms() + wait}]
    session = App(client, new_id("user")).send("mouse", events)
    assert state.repo.get_mouse_state(session.id).last_score == 1.0


def test_a_jump_between_two_batches_is_seen_once(client):
    session = App(client, new_id("user")).send("mouse", moves(12))
    last = state.repo.get_mouse_state(session.id).last_event_ts
    session.send("mouse", [{"x": 1900, "y": 900, "event_type": "MOVE", "timestamp": last + 5}])
    assert state.repo.get_mouse_state(session.id).last_score == 1.0


def test_the_recorded_person_never_jumps(client, human_mouse_events):
    """16,241 real events. Their fastest step is 111 px/ms, on a touchpad where the finger was lifted."""
    session = App(client, new_id("user"))
    for at in range(0, len(human_mouse_events), 4000):
        session.send("mouse", [e.model_dump(mode="json") for e in human_mouse_events[at:at + 4000]])
    assert state.repo.get_mouse_state(session.id).last_score == 0.0


def test_impossible_travel_alone_asks_for_more_proof(client, monkeypatch):
    """A VPN moves a person across the world in a second."""
    processor = state.orchestrator.context_processor
    real = processor.process
    monkeypatch.setattr(processor, "process", lambda request: {**real(request), "geo_velocity_mph": 9000.0})
    user = new_id("user")
    known(user)
    session = App(client, user).like_a_person()
    assert [session.decision() for _ in range(6)] == ["CHALLENGE"] * 6
    assert session.strikes() == 0


def test_missing_proof_adds_no_strike(client, owner):
    user = new_id("user")
    known(user, "another_device")
    session = App(client, user).send("mouse", moves())  # an unknown device, and no typing
    assert [session.decision() for _ in range(8)] == ["CHALLENGE"] * 8
    assert session.strikes() == 0
    assert not blocks(owner, user)


def test_strange_typing_on_a_known_device_never_blocks(client, owner):
    """The typing model is too strict with its own user (P-039)."""
    user = new_id("user")
    known(user)
    session, got = App(client, user).send("mouse", moves()), []
    for _ in range(8):
        bad_typing(session)
        got.append(session.decision())
    assert got == ["CHALLENGE"] * 8
    assert session.strikes() == 0
    session.send("mouse", enter_clicks(20))  # and clicks made with Enter
    bad_typing(session)
    assert session.decision() == "CHALLENGE"
    assert not blocks(owner, user)


def test_strange_typing_on_an_unknown_device_asks_for_proof_and_never_blocks(client, owner):
    """The owner on a new device, with another keyboard (D-066). Whoever can't prove it never gets an ALLOW either."""
    user = new_id("user")
    known(user, "another_device")
    session, got = App(client, user), []
    for _ in range(5):
        bad_typing(session)
        got.append(session.decision())
    assert got == ["CHALLENGE"] * 5
    assert session.strikes() == 0 and not blocks(owner, user)


def test_an_unknown_device_and_ordinary_typing_are_no_block(client):
    """The owner on a new laptop: more proof, not a block (edge case of the spec)."""
    user = new_id("user")
    known(user, "another_device")
    session = App(client, user)
    state.repo._save_keyboard_state(session.id, KeyboardState(last_score=0.6, score_at=now_ms(), processor={"keystroke_count": 145}))
    assert [session.decision() for _ in range(6)] == ["CHALLENGE"] * 6


@pytest.mark.parametrize("order", ["jump first", "clicks first"])
def test_a_jump_and_clicks_without_movement_ask_and_never_block(client, owner, order):
    """A stranger's device: asked for proof each time, never allowed. A person can cause both signs (P-078)."""
    user = new_id("user")
    session = App(client, user)
    for events in (jump(), enter_clicks(12)) if order == "jump first" else (enter_clicks(12), jump()):
        session.send("mouse", events)
    assert [session.decision() for _ in range(6)] == ["CHALLENGE"] * 6
    assert session.strikes() == 0 and not blocks(owner, user)


@pytest.mark.parametrize("off", [0, 1, 3])
@pytest.mark.parametrize("side", ["left", "right", "top", "bottom"])
def test_the_cursor_along_the_edge_of_the_screen_is_no_robot(client, owner, side, off):
    user = new_id("user")
    known(user, "laptop")
    assert App(client, user).send("mouse", edge(side, off=off)).decision() == "ALLOW"
    stranger = App(client, user, "strangers_device").send("mouse", edge(side, off=off))
    assert [stranger.decision() for _ in range(6)] == ["CHALLENGE"] * 6
    assert not blocks(owner, user)


def test_out_of_a_corner_and_back_into_it_is_no_robot(client, owner):
    """The corner holds the cursor, so the loop ends on the pixel it began on (P-091)."""
    user = new_id("user")
    known(user, "laptop")
    loop = [{**e, "timestamp": e["timestamp"] + now_ms() - 5000} for e in _corner(random.Random(1))]
    assert App(client, user).send("mouse", loop).decision() == "ALLOW"
    stranger = App(client, user, "strangers_device").send("mouse", loop)
    assert [stranger.decision() for _ in range(6)] == ["CHALLENGE"] * 6
    assert not blocks(owner, user)


@pytest.mark.parametrize("edge_first", [True, False])
def test_the_edge_does_not_hide_a_robots_line(client, edge_first):
    user = new_id("user")
    known(user, "laptop")
    session = App(client, user)
    for events in (edge(), line()) if edge_first else (line(), edge()):
        session.send("mouse", events)
    assert session.decision() == "BLOCK"


def test_what_no_person_does_still_blocks_at_once(client, owner):
    user = new_id("user")
    intern = App(client, user).like_a_person()
    body = changed(changed(intern.question(), "role", "intern"), "business_context.resource_target", "prod-db")
    assert intern.decision(body) == "BLOCK"
    assert blocks(owner, user)[0][2] == "forbidden_action"


# --- A bad record follows the device (FR-003, US3/3) ------------------------------------

def test_a_new_session_on_the_same_device_keeps_the_record(client, owner):
    clean = new_id("user")
    known(clean)
    assert App(client, clean).like_a_person().decision() == "ALLOW"  # the same steps without a record

    user = new_id("user")
    known(user)
    assert App(client, user).send("mouse", line()).decision() == "BLOCK"
    again = App(client, user)
    for seed in range(4):
        answer = again.like_a_person(seed).ask().json()
        assert (answer["decision"], answer["mode"]) == ("CHALLENGE", "CHALLENGE")
    assert again.strikes() < 3

    owner.execute("UPDATE engine.blocks SET created_at = created_at - interval '23 hours', ends_at = ends_at - interval '23 hours' WHERE user_id = %s", (user,))
    assert App(client, user).like_a_person().decision() == "CHALLENGE"
    owner.execute("UPDATE engine.blocks SET created_at = created_at - interval '2 hours', ends_at = ends_at - interval '2 hours' WHERE user_id = %s", (user,))
    state.repo.client.flushdb()  # the strikes, which have faded long before
    assert App(client, user).like_a_person().decision() == "ALLOW"


def test_a_session_that_ran_already_is_strict_too(client):
    """Else a stranger opens ten sessions first, and has nine left after the first block."""
    user = new_id("user")
    first, second = App(client, user), App(client, user).like_a_person()
    assert first.send("mouse", line()).decision() == "BLOCK"
    assert second.decision() == "CHALLENGE"


def test_the_record_follows_neither_the_user_nor_the_name_of_a_device(client):
    user, other = new_id("user"), new_id("other")
    known(user, "phone")
    known(other)
    assert App(client, user).send("mouse", line()).decision() == "BLOCK"
    assert App(client, user, "phone").like_a_person().decision() == "ALLOW"
    assert App(client, other).like_a_person().decision() == "ALLOW"


@pytest.mark.parametrize("device", [None, ""])
def test_sessions_without_a_device_have_no_record_in_common(client, device):
    """Their owner may be anyone, so a stranger's block must not count for the owner (US1/4)."""
    user = new_id("user")
    assert App(client, user, device).send("mouse", line()).decision() == "BLOCK"
    session = App(client, user, device).like_a_person()
    assert state.audit_logger.find_block(session.id, user, device) is None
    assert session.decision() == "CHALLENGE"  # as in every session without a proof
    assert session.strikes() == 0


def get_blocked(client, user):
    assert App(client, user).send("mouse", line()).decision() == "BLOCK"


def skip_batches(client, user, times=20):
    session = App(client, user).send("mouse", moves())
    for _ in range(times):
        session.send("mouse", moves(), skip=14)
    assert session.strikes() == times / 2


def later(monkeypatch, hours):
    real = time.time
    monkeypatch.setattr(time, "time", lambda: real() + hours * HOUR)


def test_strikes_follow_the_device_into_a_new_session(client, monkeypatch):
    """They ask for proof there, and never block: a session that names the device may be someone else's (US1/4)."""
    user = new_id("user")
    known(user)
    known(user, "phone")
    assert App(client, user).like_a_person().decision() == "ALLOW"
    skip_batches(client, user, times=6)
    assert App(client, user, "phone").like_a_person().decision() == "ALLOW"
    again = App(client, user).like_a_person()
    assert (again.strikes(), again.decision()) == (0, "CHALLENGE")
    later(monkeypatch, 0.1)
    assert App(client, user).like_a_person().decision() == "ALLOW"


@pytest.mark.parametrize("others", [[get_blocked], [get_blocked, get_blocked], [skip_batches], [get_blocked, skip_batches, get_blocked]])
@pytest.mark.parametrize("hours", [0, 23])
def test_sessions_that_name_the_owners_device_never_get_the_owner_blocked(client, owner, monkeypatch, others, hours):
    monkeypatch.setattr(state.repo, "STREAM_RATE_LIMIT", 1000)  # the test sends faster than an app
    monkeypatch.setattr(state.repo, "USER_STREAM_RATE_LIMIT", 1000)
    user = new_id("owner")
    known(user)
    assert App(client, user).like_a_person().decision() == "ALLOW"
    for other in others:
        other(client, user)
    before = len(blocks(owner, user))
    if hours:
        later(monkeypatch, hours)
    expected = "ALLOW" if hours and get_blocked not in others else "CHALLENGE"
    for login in range(3):
        home = App(client, user)
        assert [home.like_a_person(10 * login + n).decision() for n in range(3)] == [expected] * 3
    assert len(blocks(owner, user)) == before


@pytest.mark.parametrize("others", [[], [get_blocked, get_blocked]], ids=["control", "others were blocked"])
def test_strict_does_not_lower_the_limit_for_a_block(client, owner, others):
    """The owner's typing looks strange on a new laptop. That is a CHALLENGE, also when others were blocked under its name."""
    user = new_id("owner")
    known(user, "phone")
    for other in others:
        other(client, user)
    home = App(client, user)
    bad_typing(home)
    assert home.decision() == "CHALLENGE"
    assert not [b for b in blocks(owner, user) if b[0] == home.id]


def test_strict_changes_nothing_in_the_session_itself(client):
    """Else it would still count for the questions after it."""
    user = new_id("owner")
    known(user)
    get_blocked(client, user)
    home = App(client, user).like_a_person()
    answer = home.ask().json()
    assert (answer["decision"], answer["mode"]) == ("CHALLENGE", "CHALLENGE")
    assert state.repo.get_session(home.id).mode == "NORMAL"
    bad_typing(home)
    assert home.decision() == "CHALLENGE"


def test_batches_the_engine_refused_are_no_skipped_batches(client, monkeypatch):
    """A stranger's sessions can use up the owner's limit. The owner's app counts on, and must get no strikes for the hole."""
    user = new_id("owner")
    known(user)
    home = App(client, user).like_a_person()
    assert home.decision() == "ALLOW"
    for _ in range(4):
        with monkeypatch.context() as flood:
            flood.setattr(state.repo, "check_stream_rate_limit", lambda *_: False)
            for kind, events in (("keyboard", typing(3)), ("mouse", moves(3))):
                for _ in range(14):
                    home.batches[kind] += 1
                    reply = client.post(f"/stream/{kind}", json=batch(home.id, user, events, home.batches[kind]))
                    assert reply.status_code == 429
        home.like_a_person()
    assert home.strikes() == 0
    assert home.decision() == "ALLOW"
    assert home.send("mouse", moves(), skip=14).strikes() == 0.5  # numbers that never came still count


def test_a_long_list_of_devices_does_not_make_the_owners_device_unknown(client, owner, monkeypatch):
    """The newest 20 are kept. Only a proof adds one, so sessions on other devices can't push out the owner's own."""
    monkeypatch.setattr(state.repo, "USER_EVAL_RATE_LIMIT", 1000)  # a fast computer asks all 31 questions in one second
    user = new_id("owner")
    known(user)
    for n in range(25):
        assert App(client, user, f"device_{n}").send("mouse", moves()).decision() == "CHALLENGE"
    home = App(client, user).send("mouse", moves())
    assert home.decision() == "ALLOW"
    for _ in range(5):
        bad_typing(home)
        assert home.decision() == "CHALLENGE"
    assert home.strikes() == 0 and not blocks(owner, user)


def test_an_honest_client_whose_session_ends_collects_no_strikes(client, owner, monkeypatch):
    """Its new session starts with batch 1 again. That is no skipped batch, however far the old session had counted."""
    monkeypatch.setattr(state.repo, "STREAM_RATE_LIMIT", 1000)  # the test types faster than a person
    monkeypatch.setattr(state.repo, "USER_STREAM_RATE_LIMIT", 1000)
    user = new_id("user")
    known(user)
    for visit in range(5):
        session = App(client, user)
        for number in range(12):
            for kind, events in (("keyboard", typing(12, seed=100 * visit + number)), ("mouse", moves(5))):
                session.send(kind, events)
        assert session.strikes() == 0
        assert session.decision() != "BLOCK"
        state.repo.client.delete(f"first:SESSION:{session.id}")  # it ended while they work
        assert client.post("/evaluate", json=session.question(), headers=KEY).status_code == 404
    assert App(client, user).strikes() == 0
    assert not blocks(owner, user)



@pytest.mark.parametrize("kind, events", [("keyboard", lambda: typing(20)), ("mouse", moves)])
def test_skipped_batches_cost_half_a_strike(client, kind, events):
    session = App(client, new_id("user")).send(kind, events())
    assert session.strikes() == 0
    session.send(kind, events(), skip=13)
    assert session.strikes() == 0.5
    session.send(kind, events(), skip=1)  # one lost batch is normal
    assert session.strikes() == 0.5


# --- Every answer has exactly one record (FR-013, D-057) ---------------------------------

def test_every_answer_has_one_record_when_it_arrives(client, owner):
    user = new_id("user")
    session = App(client, user).like_a_person()
    got, first = [], session.question()
    for body in (first, session.question(), session.question()):
        got.append(session.decision(body))
        assert [r[1] for r in records(owner, user)] == got
        known(user)
    session.ask(first)  # the same question again: the same answer, and no second record
    assert [r[1] for r in records(owner, user)] == got
    got.append(session.send("mouse", line()).decision())
    assert got == ["CHALLENGE", "ALLOW", "ALLOW", "BLOCK"]
    assert [r[1] for r in records(owner, user)] == got
    assert all(r[2] for r in records(owner, user))


def test_a_session_that_ended_in_between_gets_a_record_too(client, owner, monkeypatch):
    user = new_id("user")
    session = App(client, user)
    monkeypatch.setattr(state.repo, "get_session", lambda _: None)
    assert session.decision() == "CHALLENGE"
    assert [r[1] for r in records(owner, user)] == ["CHALLENGE"]


REFUSE = "CREATE FUNCTION engine.refuse() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'disk full'; END $$"


@pytest.mark.parametrize("table", ["blocks", "audit_logs"])
def test_a_block_and_its_record_are_saved_together_or_not_at_all(client, owner, table):
    user = new_id("user")
    session = App(client, user).send("mouse", line())
    body = session.question()
    owner.execute(REFUSE)
    try:
        owner.execute(f"CREATE TRIGGER refuse BEFORE INSERT ON engine.{table} FOR EACH ROW EXECUTE FUNCTION engine.refuse()")
        reply = session.ask(body)
        assert reply.status_code == 503 and "decision" not in reply.json()
        assert not records(owner, user) and not blocks(owner, user)
    finally:
        owner.execute("DROP FUNCTION engine.refuse() CASCADE")
    assert session.decision(body) == "BLOCK"  # no answer was kept without a record
    assert len(records(owner, user)) == len(blocks(owner, user)) == 1


def test_with_postgres_away_there_is_no_answer(client, monkeypatch):
    session = App(client, new_id("user")).like_a_person()

    def away(*args, **kwargs):
        raise psycopg.OperationalError("away")

    monkeypatch.setattr("persistence.database.Database.execute", away)
    reply = session.ask()
    assert reply.status_code == 503 and "decision" not in reply.json()


def test_with_redis_away_the_answer_has_a_record(client, owner, monkeypatch):
    user = new_id("user")
    session = App(client, user)
    body = session.question()

    def away(*args, **kwargs):
        raise RedisIsAway("away")

    monkeypatch.setattr(state.repo.client, "execute_command", away)
    assert session.decision(body) == "CHALLENGE"
    assert [r[1] for r in records(owner, user)] == ["CHALLENGE"]


def test_the_database_refuses_a_block_without_a_record_and_a_change_of_its_end(client, database, owner):
    user = new_id("user")
    assert App(client, user).send("mouse", line()).decision() == "BLOCK"
    with psycopg.connect(database["engine"], autocommit=True) as conn:
        with pytest.raises(psycopg.errors.ForeignKeyViolation):
            conn.execute("SET sentinel.app = 'first'")
            conn.execute("INSERT INTO engine.blocks (app, event_id, session_id, user_id, reason, created_at, ends_at) "
                         "VALUES ('first', 'evt_none', 's', 'u', 'r', now(), now() + interval '1 hour')")
        for change in ("UPDATE engine.blocks SET ends_at = now()", "DELETE FROM engine.blocks"):
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                conn.execute(change)
    with pytest.raises(psycopg.errors.ForeignKeyViolation):  # nor can its record be removed from under it
        owner.execute("DELETE FROM engine.audit_logs WHERE event_id = %s", (blocks(owner, user)[0][4],))


# --- Limits count for everyone (FR-014, US1/3) ---------------------------------------------

def test_a_blocked_session_stays_blocked_and_cannot_fill_the_records(client, owner):
    user = new_id("user")
    session = App(client, user).send("mouse", line())
    assert session.decision() == "BLOCK"
    session.like_a_person()
    replies = [session.ask() for _ in range(8)]
    assert [r.status_code for r in replies] == [200] + [429] * 7
    assert replies[0].json()["mode"] == "BANNED"
    assert 1 <= int(replies[1].headers["retry-after"]) <= 10
    # One record for the block and one for the try, and the try is no new case
    assert records(owner, user) == [(session.id, "BLOCK", True), (session.id, "BLOCK", False)]
    assert owner.execute("SELECT count(*) FROM auditor.review_queue WHERE user_id = %s", (user,)).fetchone() == (1,)
    assert len(blocks(owner, user)) == 1

    owner.execute("UPDATE engine.blocks SET last_answer_at = last_answer_at - interval '11 seconds' WHERE user_id = %s", (user,))
    assert [session.ask().status_code for _ in range(2)] == [200, 429]
    assert len(records(owner, user)) == 3


def test_a_blocked_session_that_ended_is_still_blocked(client, owner):
    """A session ends 30 minutes after its last use, a block after an hour. A 404 would tell the app to start a new session."""
    session = App(client, new_id("user")).send("mouse", line())
    assert session.decision() == "BLOCK"
    state.repo.client.delete(f"first:SESSION:{session.id}")
    answer = session.ask().json()
    assert (answer["decision"], answer["mode"]) == ("BLOCK", "BANNED")
    assert records(owner, session.user) == [(session.id, "BLOCK", True), (session.id, "BLOCK", False)]
    assert session.ask().status_code == 429
    for kind, events in (("keyboard", typing(3)), ("mouse", moves(3))):
        assert client.post(f"/stream/{kind}", json=batch(session.id, session.user, events, 9)).status_code == 403
    # Someone else learns nothing about it, and after the block it is only a session that ended
    assert client.post("/evaluate", json=ask(session.id, new_id("other"), "laptop")).status_code == 404
    owner.execute("UPDATE engine.blocks SET created_at = created_at - interval '2 hours', ends_at = ends_at - interval '2 hours' WHERE user_id = %s", (session.user,))
    assert session.ask().status_code == 404


def test_an_allow_from_before_the_block_is_not_given_again(client, owner):
    user = new_id("user")
    known(user)
    session = App(client, user).like_a_person()
    allowed, blocked = session.question(), session.question()
    assert session.decision(allowed) == "ALLOW"
    answer = session.send("mouse", line()).ask(blocked).json()
    assert answer["decision"] == "BLOCK"
    assert session.ask(blocked).json() == answer  # the app didn't hear it the first time
    assert len(records(owner, user)) == 2
    assert session.ask(allowed).json()["mode"] == "BANNED"


def test_a_user_has_a_limit_over_all_sessions_but_each_session_keeps_one_question(client):
    user = new_id("user")
    sessions = [App(client, user) for _ in range(6)]
    late = App(client, user)
    limit = state.repo.USER_EVAL_RATE_LIMIT
    time.sleep(1.02 - time.time() % 1)  # the start of a second
    second = int(time.time())
    key = f"first:USER_EVAL_RATE:{user}:{second}"
    state.repo.client.set(key, limit, ex=5)
    got = [[s.ask().status_code for _ in range(2)] for s in (*sessions[:2], late)]
    if int(time.time()) != second:
        pytest.skip("the laptop was too slow to ask all of it within one second")
    assert got == [[200, 429]] * 3


def test_refused_requests_do_not_use_up_the_limit(client):
    """Whoever sends nonsense in someone's name must not be able to use up that person's questions."""
    session = App(client, new_id("user"))
    for _ in range(30):
        assert session.ask(changed(session.question(), "session_start_time", 1e20)).status_code == 422
    assert session.ask().status_code == 200


def test_every_reason_is_in_the_docs():
    code = (REPO / "engine" / "core" / "orchestrator.py").read_text()
    reasons = set(re.findall(r'block_reason = "(\w+)"', code))
    assert reasons == {"strikes", "robot_mouse", "forbidden_action"}  # each a thing that no person does by chance
    docs = (REPO / "engine" / "docs" / "decision-engine.md").read_text()
    assert not [r for r in reasons if f"`{r}`" not in docs]
