"""
Every app has its own keys, limits and data (issue 44: FR-001 to FR-004, SC-001, SC-002).

Two made-up apps, with users of the same name. Everything goes through the real API, Redis and Postgres.
"""

import asyncio
import hashlib
import logging
import secrets
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import psycopg
import pytest
from fastapi.testclient import TestClient

import main
from main import app, state
from persistence import app_keys, apps
from tests.test_app_keys import KEY, batch, requests_of
from tests.test_bad_input import empty_redis, moves, new_id, stored, typing  # noqa: F401 (empty_redis runs by itself)
from tests.test_blocks import App, line

pytestmark = [pytest.mark.usefixtures("local_stack"), pytest.mark.integration]

ANNA = "anna"  # in both apps


class Caller:
    """An app's server: every request carries its own key."""

    def __init__(self, http, name, key):
        self.http, self.name, self.key = http, name, key

    def post(self, path, headers=None, **request):  # the helpers of other tests send the first app's key: not here
        return self.http.post(path, headers={"Authorization": f"Bearer {self.key}"}, **request)


@pytest.fixture(scope="module")
def http():
    with TestClient(app, raise_server_exceptions=False) as http:
        yield http


@pytest.fixture
def owner(database):
    with psycopg.connect(database["owner"], autocommit=True) as conn:
        yield conn


def add_key(owner, name):
    key = f"test-{secrets.token_urlsafe(32)}"
    [number] = owner.execute("SELECT engine.add_key(%s, %s)", (name, hashlib.sha256(key.encode()).digest())).fetchone()
    return number, key


def read_keys_again():
    """As if the engine had read the keys long ago."""
    state.keys._read_at = float("-inf")


@pytest.fixture
def two(http, owner, monkeypatch):
    """Two apps nobody has used yet, without a limit that a fast test would reach."""
    for name in ("STREAM_RATE_LIMIT", "USER_STREAM_RATE_LIMIT", "EVAL_RATE_LIMIT", "USER_EVAL_RATE_LIMIT"):
        monkeypatch.setattr(state.repo, name, 100_000)
    callers = []
    for name in (f"shop-{secrets.token_hex(4)}", f"bank-{secrets.token_hex(4)}"):
        owner.execute("SELECT engine.add_app(%s)", (name,))
        owner.execute("SELECT engine.set_limits(%s, 100000, 100000, 100000)", (name,))
        callers.append(Caller(http, name, add_key(owner, name)[1]))
    read_keys_again()
    return callers


def prove(session):
    return session.client.post(f"/sessions/{session.id}/proof", json={"user_id": session.user})


def proven(caller, user=ANNA):
    session = App(caller, user)
    assert prove(session).status_code == 204
    return session


def rows_of(owner, name):
    """How many rows each table holds for this app."""
    tables = [t for (t,) in owner.execute("SELECT table_schema || '.' || table_name FROM information_schema.columns "
                                          "WHERE column_name = 'app' AND table_schema IN ('engine', 'auditor') ORDER BY 1")]
    return {t: owner.execute(f"SELECT count(*) FROM {t} WHERE app = %s", (name,)).fetchone()[0] for t in tables}


# --- Two apps, one user name (US1.4, SC-001) ----------------------------------------------

def test_the_same_user_name_is_two_people(two, owner):
    """Known device, typing, last place, strict device and sessions: nothing of one app shows in the other."""
    shop, bank = two
    for visit in range(3):
        session = App(shop, ANNA)
        if not visit:
            prove(session)
        assert session.like_a_person(seed=visit).decision() == "ALLOW"
    taught = rows_of(owner, shop.name)["engine.user_behavior_models"]
    assert taught == 2
    before = rows_of(owner, shop.name)

    stranger = App(bank, ANNA).like_a_person()
    reply = stranger.ask().json()
    assert (reply["decision"], "unknown_device" in str(stranger_signs(owner, bank.name))) == ("CHALLENGE", True)
    assert rows_of(owner, bank.name)["engine.user_behavior_models"] == 0
    assert rows_of(owner, shop.name) == before
    assert proven(bank).like_a_person(seed=9).decision() == "ALLOW"
    assert rows_of(owner, shop.name) == before
    assert App(shop, ANNA).like_a_person(seed=4).decision() == "ALLOW"


