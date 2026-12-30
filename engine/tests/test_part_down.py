"""
A part that is down is not a way in, and one slow request doesn't hold up the others (FR-017, FR-018, SC-005, US7).

Everything goes through the real API, Redis and Postgres. A part "fails" at a chosen call, or hangs behind a relay that stops passing
bytes on. The typing is made up.
"""

import select
import socket
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from urllib.parse import urlsplit

import psycopg
import pytest
from fastapi.testclient import TestClient
from redis.connection import AbstractConnection
from redis.exceptions import ConnectionError as RedisIsAway, OutOfMemoryError

from conftest import with_database
from main import app, state
from persistence import audit_logger, model_store, repository
from persistence.database import Database
from persistence.model_store import Models, ModelType
from persistence.session_repository import SessionRepository
from tests.test_app_keys import KEY, batch, start
from tests.test_bad_input import empty_redis, moves, new_id, typing  # noqa: F401 (empty_redis runs by itself)
from tests.test_blocks import REFUSE, App, blocks, enter_clicks, jump, known, line, records
from tests.test_proof import known_devices, learned, prove, robot, trained

pytestmark = [pytest.mark.usefixtures("local_stack"), pytest.mark.integration]

@pytest.fixture(scope="module")
def client():
    with TestClient(app, raise_server_exceptions=False, headers=KEY) as client:
        yield client


@pytest.fixture
def owner(database):
    """The database owner's login: the engine's own can't read the records."""
    with psycopg.connect(database["owner"], autocommit=True) as conn:
        yield conn


@pytest.fixture(autouse=True)
def no_rate_limit(monkeypatch):
    for name in ("STREAM_RATE_LIMIT", "USER_STREAM_RATE_LIMIT", "EVAL_RATE_LIMIT", "USER_EVAL_RATE_LIMIT"):
        monkeypatch.setattr(state.repo, name, 100_000)


@pytest.fixture(autouse=True)
def nobody_waits():
    """A part that failed in the test before is tried again at once."""
    yield
    forget_failures()


def forget_failures():
    for part in (state.repo.client.connection_pool, state.audit_logger.db):
        if hasattr(part, "pause"):
            part.pause.worked()


# --- A part that fails at a chosen call ----------------------------------------------

class Failing:
    """Counts the calls to one part, and lets some of them fail: before they did their work, or after it, when only the answer gets lost."""

    def __init__(self, part, at=None, on=False, after=False, only=None):
        self.part, self.at, self.on, self.after, self.only = part, at, on, after, only
        self.calls, self.failed = 0, 0

    def fails(self, what):
        if self.only and not self.only(what):
            return False
        self.calls += 1
        fails = self.at is not None and (self.calls >= self.at if self.on else self.calls == self.at)
        self.failed += fails
        return fails


@contextmanager
def failing(part, **how):
    count = Failing(part, **how)
    patch = pytest.MonkeyPatch()
    if part == "redis":
        send = AbstractConnection.send_packed_command

        def send_or_fail(self, command, check_health=True):
            fails = count.fails(b"".join(command) if isinstance(command, list) else command)
            if not fails or count.after:
                send(self, command, check_health=False)
            if fails:
                self.disconnect()
                raise RedisIsAway("away")
        patch.setattr(AbstractConnection, "send_packed_command", send_or_fail)
    else:
        execute = Database.execute  # the class: undone on the shared object it would hide later changes of the class

        def execute_or_fail(self, sql, params):
            fails = count.fails((sql, params))
            rows = execute(self, sql, params) if not fails or count.after else None
            if fails:
                raise psycopg.OperationalError("away")
            return rows
        patch.setattr(Database, "execute", execute_or_fail)
    try:
        yield count
    finally:
        patch.undo()
        forget_failures()


HOW = {"one call": {"on": False}, "from then on": {"on": True}, "the answer is lost": {"on": False, "after": True}}


def one_after_another(part, how, prepare, act, check):
    """The part fails at the first call that `act` makes, then in a new try at the second, and so on until no call is left to fail."""
    for at in range(1, 100):
        ready = prepare()
        with failing(part, at=at, **how) as count:
            reply = act(ready)
        check(ready, reply, f"call {at}, {part}")
        if not count.failed:
            assert at > 1, "nothing was made to fail"
            return
    pytest.fail("100 calls were not enough")


PARTS = pytest.mark.parametrize("part", ["redis", "postgres"])
WAYS = pytest.mark.parametrize("how", HOW.values(), ids=HOW)


