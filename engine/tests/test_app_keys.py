"""
Only known apps ask, each session has one owner, and an answer fits one question (FR-001, FR-002, FR-004, US3).

Everything goes through the real API, Redis and Postgres. The typing is made up.
"""

import copy
import hashlib
import json
import logging
import os
import secrets
import subprocess
import sys

import psycopg
import pytest
from fastapi.testclient import TestClient
from redis.exceptions import ConnectionError as RedisIsAway

from conftest import APP_KEY, REPO
from main import app, state
from tests.test_bad_input import changed, empty_redis, moves, new_id, question, stored, typing  # noqa: F401 (empty_redis runs by itself)

pytestmark = [pytest.mark.usefixtures("local_stack"), pytest.mark.integration]

KEY = {"Authorization": f"Bearer {APP_KEY}"}


@pytest.fixture(scope="module")
def client():
    """Without the key: each test says which one it sends."""
    with TestClient(app, raise_server_exceptions=False) as client:
        yield client


def start(client, user, device="laptop"):
    reply = client.post("/sessions", json={"user_id": user, "device_id": device}, headers=KEY)
    assert reply.status_code == 201, reply.text
    return reply.json()["session_id"]


def batch(session, user, events, number=1):
    return {"session_id": session, "user_id": user, "batch_id": number, "events": events}


def ask(session, user, device="laptop", **more):
    body = changed(question(session_id=session, **more), "request_context.user_id", user)
    body["client_fingerprint"] = None if device is None else {"device_id": device}
    return body


def requests_of(session, user):
    return {"/sessions": {"user_id": user, "device_id": "laptop"}, "/stream/keyboard": batch(session, user, typing(3)),
            "/stream/mouse": batch(session, user, moves()), "/evaluate": ask(session, user)}


# --- The app key (FR-001) ----------------------------------------------------------

WRONG = {
    "no header": {},
    "another key": {"Authorization": "Bearer " + "0" * len(APP_KEY)},
    "the key without its last letter": {"Authorization": f"Bearer {APP_KEY[:-1]}"},
    "the key and more": {"Authorization": f"Bearer {APP_KEY}0"},
    "an empty key": {"Authorization": "Bearer "},
    "another scheme": {"Authorization": f"Basic {APP_KEY}"},
    "the key alone": {"Authorization": APP_KEY},
    "another header": {"X-Api-Key": APP_KEY},
    "letters outside ASCII": {"Authorization": "Bearer clé".encode()},
}


@pytest.mark.parametrize("path", ["/sessions", "/stream/keyboard", "/stream/mouse", "/evaluate"])
@pytest.mark.parametrize("headers", WRONG.values(), ids=WRONG)
def test_without_the_key_nothing_is_answered_or_stored(client, database, path, headers):
    user = new_id("user")
    body = requests_of(start(client, user), user)[path]
    before = stored(database)
    reply = client.post(path, json=body, headers=headers)
    assert reply.status_code == 401
    assert reply.headers["www-authenticate"] == "Bearer"
    assert stored(database) == before
    assert client.post(path, json=body, headers=KEY).is_success  # the same request with the key


def test_a_key_in_the_address_does_not_count(client):
    """It would stand in the access log."""
    reply = client.post(f"/sessions?key={APP_KEY}&authorization=Bearer%20{APP_KEY}", json={"user_id": new_id("user")})
    assert reply.status_code == 401


def test_two_keys_in_one_request_are_refused(client):
    reply = client.post("/sessions", json={"user_id": new_id("user")}, headers=[("Authorization", KEY["Authorization"]), ("Authorization", "Bearer x")])
    assert reply.status_code == 401


def test_only_health_answers_without_a_key(client):
    assert client.get("/health").status_code == 200
    for path in ("/", "/docs", "/openapi.json", "/redoc", "/no-such-page"):
        assert client.get(path, follow_redirects=False).status_code == 401, path


def test_a_stranger_is_refused_before_the_body_is_judged(client):
    """Otherwise the size and shape of what the engine takes could be tried out without a key."""
    assert client.post("/evaluate", content=b"{").status_code == 401
    assert client.post("/evaluate", content=b"x" * 3_000_000).status_code == 401