def stranger_signs(owner, name):
    return owner.execute("SELECT payload #> '{sentinel_analysis,anomaly_vectors}' FROM engine.audit_logs WHERE app = %s ORDER BY id DESC LIMIT 1",
                         (name,)).fetchone()[0]


def test_a_block_in_one_app_changes_nothing_in_the_other(two):
    shop, bank = two
    proven(shop), proven(bank)
    robot = App(shop, ANNA).send("mouse", line())
    assert robot.decision() == "BLOCK"
    assert App(shop, ANNA).like_a_person().decision() == "CHALLENGE"  # the device is strict in this app
    assert App(bank, ANNA).like_a_person().decision() == "ALLOW"


def test_strikes_stay_in_their_app(two):
    """Skipped batches make a device strict without any block."""
    shop, bank = two
    proven(shop), proven(bank)
    gaps = App(shop, ANNA)
    for _ in range(3):
        gaps.send("keyboard", typing(3), skip=11)
    assert state_of(shop, App(shop, ANNA)).strict_until > 0
    assert state_of(bank, App(bank, ANNA)).strict_until == 0


def state_of(caller, session):
    with apps.serving(apps.App(caller.name)):
        return state.repo.get_session(session.id)


def test_one_apps_sessions_do_not_end_the_others(two):
    """A user has at most 20 sessions. In each app."""
    shop, bank = two
    first = App(bank, ANNA)
    for n in range(21):
        App(shop, ANNA, f"device-{n}")
    assert state_of(bank, first) is not None


def test_both_apps_can_use_the_same_question_number(two):
    shop, bank = two
    proven(shop)
    body = App(shop, ANNA).like_a_person().question(eval_id="order-1")
    assert shop.post("/evaluate", json=body).json()["decision"] == "ALLOW"
    other = App(bank, ANNA)
    reply = other.ask(other.question(eval_id="order-1"))
    assert (reply.status_code, reply.json()["decision"]) == (200, "CHALLENGE")


# --- Nothing of another app can be reached or noticed (US1.4, US1.7) ------------------------

@pytest.mark.parametrize("kind", ["running", "blocked", "ended while blocked"])
def test_a_session_of_another_app_is_like_none(two, owner, database, kind):
    """The same answer as for a session that never was, also when it is blocked, and nothing changes."""
    shop, bank = two
    session = proven(shop)
    if kind != "running":
        session = App(shop, ANNA).send("mouse", line())
        assert session.decision() == "BLOCK"
    if kind == "ended while blocked":
        state.repo.client.delete(f"{shop.name}:SESSION:{session.id}")
        assert session.ask().status_code in (200, 429)  # its own app still hears of the block
    before = stored(database)

    def answers(name):
        asked = {**requests_of(name, ANNA), f"/sessions/{name}/proof": {"user_id": ANNA}}
        return [(path.replace(name, "?"), reply.status_code, reply.text) for path, body in asked.items() if path != "/sessions"
                for reply in [bank.post(path, json=body)]]
    found = answers(session.id)
    assert {status for _, status, _ in found} == {404}
    assert found == answers(f"ses_{secrets.token_urlsafe(32)}")
    assert stored(database) == before