@WAYS
@PARTS
@pytest.mark.parametrize("wanted", ["ALLOW", "BLOCK"])
def test_a_question_while_a_part_fails_at_any_moment(client, owner, wanted, part, how):
    user, allowed = new_id("user"), []
    known(user)

    def prepare():
        if wanted == "ALLOW":
            return App(client, user).like_a_person()
        return App(client, new_id("robot")).send("mouse", line())

    def check(session, reply, when):
        assert reply.status_code in (200, 503), (when, reply.status_code)
        saved = [r[1] for r in records(owner, session.user) if r[0] == session.id]
        blocked = [b[0] for b in blocks(owner, session.user)]
        if reply.status_code == 503:
            assert "decision" not in reply.json()
            assert len(saved) <= bool(how.get("after")), when  # saved, but nobody could tell the engine so
        else:
            decision = reply.json()["decision"]
            assert decision in ("CHALLENGE", wanted), when
            assert saved == [decision], when  # exactly one record, and it says what the app was told
            assert (session.id in blocked) == (decision == "BLOCK"), when
            if decision == "ALLOW":
                allowed.append(when)
                assert state.repo.get_session(session.id).last_decision == "ALLOW", when  # an ALLOW that couldn't be kept is none
        if part == "redis" and session.id in blocked:
            assert reply.status_code == 200, when
        # The part is back. A lock that was left when Redis went away ends by itself after 10 seconds, see below
        state.repo.client.delete(f"first:LOCK:{session.id}")
        again = session.ask(session.question(eval_id=new_id("eval")))
        if wanted == "BLOCK":
            assert again.status_code == 429 or again.json()["decision"] == "BLOCK", when
        else:
            assert again.json()["decision"] == "ALLOW", when

    one_after_another(part, how, prepare, lambda session: session.ask(session.question(eval_id=new_id("eval"))), check)
    assert allowed or wanted == "BLOCK"


@WAYS
@pytest.mark.parametrize("kind, part", [("keyboard", "redis"), ("keyboard", "postgres"), ("mouse", "redis")])  # the mouse needs no Postgres
def test_a_batch_is_kept_or_refused_while_a_part_fails(client, kind, part, how):
    """204 means kept. Before this issue the engine said 204 and had kept nothing."""
    events = typing(20) if kind == "keyboard" else moves(12)

    def check(session, reply, when):
        assert reply.status_code in (204, 503), (when, reply.status_code)
        kept = state.repo.get_session(session.id)
        number = kept.last_keyboard_batch_id if kind == "keyboard" else kept.last_mouse_batch_id
        count = (state.repo.get_keyboard_state(session.id).processor.get("keystroke_count", 0) if kind == "keyboard"
                 else len(state.repo.get_mouse_state(session.id).pending_events))
        whole = 20 if kind == "keyboard" else 12
        assert (number, count) in ((0, 0), (1, whole)), when  # all of it or nothing
        if reply.status_code == 204:
            assert number == 1, when
        elif not how.get("after"):
            assert number == 0, when

    one_after_another(part, how, lambda: App(client, new_id("user")),
                      lambda session: client.post(f"/stream/{kind}", json=batch(session.id, session.user, events)), check)


@WAYS
@PARTS
def test_a_proof_counts_whole_or_not_at_all_while_a_part_fails(client, part, how):
    def check(session, reply, when):
        assert reply.status_code in (204, 503), (when, reply.status_code)
        proven, device = state.repo.get_session(session.id).proven_at > 0, known_devices(session.user) == ["laptop"]
        typed = state.repo.get_keyboard_state(session.id).processor
        if reply.status_code == 204:
            assert proven and device, when
        if proven or device:
            assert not typed, when  # typed before the proof, so it may be a stranger's: it must never be learned as the owner's

    one_after_another(part, how, lambda: App(client, new_id("user")).like_a_person(), prove, check)


# --- Each read a decision rests on, failing alone (US7/1) ---------------------------------

def redis_read(name):
    return "redis", lambda sent: b"GET\r\n" in sent and name in sent


def query(sql, kind=None):
    return "postgres", lambda call: call[0] == sql and (kind is None or call[1]["model_type"] == kind.value)


READS = {
    "the session": redis_read(b":SESSION:"), "the typing": redis_read(b"KEYBOARD_STATE:"), "the mouse": redis_read(b"MOUSE_STATE:"),
    "the last place": redis_read(b"LAST_PLACE:"), "a kept answer": redis_read(b"EVAL_DEDUP:"),
    "the known devices": query(repository.SELECT_DEVICES),
    "the models, and how much was learned": query(model_store.SELECT_MODELS),  # one read since issue 55
}


@pytest.mark.parametrize("read", READS.values(), ids=READS)
def test_a_single_read_that_fails_is_never_nothing_found(client, owner, read):
    """Everything else works, so the owner would be allowed. The engine can't be sure: CHALLENGE, with its record (D-059)."""
    user = trained(client, visits=1)
    session = App(client, user).send("keyboard", typing(200, seed=3)).send("mouse", moves())
    before, models = len(records(owner, user)), learned(user)
    part, only = read
    with failing(part, at=1, on=True, only=only) as count:
        reply = session.ask(session.question(eval_id=new_id("eval")))
    assert count.failed, "this read was not made"
    assert (reply.status_code, reply.json()["decision"]) == (200, "CHALLENGE")
    assert [r[1] for r in records(owner, user)[before:]] == ["CHALLENGE"]
    assert learned(user) == models


