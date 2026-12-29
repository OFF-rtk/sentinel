"""
Bad input is refused before anything is stored, and what a person types stays private (FR-012, FR-015, FR-016, SC-006).

Everything goes through the real API, Redis and Postgres. The typing is made up.
"""

import copy
import json
import logging
import os
import random
import time
import uuid

import psycopg
import pytest
import redis

from conftest import app_client
from main import state

pytestmark = [pytest.mark.usefixtures("local_stack"), pytest.mark.integration]

HOUR = 3_600_000.0


@pytest.fixture(autouse=True)
def empty_redis(local_stack):
    """The tests compare all of Redis before and after, so nothing of an earlier test may expire in between."""
    redis.Redis.from_url(os.environ["REDIS_URL"]).flushdb()


@pytest.fixture(scope="module")
def client():
    with app_client(device="laptop") as client:
        yield client


def new_id(kind):
    return f"bad_input_{kind}_{uuid.uuid4().hex[:8]}"


def typing(keys, start=None, seed=1):
    """Made-up typing with human-like variation."""
    rng, events, t = random.Random(seed), [], time.time() * 1000 - keys * 200 if start is None else start
    for _ in range(keys):
        key, hold = rng.choice("abcdefghijklmnopqrstuvwxyz "), max(40, rng.gauss(95, 18))
        events += [{"key": key, "event_type": "DOWN", "timestamp": t}, {"key": key, "event_type": "UP", "timestamp": t + hold}]
        t += hold + max(20, rng.gauss(110, 40))
    return events


def moves(count=12):
    t = time.time() * 1000 - 1000
    return [{"x": 200 + i * 3, "y": 300 + i % 4, "event_type": "MOVE", "timestamp": t + i * 17} for i in range(count)]


def batch(events):
    return {"session_id": new_id("session"), "user_id": new_id("user"), "batch_id": 1, "events": events}


def question(**session):
    return {
        "session_id": new_id("session"), "role": "seller", "mfa_status": "verified",
        "session_start_time": time.time() * 1000 - 60_000, "eval_id": new_id("eval"),
        "client_fingerprint": {"device_id": "laptop"},
        "request_context": {"ip_address": "192.168.1.100", "user_agent": "Mozilla/5.0 (X11; Linux x86_64) Firefox/140.0",
                            "endpoint": "/withdraw", "method": "POST", "user_id": new_id("user")},
        "business_context": {"service": "payouts", "action_type": "withdraw", "resource_target": "demo_account",
                             "transaction_details": {"amount": 100.0, "currency": "EUR", "note": "rent"}},
        **session,
    }


NORMAL = {
    "/stream/keyboard": (lambda: batch(typing(3)), 204),
    "/stream/mouse": (lambda: batch(moves()), 204),
    "/evaluate": (question, 200),
}


def stored(database):
    """Everything the engine keeps: all of Redis (without the counters of requests per second), and all rows in Postgres."""
    client = state.repo.client
    readers = {"string": client.get, "set": lambda k: sorted(client.smembers(k)), "hash": client.hgetall,
               "zset": lambda k: client.zrange(k, 0, -1, withscores=True)}
    keys = {k: readers[client.type(k)](k) for k in client.keys("*") if "_RATE:" not in k}
    with psycopg.connect(database["owner"]) as conn:
        tables = conn.execute("SELECT schemaname || '.' || tablename FROM pg_tables "
                              "WHERE schemaname IN ('engine', 'auditor') ORDER BY 1").fetchall()
        rows = {t: [r[0] for r in conn.execute(f"SELECT to_jsonb(t)::text FROM {t} t ORDER BY 1")] for (t,) in tables}
    return {"redis": keys, **rows}


def changed(body, where, value):
    """The body with one value replaced. `where` is a path like "events.0.key"."""
    body = copy.deepcopy(body)
    *path, last = where.split(".")
    part = body
    for step in path:
        part = part[int(step)] if isinstance(part, list) else part[step]
    part[int(last) if isinstance(part, list) else last] = value
    return body


def nested(depth):
    value = "x"
    for _ in range(depth):
        value = [value]
    return value