def test_everything_that_is_kept_names_its_app(two, owner):
    """Each Redis name starts with the app, and each table that holds an app's data got a row for each of the two."""
    shop, bank = two
    state.repo.client.flushdb()
    for caller in two:
        session = proven(caller).like_a_person()
        assert session.ask(session.question(eval_id=new_id("eval"))).json()["decision"] == "ALLOW"
        assert App(caller, ANNA).send("mouse", line()).decision() == "BLOCK"
        App(caller, ANNA).send("keyboard", typing(3), skip=11)
        owner.execute("SELECT engine.add_settings(%s, %s::jsonb)", (caller.name, '{"actions": {"pay": {"strictness": "strict", "without_answer": "hold", "proofs": ["code"]}}}'))
        assert caller.post("/v1/outcomes", json={"report": "1", "outcome": "login_failed", "session": session.id, "user": ANNA}).status_code == 204
    names = {name.partition(":")[::2] for name in state.repo.client.scan_iter("*") if "_RATE:" not in name}
    assert {name for name, _ in names} == {shop.name, bank.name}
    kinds = {name: {rest.split(":")[0] for app_name, rest in names if app_name == name} for name in (shop.name, bank.name)}
    assert kinds[shop.name] == kinds[bank.name] >= {"SESSION", "KEYBOARD_STATE", "MOUSE_STATE", "USER_SESSIONS", "EVAL_DEDUP", "STRICT"}
    for caller in two:
        rows = rows_of(owner, caller.name)
        empty = {t for t, n in rows.items() if not n}
        assert empty == {"engine.user_behavior_models_before_proof", "auditor.reviews", "auditor.agent_traces"}, rows


def test_what_is_kept_for_a_device_can_be_found_by_its_user(two):
    """Issue 5 of M2a deletes a user, so the name keeps the user apart from the device. Neither is readable."""
    shop, _ = two
    proven(shop)
    App(shop, ANNA).send("keyboard", typing(3), skip=11)
    [name] = state.repo.client.scan_iter(f"{shop.name}:STRICT:*")
    assert name.split(":")[2] == hashlib.sha256(ANNA.encode()).hexdigest()
    assert ANNA not in name and "laptop" not in name


# --- Keys (FR-001, FR-002, US1.6, SC-002) -----------------------------------------------------

@pytest.fixture
def clock(monkeypatch):
    """Moves the clock that says how old the copy of the keys is."""
    real, ahead = time.monotonic, [0.0]
    monkeypatch.setattr(app_keys, "monotonic", lambda: real() + ahead[0])

    def move(seconds):
        ahead[0] += seconds
    yield move
    state.keys._read_at = float("-inf")  # it was read "in the future"


def works(http, key):
    return http.post("/sessions", json={"user_id": ANNA}, headers={"Authorization": f"Bearer {key}"}).status_code


def test_a_key_is_changed_under_steady_use(two, owner, clock):
    """0 failed requests: the new key works while the old one still does."""
    http, name, old = two[0].http, two[0].name, two[0].key
    got, stop, using = [], threading.Event(), [old]

    def ask_on():
        while not stop.is_set():
            got.append(works(http, using[0]))
    asker = threading.Thread(target=ask_on)
    asker.start()
    try:
        _, new = add_key(owner, name)
        clock(2)  # an unknown key makes the engine look again, at most once a second
        assert (works(http, new), works(http, old)) == (201, 201)
        using[0] = new
        time.sleep(0.2)
        owner.execute("SELECT engine.revoke_key(id) FROM engine.app_keys WHERE key_hash = %s", (hashlib.sha256(old.encode()).digest(),))
        clock(61)
        assert works(http, old) == 401
        time.sleep(0.2)
    finally:
        stop.set()
        asker.join()
    assert len(got) > 20 and set(got) == {201}


@pytest.mark.parametrize("before_reading", [0, 29, 31, 59])
def test_a_revoked_key_stops_within_60_seconds(two, owner, clock, before_reading):
    """However old the engine's copy was when the key was revoked."""
    http, key = two[0].http, two[0].key
    assert works(http, key) == 201
    clock(before_reading)
    [revoked] = owner.execute("SELECT engine.revoke_key(id) FROM engine.app_keys WHERE key_hash = %s", (hashlib.sha256(key.encode()).digest(),)).fetchone()
    assert revoked is True
    clock(60)
    assert works(http, key) == 401
    assert works(http, two[1].key) == 201


def test_a_new_app_works_without_a_restart(http, owner, clock):
    name = f"new-{secrets.token_hex(4)}"
    owner.execute("SELECT engine.add_app(%s)", (name,))
    _, key = add_key(owner, name)
    clock(2)
    assert works(http, key) == 201