@pytest.mark.parametrize("model", ModelType)
def test_learning_that_fails_changes_no_answer_and_no_model(client, owner, model):
    """The answer is decided and recorded by then. The new windows are not learned; what was learned before stays."""
    user = trained(client, visits=1)
    session = App(client, user).send("keyboard", typing(100, seed=3)).send("mouse", moves())  # too few windows to need the identity model
    before, models = len(records(owner, user)), learned(user)
    with failing("postgres", at=1, on=True, only=query(model_store.UPDATE_MODEL, model)[1]) as count:
        reply = session.ask(session.question(eval_id=new_id("eval")))
    assert count.failed and reply.json()["decision"] == "ALLOW"
    assert [r[1] for r in records(owner, user)[before:]] == ["ALLOW"]
    assert learned(user)[model == ModelType.IDENTITY] == models[model == ModelType.IDENTITY]


def test_without_knowing_the_block_there_is_no_answer(client, owner):
    user = new_id("user")
    known(user)
    session = App(client, user).like_a_person()
    with failing("postgres", at=1, on=True, only=lambda call: call[0] == audit_logger.SELECT_BLOCK):
        reply = session.ask()
    assert reply.status_code == 503 and "decision" not in reply.json()
    assert not records(owner, user)


def test_a_blocked_session_stays_blocked_with_redis_away(client):
    """The block is in Postgres. Before this issue the answer was CHALLENGE."""
    session = App(client, new_id("user")).send("mouse", line())
    assert session.decision() == "BLOCK"
    with failing("redis", at=1, on=True):
        replies = [session.ask() for _ in range(3)]
    assert replies[0].json()["mode"] == "BANNED"
    assert [r.status_code for r in replies] == [200, 429, 429]


def test_typing_that_can_not_be_judged_is_not_accepted(client):
    """Without the model it would count as ordinary, and end a run of strange typing."""
    user = trained(client, visits=1)
    session = App(client, user)
    with failing("postgres", at=1, on=True, only=query(model_store.SELECT_MODEL)[1]):
        assert client.post("/stream/keyboard", json=batch(session.id, user, typing(30))).status_code == 503
    assert client.post("/stream/keyboard", json=batch(session.id, user, typing(30))).status_code == 204  # the same number is still free


# --- A Redis that is full: it reads, but refuses to write (PRIV-22, US7/3) ---------------

def writes_refused(monkeypatch):
    """What Redis does at its memory limit. The real limit belongs to the whole server, so a test doesn't touch it."""
    send = AbstractConnection.send_packed_command

    def refuse(self, command, check_health=True):
        sent = b"".join(command) if isinstance(command, list) else command
        if any(b"\r\n" + name + b"\r\n" in sent for name in (b"SET", b"SETEX", b"INCR", b"HSET", b"HINCRBY")):
            self.disconnect()
            raise OutOfMemoryError("command not allowed when used memory > 'maxmemory'")
        send(self, command, check_health=False)
    monkeypatch.setattr(AbstractConnection, "send_packed_command", refuse)


def test_a_full_redis_is_never_answered_with_ok(client, owner, monkeypatch):
    user, robot = new_id("user"), new_id("robot")
    known(user)
    session, blocked = App(client, user).like_a_person(), App(client, robot).send("mouse", line())
    assert blocked.decision() == "BLOCK"
    writes_refused(monkeypatch)
    assert client.post("/sessions", json={"user_id": user}).status_code == 503
    for kind, events in (("keyboard", typing(5)), ("mouse", moves())):
        assert client.post(f"/stream/{kind}", json=batch(session.id, user, events, 9)).status_code == 503
    assert prove(session).status_code == 503
    assert [session.decision(session.question(eval_id=new_id("eval"))) for _ in range(3)] == ["CHALLENGE"] * 3
    assert [r[1] for r in records(owner, user)] == ["CHALLENGE"] * 3
    assert blocked.ask().json()["mode"] == "BANNED"


# --- One account can't fill Redis ----------------------------------------------------------

def test_a_user_has_a_limited_number_of_sessions_and_nobody_is_locked_out(client):
    user, other = new_id("user"), new_id("other")
    neighbour = start(client, other)
    blocked = App(client, user).send("mouse", line())
    assert blocked.decision() == "BLOCK"
    sessions = [App(client, user, f"device-{n}").send("mouse", moves()) for n in range(25)]
    there = [bool(state.repo.get_session(s.id)) for s in sessions]
    assert there == [False] * 5 + [True] * 20  # the oldest end, a new one is never refused
    assert state.repo.client.exists(*(f"first:MOUSE_STATE:{s.id}" for s in sessions)) == 20
    assert sessions[0].ask().status_code == 404
    assert blocked.ask().json()["mode"] == "BANNED"  # starting many sessions ends no block
    assert state.repo.get_session(neighbour)