def test_the_key_is_compared_in_constant_time(client, monkeypatch):
    import hmac
    real, compared = hmac.compare_digest, []
    monkeypatch.setattr(hmac, "compare_digest", lambda a, b: compared.append((a, b)) or real(a, b))
    for headers in (KEY, {"Authorization": "Bearer x"}):
        client.post("/sessions", json={"user_id": new_id("user")}, headers=headers)
    assert len(compared) == 2
    assert len({len(value) for pair in compared for value in pair}) == 1  # the length of a guess doesn't show either
    assert APP_KEY not in str(compared)


def test_the_key_is_in_no_log_answer_or_storage(client, database, caplog, capfd):
    user = new_id("user")
    with caplog.at_level(logging.DEBUG):
        session = start(client, user)
        replies = [client.post(path, json=body, headers=headers).text for path, body in requests_of(session, user).items()
                   for headers in (KEY, {"Authorization": APP_KEY}, {"Authorization": f"Bearer {APP_KEY}x"})]
        replies.append(client.post("/evaluate", json={"session_id": 1}, headers=KEY).text)
    out = capfd.readouterr()
    for text in (caplog.text, out.out, out.err, str(replies), str(stored(database)), str(vars(state))):
        assert APP_KEY not in text


@pytest.mark.parametrize("key", [None, "", "tiny-key"], ids=["no key", "an empty key", "a short key"])
def test_the_stack_does_not_start_without_a_good_key(database, key):
    """Since issue 44 the step before the engine reads it: compose starts the engine only when db/migrate.py ended well."""
    env = {k: v for k, v in os.environ.items() if k != "SENTINEL_APP_KEY"} | ({} if key is None else {"SENTINEL_APP_KEY": key})
    count = lambda: len(stored(database)["engine.app_keys"])
    before = count()
    done = subprocess.run([sys.executable, REPO / "db" / "migrate.py"], env={**env, "ADMIN_DATABASE_URL": database["owner"]},
                          capture_output=True, text=True, timeout=60)
    assert done.returncode != 0
    assert "SENTINEL_APP_KEY" in done.stderr
    assert not key or key not in done.stdout + done.stderr
    assert count() == before


def keys_of(owner):
    return owner.execute("SELECT key_hash, revoked_at IS NULL FROM engine.app_keys WHERE from_settings ORDER BY id").fetchall()


def test_another_key_in_the_settings_takes_the_place_of_the_one_before(database):
    """As in M1. One that the admin revoked doesn't come back with the next start, and the admin is told."""
    old, new = (secrets.token_hex(24) for _ in range(2))
    digest = lambda key: hashlib.sha256(key.encode()).digest()

    def start_with(key):
        done = subprocess.run([sys.executable, REPO / "db" / "migrate.py"], capture_output=True, text=True, timeout=60,
                              env={**os.environ, "ADMIN_DATABASE_URL": database["owner"], "SENTINEL_APP_KEY": key})
        assert done.returncode == 0 and key not in done.stdout + done.stderr, done.stderr
        return done.stdout + done.stderr

    with psycopg.connect(database["owner"], autocommit=True) as owner:
        before = keys_of(owner)
        try:
            for _ in range(2):  # a second start changes nothing
                start_with(old)
                assert keys_of(owner)[-1] == (digest(old), True)
            assert "revoked" not in start_with(new)
            assert keys_of(owner)[-2:] == [(digest(old), False), (digest(new), True)]
            owner.execute("SELECT engine.revoke_key(id) FROM engine.app_keys WHERE key_hash = %s", (digest(new),))
            assert "revoked" in start_with(new)
            assert keys_of(owner)[-1] == (digest(new), False)
        finally:  # the key of the other tests works again
            owner.execute("DELETE FROM engine.app_keys WHERE key_hash = ANY(%s)", ([digest(old), digest(new)],))
            owner.execute("UPDATE engine.app_keys SET revoked_at = NULL WHERE key_hash = %s", (digest(APP_KEY),))
            assert keys_of(owner) == before