def test_guessing_keys_does_not_reach_postgres_each_time(two, monkeypatch):
    http, reads, read = two[0].http, [], state.keys._rows
    works(http, two[0].key)
    monkeypatch.setattr(state.keys, "_rows", lambda: reads.append(1) or read())
    begun = time.monotonic()
    assert {works(http, secrets.token_hex(24)) for _ in range(60)} == {401}
    assert len(reads) <= time.monotonic() - begun + 1


def test_with_postgres_away_a_key_counts_for_60_seconds_and_then_nobody_is_answered(two, clock, monkeypatch):
    """Option A of D-081: 503, never "yes"."""
    http, key = two[0].http, two[0].key
    assert works(http, key) == 201

    def away():
        raise psycopg.OperationalError("away")
    with monkeypatch.context() as broken:
        broken.setattr(state.keys, "_rows", away)
        assert works(http, key) == 201
        clock(45)
        assert works(http, key) == 201
        clock(16)
        for path, body in requests_of("some_session", ANNA).items():
            assert http.post(path, json=body, headers={"Authorization": f"Bearer {key}"}).status_code == 503, path
        assert works(http, "unknown") == 503
        assert http.get("/health").status_code == 200
    clock(2)
    assert works(http, key) == 201


def test_no_key_is_kept_or_logged_in_readable_form(two, owner, database, caplog, capfd):
    http, key = two[0].http, two[0].key
    with caplog.at_level(logging.DEBUG):
        read_keys_again()
        assert works(http, key) == 201
        wrong = http.post("/sessions", json={"user_id": ANNA}, headers={"Authorization": f"Bearer {key}x"}).text
    out = capfd.readouterr()
    for text in (caplog.text, out.out, out.err, wrong, str(stored(database)), str(vars(state)), str(vars(state.keys))):
        assert key not in text
    assert owner.execute("SELECT count(*) FROM engine.app_keys WHERE key_hash = %s", (hashlib.sha256(key.encode()).digest(),)).fetchone() == (1,)


# --- Limits (FR-004, US1.5) -------------------------------------------------------------------

def limit(owner, caller, behaviour=100_000, questions=100_000, sessions=100_000):
    assert owner.execute("SELECT engine.set_limits(%s, %s, %s, %s)", (caller.name, behaviour, questions, sessions)).fetchone() == (True,)
    read_keys_again()


@pytest.fixture
def one_second(monkeypatch):
    """The engine's clock stands still, so everything is in the same second."""
    now = time.time()
    monkeypatch.setattr(time, "time", lambda: now)


def test_an_app_can_start_only_so_many_sessions(two, owner, one_second):
    shop, bank = two
    limit(owner, shop, sessions=5)
    start = lambda caller: caller.post("/sessions", json={"user_id": new_id("user")}).status_code
    assert [start(shop) for _ in range(8)] == [201] * 5 + [429] * 3
    assert [start(bank) for _ in range(8)] == [201] * 8


def test_the_limits_of_a_new_app(http, owner):
    name = f"new-{secrets.token_hex(4)}"
    owner.execute("SELECT engine.add_app(%s)", (name,))
    assert owner.execute("SELECT behaviour_per_second, questions_per_second, sessions_per_second FROM engine.apps WHERE app = %s",
                         (name,)).fetchone() == (300, 50, 20)


def test_questions_and_behaviour_of_an_app_are_limited(two, owner, one_second):
    """All sessions of the app together, and sessions that run go on counting."""
    shop, bank = two
    sessions = {caller: [App(caller, new_id("user")) for _ in range(4)] for caller in two}
    limit(owner, shop, behaviour=3, questions=3)
    ask_all = lambda caller: [s.ask().status_code for s in sessions[caller]]
    type_all = lambda caller: [caller.post(f"/stream/{kind}", json=batch(s.id, s.user, events)).status_code
                               for kind, events in (("keyboard", typing(3)), ("mouse", moves())) for s in sessions[caller][:2]]
    assert ask_all(shop) == [200, 200, 200, 429] and type_all(shop) == [204, 204, 204, 429]
    assert ask_all(bank) == [200] * 4 and type_all(bank) == [204] * 4