def test_the_session_in_use_is_not_the_one_that_ends(client):
    """Before the review the session that began first ended, also when it was the only one in use."""
    user = new_id("user")
    mine = App(client, user).send("mouse", moves())
    for n in range(25):
        other = App(client, user, f"device-{n}")
        state.repo.client.delete(f"first:SESSION:{other.id}")  # it ended long ago
    assert mine.ask().status_code == 200
    for n in range(25):  # all of these go on
        App(client, user, f"other-{n}")
        time.sleep(0.002)  # Redis counts in milliseconds
        mine.send("mouse", moves())
    assert mine.ask().status_code == 200
    assert state.repo.client.scard(f"first:USER_SESSIONS:{user}") <= 20


def test_the_limit_holds_for_sessions_in_use_for_a_long_time(client):
    """The list of a user's sessions ended 30 minutes after the last start, the sessions in use lived on, and 20 more could be started."""
    user, everyone = new_id("user"), []
    name, r = f"first:USER_SESSIONS:{user}", state.repo.client
    for _ in range(3):
        everyone += [App(client, user) for _ in range(20)]
        r.expire(name, 5)  # 30 minutes without a start are nearly over
        alive = [s for s in everyone if r.exists(f"first:SESSION:{s.id}")]
        assert len(alive) == 20 and r.scard(name) == 20
        for number, session in enumerate(alive):
            session.send("mouse", moves()) if number % 2 else session.ask()
        assert r.ttl(name) > 1700
    r.delete(name)  # a list that got lost comes back with the use
    alive[0].send("mouse", moves())
    assert r.smembers(name) == {alive[0].id}


# --- An answer that nobody got leaves nothing behind (review of PR 41) -------------------------

@pytest.mark.parametrize("wanted, is_proven", [("ALLOW", False), ("CHALLENGE", False), ("BLOCK", False), ("BLOCK", True)])
def test_a_question_that_ends_in_a_503_changes_nothing(client, owner, wanted, is_proven):
    """Reading works, saving the record doesn't, as with a full disk. Asking again added a strike each time, until the owner was blocked."""
    user = trained(client) if wanted == "CHALLENGE" else new_id("user")
    if wanted == "ALLOW":
        known(user)
    session = App(client, user, "new-laptop" if wanted == "CHALLENGE" else "laptop")
    if is_proven:
        assert prove(session).status_code == 204
    if wanted == "BLOCK":
        session.send("mouse", line())
    elif wanted == "ALLOW":
        session.like_a_person()
    else:
        session.send("keyboard", robot(145)).send("mouse", moves())
    keys = [f"first:{kind}:{session.id}" for kind in ("SESSION", "KEYBOARD_STATE", "MOUSE_STATE")]
    device_keys = lambda: {k for k in state.repo.client.scan_iter("*") if k.split(":")[1] in ("STRIKES", "STRICT", "LAST_PLACE")}
    before, devices = state.repo.client.mget(keys), device_keys()
    body = session.question(eval_id=new_id("eval"))
    owner.execute(REFUSE)
    try:
        owner.execute("CREATE TRIGGER refuse BEFORE INSERT ON engine.audit_logs FOR EACH ROW EXECUTE FUNCTION engine.refuse()")
        assert [session.ask(body).status_code for _ in range(6)] == [503] * 6
    finally:
        owner.execute("DROP FUNCTION engine.refuse() CASCADE")
    assert state.repo.client.mget(keys) == before
    assert device_keys() == devices
    assert not blocks(owner, user)
    assert session.decision(body) == wanted
    assert session.strikes() == {"ALLOW": 0, "CHALLENGE": 0, "BLOCK": 2}[wanted]  # as after one question
    assert state.repo.get_session(session.id).proven_at == 0  # the block ends the proof, a block that nobody got does not


# --- A damaged model (review of PR 41) ----------------------------------------------------------

@pytest.mark.parametrize("damage", ["checksum = 'wrong'", "model_blob = model_blob || 'x'"])
@pytest.mark.parametrize("model", ModelType)
def test_a_damaged_model_asks_for_proof_and_is_replaced_only_after_it(client, owner, damage, model):
    user = trained(client, visits=1)
    session = App(client, user).like_a_person(seed=5)
    stored = "SELECT model_blob, checksum FROM engine.user_behavior_models WHERE user_id = %s AND model_type = %s"
    owner.execute(f"UPDATE engine.user_behavior_models SET {damage} WHERE user_id = %s AND model_type = %s", (user, model.value))
    broken = owner.execute(stored, (user, model.value)).fetchone()
    if model == ModelType.HST:  # it judges when the keys come
        assert client.post("/stream/keyboard", json=batch(session.id, user, typing(60), 9)).status_code == 503
    for _ in range(2):
        reply = session.ask(session.question(eval_id=new_id("eval")))
        assert reply.json()["decision"] == "CHALLENGE"
    record = owner.execute("SELECT payload FROM engine.audit_logs WHERE payload #>> '{actor,user_id}' = %s ORDER BY id DESC", (user,)).fetchone()[0]
    assert "damaged_model" in str(record)
    assert owner.execute(stored, (user, model.value)).fetchone() == broken  # never replaced silently
    assert prove(session).status_code == 204
    session.send("keyboard", typing(60, seed=6), skip=10)
    assert session.decision(session.question(eval_id=new_id("eval"))) == "ALLOW"
    assert owner.execute(stored, (user, model.value)).fetchone() != broken