def test_the_key_in_the_settings_is_never_changed_silently(database):
    """The admin hears it when the first app's key stops, and a key that can't be the first app's stops nothing."""
    keys = {name: secrets.token_hex(24) for name in ("old", "new", "of another app", "revoked", "for tests")}
    digest = {name: hashlib.sha256(key.encode()).digest() for name, key in keys.items()}

    def start_with(name):
        done = subprocess.run([sys.executable, REPO / "db" / "migrate.py"], capture_output=True, text=True, timeout=60,
                              env={**os.environ, "ADMIN_DATABASE_URL": database["owner"], "SENTINEL_APP_KEY": keys[name]})
        assert done.returncode == 0 and not any(key in done.stdout + done.stderr for key in keys.values())
        return done.stderr

    with psycopg.connect(database["owner"], autocommit=True) as owner:
        before = keys_of(owner)
        works = lambda name: owner.execute("SELECT revoked_at IS NULL FROM engine.app_keys WHERE key_hash = %s", (digest[name],)).fetchone() == (True,)
        try:
            owner.execute("SELECT engine.add_app('settings-test')")
            owner.execute("SELECT engine.add_key('settings-test', %s)", (digest["of another app"],))
            owner.execute("SELECT engine.revoke_key(engine.add_key('first', %s))", (digest["revoked"],))
            start_with("old")
            assert start_with("old") == ""  # nothing new, nothing to say
            said = start_with("of another app")
            assert "Warning" in said and "settings-test" in said
            assert works("old") and works("of another app")
            assert "revoked" in start_with("revoked")
            assert works("old") and not works("revoked")
            owner.execute("SELECT engine.add_test_key('first', %s)", (digest["for tests"],))
            assert "for tests" in start_with("for tests")  # else every real login would get a fixed answer
            assert works("old")
            assert "Warning" in start_with("new")  # it takes the place of the one before
            assert works("new") and not works("old")
        finally:
            owner.execute("DELETE FROM engine.app_keys WHERE key_hash = ANY(%s)", (list(digest.values()),))
            owner.execute("DELETE FROM engine.apps WHERE app = 'settings-test'")
            owner.execute("UPDATE engine.app_keys SET revoked_at = NULL WHERE key_hash = %s", (hashlib.sha256(APP_KEY.encode()).digest(),))
            assert keys_of(owner) == before


def test_the_key_in_the_settings_in_every_order(database):
    """
    Three keys of the first app and one of another app; each can be made by the admin's command, put into .env, or revoked. Every order of up to four
    such steps is compared with the rule: a key that was ever in .env stops when another one takes its place there, whoever made it. Nothing else stops.
    """
    digest = {name: hashlib.sha256(f"every-order-{name}".encode()).digest() for name in ("a", "b", "c", "other app's")}
    steps = [(what, key) for key in "abc" for what in ("made", "in .env", "revoked")] + [("in .env", "other app's")]
    tried = []

    def by_the_rule(works, was_in_env, what, key):
        """works: key -> bool, for each key that exists. Returns the answer and the state after it."""
        works, was_in_env = dict(works), set(was_in_env)
        if what == "made":
            if key in works:
                return "exists", works, was_in_env
            works[key] = True
            return "made", works, was_in_env
        if what == "revoked":
            answer = works.get(key, False)
            works.update({key: False} if key in works else {})
            return answer, works, was_in_env
        if key == "other app's":
            return "of another app", works, was_in_env
        if works.get(key) is False:
            return "revoked", works, was_in_env
        stopped = {k for k in was_in_env - {key} if works[k]}
        works.update(dict.fromkeys(stopped, False) | {key: True})
        return "replaced" if stopped else "fine", works, was_in_env | {key}

    def do(conn, what, key):
        if what == "made":
            try:
                with conn.transaction():
                    conn.execute("SELECT engine.add_key('first', %s)", (digest[key],))
                return "made"
            except psycopg.errors.UniqueViolation:
                return "exists"
        if what == "revoked":
            return conn.execute("SELECT coalesce((SELECT engine.revoke_key(id) FROM engine.app_keys WHERE key_hash = %s), false)", (digest[key],)).fetchone()[0]
        return conn.execute("SELECT engine.use_key_from_settings(%s)", (digest[key],)).fetchone()[0]

    def go_on(conn, order, works, was_in_env):
        for step in steps:
            with conn.transaction(force_rollback=True):
                answer, works_then, in_env_then = by_the_rule(works, was_in_env, *step)
                assert do(conn, *step) == answer, [*order, step]
                rows = conn.execute("SELECT key_hash, revoked_at IS NULL FROM engine.app_keys WHERE key_hash = ANY(%s)", (list(digest.values()),)).fetchall()
                assert dict(rows) == {digest[k]: w for k, w in works_then.items()}, [*order, step]
                tried.append(1)
                if len(order) < 3:
                    go_on(conn, [*order, step], works_then, in_env_then)

    with psycopg.connect(database["owner"]) as conn, conn.transaction(force_rollback=True):
        conn.execute("UPDATE engine.app_keys SET revoked_at = now() WHERE revoked_at IS NULL")
        conn.execute("SELECT engine.add_app('every-order')")
        conn.execute("SELECT engine.add_key('every-order', %s)", (digest["other app's"],))
        go_on(conn, [], {"other app's": True}, set())
    assert len(tried) == 10 + 10**2 + 10**3 + 10**4