def test_a_batch_over_the_apps_limit_is_no_skipped_one(two, owner, monkeypatch):
    """Else one busy moment of the app would give strikes to all its users."""
    shop, _ = two
    session = App(shop, ANNA).send("keyboard", typing(3))
    limit(owner, shop, behaviour=1)
    with monkeypatch.context() as still:
        now = time.time() + 5
        still.setattr(time, "time", lambda: now)
        codes = [shop.post("/stream/keyboard", json=batch(session.id, ANNA, typing(3), n)).status_code for n in range(2, 20)]
    assert codes == [204] + [429] * 17
    limit(owner, shop)
    assert shop.post("/stream/keyboard", json=batch(session.id, ANNA, typing(3), 20)).status_code == 204
    assert state_of(shop, session).strikes == 0


def test_an_app_whose_requests_all_wait_does_not_stop_the_other(two):
    """
    More requests than the engine has threads (40), and each waits a second for its session. The other app is answered meanwhile.
    """
    shop, bank = two
    busy, other = App(shop, ANNA), App(bank, ANNA)
    state.repo.client.set(f"{shop.name}:LOCK:{busy.id}", "another request", px=20_000)
    with ThreadPoolExecutor(60) as crowd:
        waiting = [crowd.submit(busy.ask) for _ in range(60)]
        time.sleep(0.3)
        begun = time.monotonic()
        assert other.ask().status_code == 200
        took = time.monotonic() - begun
        assert not all(w.done() for w in waiting), "nobody waited, so this shows nothing"
        assert took < 0.6, took
        state.repo.client.delete(f"{shop.name}:LOCK:{busy.id}")
        assert all(w.result(20).status_code == 200 for w in waiting)


class SlowBody:
    """A request with the app's key whose body arrives in these parts, a moment apart, and then never ends."""

    def __init__(self, caller, *parts, apart=0.0, path="/stream/mouse"):
        self.parts, self.apart, self.answer, self.read = list(parts), apart, [], 0
        scope = {"type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": "POST", "scheme": "http", "path": path, "raw_path": path.encode(),
                 "query_string": b"", "root_path": "", "client": ("127.0.0.1", 1), "server": ("127.0.0.1", 2),
                 "headers": [(b"authorization", f"Bearer {caller.key}".encode()), (b"content-type", b"application/json")]}
        self.done = caller.http.portal.start_task_soon(app, scope, self.receive, self.send)

    async def receive(self):
        if not self.parts:
            await asyncio.Event().wait()
        await asyncio.sleep(self.apart)
        self.read += len(self.parts[0])
        return {"type": "http.request", "body": self.parts.pop(0), "more_body": True}

    async def send(self, message):
        self.answer.append(message)

    @property
    def status(self):
        self.done.result(10)
        return self.answer[0]["status"]


def test_bodies_that_never_end_do_not_stop_their_own_app(two):
    """A body that is still on its way uses no thread, so it must not take one of the app's places."""
    shop, _ = two
    session = proven(shop)
    slow = [SlowBody(shop, b'{"session_id"') for _ in range(main.AT_ONCE + 10)]
    time.sleep(0.2)
    with ThreadPoolExecutor(1) as one:
        try:
            assert one.submit(session.ask).result(5).status_code == 200
            assert not any(s.done.done() for s in slow), "nobody waited, so this shows nothing"
        finally:  # first these, or the question would wait for them for ever
            for s in slow:
                s.done.cancel()


@pytest.mark.parametrize("parts, apart", [([b"{"], 0.0), ([b" "] * 1000, 0.05)], ids=["silent", "a byte now and then"])
def test_a_body_has_only_so_much_time(two, monkeypatch, parts, apart):
    monkeypatch.setattr(main, "BODY_SECONDS", 0.5, raising=False)
    begun = time.monotonic()
    slow = SlowBody(two[0], *parts, apart=apart)
    try:
        assert slow.status == 408
        assert time.monotonic() - begun < 2
        assert (b"connection", b"close") in slow.answer[0]["headers"]  # what still comes is not the next request
    finally:
        slow.done.cancel()