# --- Two at once (FR-018) --------------------------------------------------------------------

def slow(monkeypatch, thing, name, seconds=0.3):
    """Makes one function slow, so that a second request surely comes in between. Returns an event: it has begun."""
    real, begun = getattr(type(thing), name), threading.Event()

    def slowly(*args, **kwargs):
        result = real(*args, **kwargs)  # read first, then wait: what was read gets old
        begun.set()
        time.sleep(seconds)
        return result
    monkeypatch.setattr(type(thing), name, slowly)
    return begun


def both(first, second, begun):
    """Starts the first, and the second while the first is under way."""
    with ThreadPoolExecutor() as pool:
        one = pool.submit(first)
        assert begun.wait(5)
        two = pool.submit(second)
        return one.result(20), two.result(20)


@pytest.mark.parametrize("numbers", [(1, 2), (2, 1)], ids=["in order", "the later one first"])
@pytest.mark.parametrize("kind", ["keyboard", "mouse"])
def test_two_batches_at_once_lose_no_accepted_event(client, monkeypatch, kind, numbers):
    """The later one first: then the earlier one is told that it's too old (400, as ever). Nothing that got a 204 is lost."""
    session = App(client, new_id("user"))
    begun = slow(monkeypatch, state.repo, f"get_{kind}_state")

    def send(number):
        events = typing(20, seed=number) if kind == "keyboard" else enter_clicks(2)
        return client.post(f"/stream/{kind}", json=batch(session.id, session.user, events, number)).status_code

    codes = both(lambda: send(numbers[0]), lambda: send(numbers[1]), begun)
    assert codes == ((204, 204) if numbers == (1, 2) else (204, 400))
    kept = (state.repo.get_keyboard_state(session.id).processor["keystroke_count"] / 20 if kind == "keyboard"
            else state.repo.get_mouse_state(session.id).total_clicks / 2)
    assert kept == codes.count(204)


def test_a_batch_during_a_question_is_not_lost(client, monkeypatch):
    user = new_id("user")
    known(user)
    session = App(client, user).like_a_person()
    begun = slow(monkeypatch, state.orchestrator.context_processor, "process")
    asked, sent = both(session.ask, lambda: client.post("/stream/keyboard", json=batch(session.id, user, typing(30, seed=5), 2)), begun)
    assert (asked.json()["decision"], sent.status_code) == ("ALLOW", 204)
    kept = state.repo.get_session(session.id)
    assert (kept.last_keyboard_batch_id, kept.last_decision) == (2, "ALLOW")
    typed = state.repo.get_keyboard_state(session.id)
    assert typed.processor["keystroke_count"] == 175
    assert learned(user)[0] + len(typed.completed_windows) == kept.keyboard_window_count  # each window once: learned, or waiting


def test_a_proof_during_a_question_is_not_undone(client, monkeypatch):
    session = App(client, new_id("user")).like_a_person()
    begun = slow(monkeypatch, state.orchestrator.context_processor, "process")
    asked, proof = both(session.ask, lambda: prove(session), begun)
    assert (asked.json()["decision"], proof.status_code) == ("CHALLENGE", 204)
    assert state.repo.get_session(session.id).proven_at > 0
    monkeypatch.undo()
    assert session.decision(session.question(eval_id=new_id("eval"))) == "ALLOW"


def test_a_question_during_a_proof_waits_for_it(client, monkeypatch):
    session = App(client, new_id("user")).send("mouse", moves())
    begun = slow(monkeypatch, state.orchestrator.context_processor.repo, "save_known_device")
    proof, asked = both(lambda: prove(session), session.ask, begun)
    assert (proof.status_code, asked.json()["decision"]) == (204, "ALLOW")
    assert state.repo.get_session(session.id).proven_at > 0