def test_a_browser_gets_no_permission_to_call(client):
    page = {"Origin": "https://shop.example"}
    asked = client.options("/evaluate", headers={**page, "Access-Control-Request-Method": "POST"})
    answered = client.post("/sessions", json={"user_id": new_id("user")}, headers={**page, **KEY})
    for reply in (asked, answered, client.get("/health", headers=page)):
        assert not [name for name in reply.headers if name.startswith("access-control-")]


# --- One session, one owner (FR-002) -------------------------------------------------

def test_the_engine_names_each_session(client):
    user = new_id("user")
    sessions = {start(client, user) for _ in range(20)}
    assert len(sessions) == 20
    assert all(len(s) >= 32 for s in sessions)
    chosen = client.post("/sessions", json={"user_id": user, "session_id": "mine"}, headers=KEY).json()["session_id"]
    assert chosen != "mine"


@pytest.mark.parametrize("body", [{}, {"user_id": ""}, {"user_id": "a\x00b"}, {"user_id": "x" * 5000}, {"user_id": "u", "device_id": "a\nb"},
                                  {"user_id": "u", "device_id": "x" * 5000}], ids=lambda b: str(b)[:30])
def test_a_bad_start_is_refused(client, database, body):
    before = stored(database)
    reply = client.post("/sessions", json=body, headers=KEY)
    assert reply.status_code == 422
    assert "input" not in reply.text and "xxxxx" not in reply.text  # what was sent is not repeated (D-063)
    assert stored(database) == before


def test_a_session_nobody_started_is_refused(client, database):
    user = new_id("user")
    before = stored(database)
    for path, body in requests_of(new_id("own_name"), user).items():
        if path != "/sessions":
            assert client.post(path, json=body, headers=KEY).status_code == 404, path
    assert stored(database) == before


def test_another_user_in_a_session_is_refused(client, database):
    owner, other = new_id("owner"), new_id("other")
    session = start(client, owner)
    before = stored(database)
    for path, body in requests_of(session, other).items():
        if path != "/sessions":
            assert client.post(path, json=body, headers=KEY).status_code == 403, path
    assert stored(database) == before
    for path, body in requests_of(session, owner).items():
        assert client.post(path, json=body, headers=KEY).is_success, path


def test_nobody_else_can_find_a_held_key_by_trying_key_ups(client):
    """Whoever reads Redis sees when a key up fits a held key (D-063). So only the session's own app and user may send one."""
    owner = new_id("owner")
    session = start(client, owner)

    def send(kind, user=owner, headers=KEY, number=1, at=1000.0):
        body = batch(session, user, [{"key": "a", "event_type": kind, "timestamp": at}], number)
        return client.post("/stream/keyboard", json=body, headers=headers).status_code

    def kept():
        return state.repo.client.get(f"first:KEYBOARD_STATE:{session}")

    assert send("DOWN") == 204
    held = kept()
    assert len(json.loads(held)["processor"]["downs"]) == 1
    assert send("UP", headers={}, number=2, at=1100.0) == 401
    assert send("UP", user=new_id("other"), number=2, at=1100.0) == 403
    assert kept() == held
    assert send("UP", number=2, at=1100.0) == 204  # the same key up from its owner fits
    assert json.loads(kept())["processor"]["downs"] == []


@pytest.mark.parametrize("started, asked", [("laptop", "phone"), ("laptop", None), ("laptop", ""), (None, "phone")])
def test_another_device_in_a_session_is_refused(client, database, started, asked):
    user = new_id("user")
    session = start(client, user, started)
    before = stored(database)
    assert client.post("/evaluate", json=ask(session, user, asked), headers=KEY).status_code == 403
    assert stored(database) == before
    assert client.post("/evaluate", json=ask(session, user, started), headers=KEY).status_code == 200