def test_the_size_counts_while_the_body_is_read(two, monkeypatch):
    """A body without an end: too large is said after 16 MB, or when its time is over, and never more than 1 MB is kept."""
    part = b" " * 512 * 1024
    endless = SlowBody(two[0], *[part] * 100)
    assert (endless.status, endless.read) == (413, 16 * 1024 * 1024 + len(part))
    monkeypatch.setattr(main, "BODY_SECONDS", 0.5, raising=False)
    slow = SlowBody(two[0], *[part] * 3)
    try:
        assert slow.status == 413
    finally:
        slow.done.cancel()


def test_an_app_can_send_only_so_many_proofs(two, owner, one_second):
    """As many as it may start sessions: a login has one of each."""
    shop, bank = two
    sessions = {caller: [App(caller, new_id("user")) for _ in range(8)] for caller in two}
    limit(owner, shop, sessions=5)
    prove_all = lambda caller: [prove(s).status_code for s in sessions[caller]]
    assert prove_all(shop) == [204] * 5 + [429] * 3
    assert prove_all(bank) == [204] * 8


def test_over_its_limit_an_app_does_not_reach_postgres(two, owner, one_second, monkeypatch):
    """Not with a batch or a proof for a session that never was either: a refusal must cost as little as possible."""
    shop, _ = two
    limit(owner, shop, behaviour=1, questions=1, sessions=1)
    unknown = {path: body for path, body in requests_of("no_such_session", ANNA).items() if path != "/sessions"}
    assert {shop.post(path, json=body).status_code for path, body in unknown.items()} <= {404, 429}  # the first of each kind still counts
    asked = []
    monkeypatch.setattr(state.audit_logger, "find_block", lambda *a: asked.append(a))
    assert {path: shop.post(path, json=body).status_code for path, body in unknown.items()} == dict.fromkeys(unknown, 429)
    assert asked == []


# --- A block that is marked as lifted ------------------------------------------------------------

def test_a_lifted_block_no_longer_counts(two, owner):
    """
    Nothing can mark one yet: that is issue 4 of M2a, which also drops what the session did before. So the robot's line is taken away by hand here.
    """
    shop, _ = two
    proven(shop)
    robot = App(shop, ANNA).send("mouse", line())
    assert robot.decision() == "BLOCK"
    assert App(shop, ANNA).like_a_person().decision() == "CHALLENGE"
    owner.execute("UPDATE engine.blocks SET lifted_at = now() WHERE app = %s", (shop.name,))
    session = state_of(shop, robot)
    session.strikes, session.mode = 0.0, "NORMAL"
    with apps.serving(apps.App(shop.name)):
        state.repo._save_session(robot.id, session)
    state.repo.client.delete(f"{shop.name}:MOUSE_STATE:{robot.id}", *state.repo.client.scan_iter(f"{shop.name}:STRICT:*"))
    assert robot.ask().json()["mode"] != "BANNED"
    assert App(shop, ANNA).like_a_person().decision() == "ALLOW"  # the device is no longer strict because of it


def test_the_engine_can_not_lift_a_block(database):
    with psycopg.connect(database["engine"]) as conn, pytest.raises(psycopg.errors.InsufficientPrivilege):
        conn.execute("UPDATE engine.blocks SET lifted_at = now()")


# --- Without an app nothing is done ----------------------------------------------------------------

def test_storage_without_an_app_is_an_error(http, monkeypatch):
    """Not another app's data, and not a shared place."""
    from contextvars import ContextVar
    monkeypatch.setattr(apps, "_serving", ContextVar("nobody"))
    for work in (lambda: state.repo.get_session("x"), lambda: state.audit_logger.db.execute("SELECT 1", {}),
                 lambda: state.orchestrator.context_processor.repo.get_last_place(ANNA, "laptop")):
        with pytest.raises(LookupError):
            work()


def test_the_first_app_is_the_one_of_the_settings(http):
    assert http.post("/sessions", json={"user_id": ANNA}, headers=KEY).status_code == 201
    assert list(state.repo.client.scan_iter("first:USER_SESSIONS:*"))