@pytest.mark.parametrize("first", ["the question", "the proof"])
def test_what_a_proof_ends_stays_ended(client, monkeypatch, first):
    """Strikes, the strict device and the jump of the cursor: the question of the same moment must not write the old ones back."""
    user = new_id("user")
    App(client, user).send("mouse", moves()).send("mouse", moves(), skip=14)  # an earlier session leaves a strict device
    session = App(client, user).send("mouse", moves()).send("mouse", jump(), skip=14)
    before = state.repo.get_session(session.id)
    assert before.strikes == 0.5 and before.strict_until > time.time() * 1000
    slow_part = (state.orchestrator.context_processor, "process") if first == "the question" else (state.orchestrator.context_processor.repo, "save_known_device")
    begun = slow(monkeypatch, *slow_part)
    calls = [lambda: session.ask(session.question(eval_id=new_id("eval"))), lambda: prove(session)]
    replies = both(*(calls if first == "the question" else calls[::-1]), begun)
    assert {r.status_code for r in replies} == {200, 204}
    after = state.repo.get_session(session.id)
    assert (after.strikes, after.strict_until, after.mode) == (0, 0, "NORMAL") and after.proven_at > 0
    assert not state.repo.get_mouse_state(session.id).only_jumped
    assert not list(state.repo.client.scan_iter("*STRICT:*"))
    assert session.decision(session.question(eval_id=new_id("eval"))) == "ALLOW"


def test_an_old_proof_does_not_come_back_over_a_new_one(client, monkeypatch):
    session = App(client, new_id("user")).send("mouse", moves())
    assert prove(session).status_code == 204
    old = state.repo.get_session(session.id).proven_at
    begun = slow(monkeypatch, state.orchestrator.context_processor, "process")
    both(session.ask, lambda: prove(session), begun)
    assert state.repo.get_session(session.id).proven_at > old


def test_the_same_question_twice_at_once_is_answered_once(client, owner, monkeypatch):
    user = new_id("user")
    session = App(client, user)
    body = session.question(eval_id=new_id("eval"))
    begun = slow(monkeypatch, state.orchestrator.context_processor, "process")
    one, two = both(lambda: session.ask(body), lambda: session.ask(body), begun)
    assert one.json() == two.json()
    assert len(records(owner, user)) == 1


def test_no_question_gets_past_a_block_of_the_same_moment(client, owner, monkeypatch):
    user = new_id("user")
    known(user)
    session = App(client, user).like_a_person()
    forbidden = session.question(eval_id=new_id("eval"))
    forbidden["role"], forbidden["business_context"]["resource_target"] = "viewer", "admin_panel"
    begun = slow(monkeypatch, state.orchestrator.context_processor, "process")
    one, two = both(lambda: session.ask(forbidden), lambda: session.ask(session.question(eval_id=new_id("eval"))), begun)
    assert one.json()["decision"] == "BLOCK"
    assert two.json().get("decision") == "BLOCK" or two.status_code == 429
    assert len(blocks(owner, user)) == 1


def test_a_batch_does_not_wait_for_learning(client, monkeypatch):
    """Learning took longer than a batch waits, so on a busy computer the batch got a 503 and its typing was lost."""
    user = new_id("user")
    known(user)
    session = App(client, user).like_a_person()
    begun = slow(monkeypatch, state.orchestrator.model_store, "learn_with_retry", 1.5)
    asked, sent = both(session.ask, lambda: client.post("/stream/mouse", json=batch(session.id, user, moves(), 9)), begun)
    assert (asked.json()["decision"], sent.status_code) == ("ALLOW", 204)


def test_a_session_that_was_ended_meanwhile_does_not_come_back(client, monkeypatch):
    session = App(client, new_id("user")).send("mouse", moves())
    begun = slow(monkeypatch, state.repo, "get_mouse_state")
    sent, _ = both(lambda: client.post("/stream/mouse", json=batch(session.id, session.user, moves(), 9)),
                   lambda: state.repo.client.delete(f"first:SESSION:{session.id}"), begun)
    assert sent.status_code == 404
    assert not state.repo.client.exists(f"first:SESSION:{session.id}")


@pytest.mark.parametrize("kind, events", [("mouse", moves), ("keyboard", lambda: typing(20))])
def test_a_batch_never_makes_a_session(client, monkeypatch, kind, events):
    """The session ended after its owner was checked and before it was locked: the batch got a 204, and a session of nobody was left."""
    session = App(client, new_id("user"))
    lock = SessionRepository.locked

    @contextmanager
    def ends_just_before(self, session_id):
        self.client.delete(f"first:SESSION:{session_id}")
        with lock(self, session_id):
            yield
    monkeypatch.setattr(SessionRepository, "locked", ends_just_before)
    assert client.post(f"/stream/{kind}", json=batch(session.id, session.user, events())).status_code == 404
    assert not state.repo.client.exists(*state.repo._keys_of(session.id))
    assert not list(state.repo.client.scan_iter("*USER_SESSIONS:None"))


def test_two_sessions_teach_at_once_and_nothing_is_lost(client, monkeypatch):
    user = new_id("user")
    known(user)
    sessions = [App(client, user).like_a_person(seed) for seed in (1, 2)]
    before = learned(user)
    begun = slow(monkeypatch, Models(state.orchestrator.model_store, user), "count", 0.1)  # after the read, before the save
    replies = both(*(session.ask for session in sessions), begun)
    assert [r.json()["decision"] for r in replies] == ["ALLOW", "ALLOW"]
    assert learned(user) == (before[0] + 40, before[1] + 40)  # 20 windows each