NUL, LONG, LONE = "demo\x00account", "x" * 5000, "\ud800"  # LONE is half a character: Postgres refuses it too
SHORT_TEXTS = {
    "/stream/keyboard": ["session_id", "user_id", "events.0.key"],
    "/stream/mouse": ["session_id", "user_id"],
    "/evaluate": ["session_id", "eval_id", "role", "mfa_status", "client_fingerprint.device_id", "request_context.user_id",
                  "request_context.ip_address", "request_context.user_agent", "request_context.endpoint",
                  "request_context.method", "business_context.service", "business_context.action_type",
                  "business_context.resource_target"],
}
BAD = [
    *[(path, where, value) for path, fields in SHORT_TEXTS.items() for where in fields for value in (NUL, LONG, LONE, "a\nb")],
    *[(path, where, "") for path in ("/stream/keyboard", "/stream/mouse") for where in ("session_id", "user_id")],
    *[(path, "events.0.timestamp", t) for path in ("/stream/keyboard", "/stream/mouse")
      for t in (1e20, -1.0, float("nan"), float("inf"))],
    *[(path, "batch_id", n) for path in ("/stream/keyboard", "/stream/mouse") for n in (0, 10**30, float("nan"))],
    ("/stream/mouse", "events.0.x", 10**9), ("/stream/mouse", "events.0.y", -10**9),
    *[("/evaluate", "session_start_time", t) for t in (1e20, -1e20, float("nan"), float("inf"))],
    *[("/evaluate", "business_context.transaction_details", d) for d in (
        {"note": NUL}, {"no\x00te": 1}, {"note": LONE}, {"note": "x" * 30_000}, {"list": list(range(20_000))},
        {"note": {"deeper": NUL}}, {"note": [NUL]}, {"amount": float("nan")}, {"amount": 10**400}, {"deep": nested(50)})],
]


def bad_name(case):
    path, where, value = case
    return f"{path.rsplit('/')[-1]}-{where}-{ascii(value)[:14]}"


@pytest.mark.parametrize("case", BAD, ids=bad_name)
def test_a_bad_value_is_refused_and_nothing_is_stored(client, database, case):
    path, where, value = case
    make, ok = NORMAL[path]
    before = stored(database)
    start = time.perf_counter()
    reply = client.post(path, content=json.dumps(changed(make(), where, value)), headers={"content-type": "application/json"})
    assert time.perf_counter() - start < 1
    assert reply.status_code == 422, reply.text[:200]
    assert stored(database) == before
    assert client.post(path, json=make()).status_code == ok  # the normal one beside it


BROKEN = {
    "not JSON": b'{"session_id": ',
    "not text": b'{"session_id": "\xff\xfe"}',
    "a number of 5,000 digits": b'{"session_id": "s", "user_id": "u", "batch_id": ' + b"9" * 5000 + b', "events": []}',
    "100,000 lists in each other": b'{"events": ' + b"[" * 100_000 + b"]" * 100_000 + b"}",
    "a list": b"[]",
    "nothing": b"",
}


@pytest.mark.parametrize("path", NORMAL)
@pytest.mark.parametrize("body", BROKEN.values(), ids=BROKEN)
def test_a_broken_body_is_refused(client, database, path, body):
    before = stored(database)
    assert client.post(path, content=body, headers={"content-type": "application/json"}).status_code == 422
    assert stored(database) == before


@pytest.mark.parametrize("path", NORMAL)
@pytest.mark.parametrize("in_pieces", [False, True], ids=["with its length", "in pieces, without its length"])
def test_a_body_that_is_too_large_is_refused_with_413(client, database, path, in_pieces):
    body = json.dumps({"session_id": "x" * 3_000_000}).encode()
    pieces = (body[i:i + 65_536] for i in range(0, len(body), 65_536))
    before, start = stored(database), time.perf_counter()
    reply = client.post(path, content=pieces if in_pieces else body, headers={"content-type": "application/json"})
    assert time.perf_counter() - start < 1
    assert reply.status_code == 413
    assert "large" in reply.json()["detail"]
    assert stored(database) == before