def test_the_owner_stays_the_owner_while_the_session_is_used(client):
    user = new_id("user")
    session = start(client, user)
    for number in range(1, 4):
        assert client.post("/stream/keyboard", json=batch(session, user, typing(30, seed=number), number), headers=KEY).status_code == 204
        assert client.post("/stream/mouse", json=batch(session, user, moves(), number), headers=KEY).status_code == 204
        assert client.post("/evaluate", json=ask(session, user), headers=KEY).status_code == 200
    assert client.post("/evaluate", json=ask(session, new_id("other")), headers=KEY).status_code == 403
    assert client.post("/evaluate", json=ask(session, user, "phone"), headers=KEY).status_code == 403


def test_two_sessions_of_one_user_are_apart(client):
    user = new_id("user")
    home, phone = start(client, user), start(client, user, "phone")
    assert client.post("/evaluate", json=ask(home, user), headers=KEY).status_code == 200
    assert client.post("/evaluate", json=ask(phone, user, "phone"), headers=KEY).status_code == 200
    assert client.post("/evaluate", json=ask(phone, user), headers=KEY).status_code == 403


# --- An answer fits one question (FR-004) ---------------------------------------------

OTHER_QUESTIONS = [
    ("business_context.action_type", "view_balance"), ("business_context.resource_target", "another_account"),
    ("business_context.transaction_details", {"amount": 9000.0, "currency": "EUR", "note": "rent"}),
    ("request_context.endpoint", "/transfer"), ("request_context.ip_address", "203.0.113.9"), ("mfa_status", "none"),
]


def test_the_same_question_gets_the_same_answer(client):
    """Also when other questions came in between: before, the last answer of the session was given."""
    user = new_id("user")
    session = start(client, user)
    first = ask(session, user)
    answer = client.post("/evaluate", json=first, headers=KEY).json()
    assert answer["decision"] == "CHALLENGE"
    assert client.post(f"/sessions/{session}/proof", json={"user_id": user}, headers=KEY).status_code == 204
    assert client.post("/evaluate", json=ask(session, user), headers=KEY).json()["decision"] == "ALLOW"
    assert client.post("/evaluate", json=first, headers=KEY).json() == answer


@pytest.mark.parametrize("where, value", OTHER_QUESTIONS, ids=[w for w, _ in OTHER_QUESTIONS])
def test_an_old_answer_is_not_given_to_another_question(client, database, where, value):
    user = new_id("user")
    first = ask(start(client, user), user)
    assert client.post("/evaluate", json=first, headers=KEY).status_code == 200
    before = stored(database)
    assert client.post("/evaluate", json=changed(first, where, value), headers=KEY).status_code == 409
    assert stored(database) == before


def test_an_old_answer_is_not_given_to_another_session_or_user(client):
    user, other = new_id("user"), new_id("other")
    first = ask(start(client, user), user)
    assert client.post("/evaluate", json=first, headers=KEY).status_code == 200
    for who in (user, other):
        again = changed(copy.deepcopy(first), "request_context.user_id", who) | {"session_id": start(client, who)}
        assert client.post("/evaluate", json=again, headers=KEY).status_code == 409


# --- Limits, and Redis away ------------------------------------------------------------

def test_a_blocked_session_is_limited_too(client, database):
    """Without it, one session writes BLOCK records without end, and other reviews wait behind them (PRIV-26, PRIV-29)."""
    from tests.test_blocks import line  # that file uses this one
    user = new_id("user")
    session = start(client, user)
    client.post("/stream/mouse", json=batch(session, user, line()), headers=KEY)
    assert client.post("/evaluate", json=ask(session, user), headers=KEY).json()["decision"] == "BLOCK"
    codes = [client.post("/evaluate", json=ask(session, user), headers=KEY).status_code for _ in range(40)]
    assert codes[0] == 200 and codes.count(429) >= 10


def test_with_redis_away_nobody_is_allowed_and_nothing_is_lost_in_silence(client, monkeypatch):
    user = new_id("user")
    session = start(client, user)

    def away(*args, **kwargs):
        raise RedisIsAway("away")

    monkeypatch.setattr(state.repo.client, "execute_command", away)
    for path, body in requests_of(session, user).items():
        reply = client.post(path, json=body, headers=KEY)
        if path == "/evaluate":
            assert (reply.status_code, reply.json()["decision"]) == (200, "CHALLENGE")
        else:
            assert reply.status_code == 503, path