def test_a_lock_that_nobody_ends_holds_only_its_session_and_ends_by_itself(client, owner):
    """As after a crash in the middle of a request."""
    user = new_id("user")
    known(user)
    session, other = App(client, user).like_a_person(), App(client, user).like_a_person()
    name = f"first:LOCK:{session.id}"
    state.repo.client.set(name, "a request that is gone", px=1500)
    begun = time.monotonic()
    assert client.post("/stream/mouse", json=batch(session.id, user, moves(), 2)).status_code == 503
    assert time.monotonic() - begun < 1.4
    assert other.decision() == "ALLOW"
    time.sleep(0.6)
    assert session.decision() == "ALLOW"
    with state.repo.locked(session.id):
        assert 0 < state.repo.client.pttl(name) <= 10_000
    assert not state.repo.client.exists(name)


def test_who_lost_the_lock_writes_nothing(client, owner, monkeypatch):
    """The request took longer than the lock lasts, and another one has the session now."""
    user = new_id("user")
    known(user)
    session = App(client, user).like_a_person()
    real = state.orchestrator.context_processor.process

    def meanwhile(request):
        state.repo.client.set(f"first:LOCK:{session.id}", "another request")
        return real(request)
    monkeypatch.setattr(state.orchestrator.context_processor, "process", meanwhile)
    before = state.repo.client.get(f"first:SESSION:{session.id}")
    assert session.decision() == "CHALLENGE"
    assert [r[1] for r in records(owner, user)] == ["CHALLENGE"]
    assert state.repo.client.get(f"first:SESSION:{session.id}") == before
    assert state.repo.client.get(f"first:LOCK:{session.id}") == "another request"  # nor does it end the other one's lock


# --- A part that hangs: it takes the call and never answers (US7/2, SC-005) ----------------

class Relay:
    """Stands between the engine and a part, and passes everything on until it is told to hang."""

    def __init__(self, port):
        self.target, self.hangs, self.open = port, False, True
        self.door = socket.create_server(("127.0.0.1", 0))
        self.port = self.door.getsockname()[1]
        threading.Thread(target=self._accept, daemon=True).start()

    def _accept(self):
        while self.open:
            try:
                here, _ = self.door.accept()
            except OSError:
                return
            threading.Thread(target=self._pass_on, args=(here, socket.create_connection(("127.0.0.1", self.target))), daemon=True).start()

    def _pass_on(self, here, there):
        with here, there:
            while self.open:
                ready = select.select([here, there], [], [], 0.05)[0] if not self.hangs else time.sleep(0.05)
                for side in ready or []:
                    try:
                        data = side.recv(65536)
                        (there if side is here else here).sendall(data)
                    except OSError:
                        return
                    if not data:
                        return

    def close(self):
        self.open = False
        self.door.close()


@pytest.fixture
def relays(client):
    """Redis and Postgres, each behind a relay."""
    pool, db = state.repo.client.connection_pool, state.audit_logger.db
    address, port = db._address, pool.connection_kwargs["port"]
    ways = {"redis": Relay(port), "postgres": Relay(urlsplit(address).port)}

    def go_through(redis_port, database_address):
        pool.disconnect()
        pool.reset()
        pool.connection_kwargs["port"] = redis_port
        while not db._idle.empty():
            db._idle.get().close()
        db._address = database_address
    parts = urlsplit(address)
    moved = parts._replace(netloc=f"{parts.netloc.rpartition('@')[0]}@127.0.0.1:{ways['postgres'].port}")
    go_through(ways["redis"].port, with_database(moved.geturl(), parts.path.strip("/")))
    try:
        yield ways
    finally:
        for relay in ways.values():
            relay.close()
        go_through(port, address)


def in_time(pool, work, seconds):
    """The answer, and how long it took. Doesn't wait for ever when nothing ends the call."""
    begun = time.monotonic()
    reply = pool.submit(work).result(seconds)
    return reply, time.monotonic() - begun


@pytest.fixture
def crowd():
    pool = ThreadPoolExecutor(80)
    yield pool
    ending = threading.Thread(target=pool.shutdown, kwargs={"cancel_futures": True}, daemon=True)
    ending.start()
    ending.join(15)  # calls that outlive the client never end, and then pytest doesn't either


def test_a_redis_that_hangs_ends_in_a_challenge(client, relays, crowd, owner):
    user = new_id("user")
    known(user)
    session = App(client, user).like_a_person()
    relays["redis"].hangs = True
    reply, took = in_time(crowd, session.ask, 10)
    assert reply.json()["decision"] == "CHALLENGE" and took < 3
    assert [r[1] for r in records(owner, user)] == ["CHALLENGE"]
    relays["redis"].hangs = False
    time.sleep(1.5)
    assert in_time(crowd, session.ask, 10)[0].json()["decision"] == "ALLOW"  # it goes on without a restart