@pytest.mark.parametrize("path, events, limit", [("/stream/keyboard", lambda n: typing(n // 2), 2000),
                                                 ("/stream/mouse", moves, 5000)], ids=["keyboard", "mouse"])
def test_a_batch_has_a_limit_and_the_largest_one_is_quick(client, database, path, events, limit):
    start = time.perf_counter()
    assert client.post(path, json=batch(events(limit))).status_code == 204
    assert time.perf_counter() - start < 1
    before = stored(database)
    assert client.post(path, json=batch(events(limit + 2))).status_code == 422
    assert stored(database) == before


def test_the_refusal_says_what_is_wrong_without_repeating_the_input(client):
    reply = client.post("/stream/keyboard", json=batch([{"key": "secret" * 100, "event_type": "DOWN", "timestamp": 1.0}] * 1000))
    problems = reply.json()["detail"]
    assert problems[0]["loc"] == ["body", "events", 0, "key"] and problems[0]["msg"]
    assert "secret" not in reply.text
    assert len(problems) <= 20


def test_what_a_normal_client_sends_is_still_accepted(client):
    """The formats are frozen (D-008): what v2.1 took from a normal client is taken now."""
    odd_keys = ["é", "ß", "日", "👍🏽", "Dead", "Unidentified", "Process", "AltGraph", "Backspace", "LaunchApplication2", " "]
    events = [{"key": k, "event_type": kind, "timestamp": 1000.0 + i * 100 + (kind == "UP") * 50}
              for i, k in enumerate(odd_keys) for kind in ("DOWN", "UP")]
    assert client.post("/stream/keyboard", json=batch(events)).status_code == 204
    assert client.post("/stream/keyboard", json=batch([])).status_code == 204
    left_screen = [{"x": -1920, "y": 7000, "event_type": "MOVE", "timestamp": 0}]
    assert client.post("/stream/mouse", json=batch(left_screen)).status_code == 204

    for where, value in (
        ("session_start_time", 0), ("session_start_time", time.time() * 1000 + 5 * HOUR), ("eval_id", None),
        ("client_fingerprint", None), ("client_fingerprint.device_id", ""), ("client_fingerprint.ja3_hash", "abc"),
        ("request_context.ip_address", "unknown"), ("request_context.user_agent", "Mozilla/5.0 " + "x" * 1500),
        ("request_context.endpoint", "/api/pay?next=" + "y" * 1500), ("request_context.user_id", "o'brien \"%s\" ключ"),
        ("business_context.transaction_details", {"memo": "two\nlines\tand a tab", "items": [{"id": i, "price": 9.99} for i in range(200)]}),
        ("something_new", {"a": 1}),
    ):
        reply = client.post("/evaluate", json=changed(question(), where, value))
        assert reply.status_code == 200, (where, reply.text[:300])


# --- The engine's clock (FR-015) --------------------------------------------------

def typing_score(session):
    return state.repo.get_keyboard_state(session).last_score


@pytest.mark.parametrize("ahead", [0, HOUR, -HOUR], ids=["right clock", "an hour ahead", "an hour behind"])
def test_a_bad_typing_score_fades_by_the_engines_clock(client, ahead):
    """The second batch comes a moment after the first, whatever time it claims (PRIV-28)."""
    first = batch(typing(60))
    client.post("/stream/keyboard", json=first)
    kept = state.repo.get_keyboard_state(first["session_id"])
    kept.last_score = 1.0
    state.repo._save_keyboard_state(first["session_id"], kept)
    start = first["events"][-1]["timestamp"] + 100 + ahead
    assert client.post("/stream/keyboard", json={**first, "batch_id": 2, "events": typing(10, start=start)}).status_code == 204
    assert typing_score(first["session_id"]) > 0.9


def test_a_bad_typing_score_does_fade_with_time(client, monkeypatch):
    first = batch(typing(60))
    client.post("/stream/keyboard", json=first)
    kept = state.repo.get_keyboard_state(first["session_id"])
    kept.last_score = 1.0
    state.repo._save_keyboard_state(first["session_id"], kept)
    real = time.time
    monkeypatch.setattr(time, "time", lambda: real() + 120)
    client.post("/stream/keyboard", json={**first, "batch_id": 2, "events": typing(10, start=first["events"][-1]["timestamp"] + 100)})
    assert typing_score(first["session_id"]) < 0.9


@pytest.mark.parametrize("start", [0.0, time.time() * 1000 + 5 * HOUR, time.time() * 1000 - 5 * HOUR],
                         ids=["counts from the page's start", "5 hours ahead", "5 hours behind"])
def test_a_client_with_a_wrong_clock_gets_the_same_windows_and_answer(client, start):
    def visit(start):
        events, body = typing(200, start=round(start)), batch([])
        for number, at in enumerate(range(0, 400, 40), start=1):
            assert client.post("/stream/keyboard", json={**body, "batch_id": number, "events": events[at:at + 40]}).status_code == 204
        windows = [w["features"] for w in state.repo.get_keyboard_state(body["session_id"]).completed_windows]
        ask = changed(question(session_id=body["session_id"], session_start_time=start), "request_context.user_id", body["user_id"])
        return windows, client.post("/evaluate", json=ask).json()

    right, wrong = visit(time.time() * 1000 - 40_000), visit(start)
    assert len(wrong[0]) == len(right[0]) == 20
    for a, b in zip(right[0], wrong[0]):
        assert b == pytest.approx(a, abs=0.01)
    assert wrong[1]["decision"] == right[1]["decision"]


# --- Typed text stays private (FR-016, SC-006) --------------------------------------

def test_typed_text_is_nowhere(client, database, caplog, capfd):
    """Unusual letters, so that one of them anywhere is a find. Batches of 7 events cut key presses in two."""
    typed = "žluťoučký kůň œuvre ßøæ " * 5
    t, events = time.time() * 1000 - 60_000, []
    for i, key in enumerate(typed):  # every key goes down before the one before it is up
        events += [(t + i * 100, "DOWN", key), (t + i * 100 + 130, "UP", key)]
    events = [{"key": key, "event_type": kind, "timestamp": at} for at, kind, key in sorted(events)]
    body, unusual = batch([]), {c for c in typed if ord(c) > 127}
    state.orchestrator.context_processor.repo.save_known_device(body["user_id"], "laptop")  # else nothing is learned
    escaped = {json.dumps(c)[1:-1] for c in unusual}

    def look(where, text):
        assert not [c for c in unusual | escaped if c in text], where

    with caplog.at_level(logging.DEBUG):
        for number, at in enumerate(range(0, len(events), 7), start=1):
            assert client.post("/stream/keyboard", json={**body, "batch_id": number, "events": events[at:at + 7]}).status_code == 204
            look("Redis, while typing", "".join(filter(None, [state.repo.client.get(f"first:KEYBOARD_STATE:{body['session_id']}")])))
            state.repo.client.delete(*(state.repo.client.keys("first:STREAM_RATE:*") or ["none"]))
        client.post("/stream/keyboard", json={**body, "batch_id": number, "events": events[:7]})  # refused: an old batch
        client.post("/stream/keyboard", json={**body, "batch_id": number + 1, "events": [{**events[0], "timestamp": -1}]})  # refused
        client.post("/evaluate", json=changed(question(session_id=body["session_id"]), "request_context.user_id", body["user_id"]))
    out = capfd.readouterr()
    look("the log", caplog.text + out.out + out.err)
    kept = stored(database)
    assert any(body["user_id"] in row for row in kept["engine.user_behavior_models"]), "setup: nothing was learned"
    for place, content in kept.items():
        look(place, json.dumps(content, ensure_ascii=False))


def test_the_same_key_is_marked_differently_in_every_session(client):
    """Else someone who reads Redis types each letter in a session of their own, and compares the marks."""
    marks = []
    for user in ("same", "same", "other"):
        body = {**batch([{"key": "a", "event_type": "DOWN", "timestamp": 1000.0}]), "user_id": user}
        assert client.post("/stream/keyboard", json=body).status_code == 204
        kept = json.loads(state.repo.client.get(f"first:KEYBOARD_STATE:{body['session_id']}"))
        marks.append(kept["processor"]["downs"][0][0])
    assert len(set(marks)) == 3