def test_a_postgres_that_hangs_ends_in_a_503(client, relays, crowd):
    user = new_id("user")
    known(user)
    session = App(client, user).like_a_person()
    relays["postgres"].hangs = True
    reply, took = in_time(crowd, session.ask, 10)
    assert reply.status_code == 503 and took < 5
    relays["postgres"].hangs = False
    time.sleep(1.5)
    assert in_time(crowd, session.ask, 10)[0].json()["decision"] == "ALLOW"


def test_others_are_answered_while_one_waits_for_postgres(client, relays, crowd):
    waiting, other = App(client, new_id("user")).like_a_person(), App(client, new_id("other"))
    relays["postgres"].hangs = True
    question = crowd.submit(waiting.ask)
    time.sleep(0.3)
    health, took = in_time(crowd, lambda: client.get("/health"), 10)
    assert health.status_code == 200 and took < 1
    sent, took = in_time(crowd, lambda: client.post("/stream/mouse", json=batch(other.id, other.user, moves())), 10)
    assert sent.status_code == 204 and took < 1
    begun, took = in_time(crowd, lambda: client.post("/sessions", json={"user_id": new_id("new")}), 10)
    assert begun.status_code == 201 and took < 1
    assert not question.done(), "the question didn't wait, so this shows nothing"
    assert question.result(10).status_code == 503


def test_a_crowd_that_waits_does_not_stop_the_others_for_long(client, relays, crowd, monkeypatch):
    """
    More questions than the engine has threads. The first ones find out that Postgres hangs, the next ones are told at once.
    
    How many really wait is counted, because that doesn't depend on the computer. 60 questions also cost processor time, whatever
    Postgres does, so for the time the same crowd with a healthy Postgres is the control: hanging may add less than a second.
    """
    askers = [App(client, new_id("user")) for _ in range(60)]
    other = App(client, new_id("other"))

    def crowded(number, status):
        """How long another request takes while all 60 ask."""
        questions = [crowd.submit(asker.ask) for asker in askers]
        sent, took = in_time(crowd, lambda: client.post("/stream/mouse", json=batch(other.id, other.user, moves(), number)), 20)
        assert sent.status_code == 204
        assert all(q.result(20).status_code == status for q in questions)
        return took

    tries, take = [], Database._take
    monkeypatch.setattr(Database, "_take", lambda self, app: tries.append(1) or take(self, app))
    crowded(1, 200)  # the first one also opens connections
    healthy = crowded(2, 200)
    relays["postgres"].hangs = True
    crowded(3, 503)
    tries.clear()
    assert crowded(4, 503) < healthy + 1
    assert len(tries) <= 5, "one tries after each second, the others are told at once"


# --- The moment a part is back (issue 62) -------------------------------------------------

def back_after_a_failure(monkeypatch, slow_for):
    """Postgres failed over a second ago and is back. The try of `slow_for` (an app, "" for the keys) takes 50 ms, so the others come during it."""
    db, take, begun = state.audit_logger.db, Database._take, threading.Event()

    def slow_take(self, app):
        if app == slow_for and not begun.is_set():
            begun.set()
            time.sleep(0.05)
        return take(self, app)

    db.pause.failed()
    db.pause._until = time.monotonic() - 0.01
    monkeypatch.setattr(Database, "_take", slow_take)
    return begun


def test_the_reading_of_the_keys_does_not_cost_a_question_its_answer(client, monkeypatch):
    """The copy of the keys is old, so it is read again beside this question, and that takes the one try after the failure."""
    user = new_id("user")
    known(user)
    session = App(client, user).like_a_person()
    keys_try = back_after_a_failure(monkeypatch, slow_for="")
    find = state.audit_logger.find_blocks

    def after_the_keys(*args, **kwargs):
        assert keys_try.wait(5), "the keys were not read, so this shows nothing"
        return find(*args, **kwargs)

    monkeypatch.setattr(state.audit_logger, "find_blocks", after_the_keys)
    monkeypatch.setattr(state.keys, "_read_at", time.monotonic() - state.keys.RENEWED - 1)
    assert session.decision() == "ALLOW"


def test_everybody_who_asks_at_once_after_an_outage_is_answered(client, crowd, monkeypatch):
    sessions = []
    for _ in range(10):
        user = new_id("user")
        known(user)
        sessions.append(App(client, user).like_a_person())
    back_after_a_failure(monkeypatch, slow_for="first")
    replies = [q.result(20) for q in [crowd.submit(s.ask) for s in sessions]]
    assert [r.status_code for r in replies] == [200] * 10
    assert [r.json()["decision"] for r in replies] == ["ALLOW"] * 10
