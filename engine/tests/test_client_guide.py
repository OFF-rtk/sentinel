"""
The Python client in docs/sentinel_middleware.md does what the guide says: the code is taken out of the guide and run.

A refusal by the engine must never become an ALLOW. Only when there is no answer, the app's own rule counts (D-034).
"""

import json
import re
import time

import httpx
import pytest
from fastapi.testclient import TestClient

from conftest import APP_KEY, REPO
from main import app, state
from tests.test_bad_input import new_id, typing
from tests.test_blocks import line

pytestmark = pytest.mark.integration


@pytest.fixture(scope="module")
def guide():
    blocks = re.findall(r"^```python\n(.*?)^```$", (REPO / "engine/docs/sentinel_middleware.md").read_text(), re.M | re.S)
    [code] = [b for b in blocks if "class SentinelClient" in b]
    names = {"__name__": "guide"}
    exec(compile(code, "sentinel_middleware.md", "exec"), names)
    return names


def question(action="view_balance"):
    return {"ip_address": "192.0.2.1", "user_agent": "test", "endpoint": "/x", "method": "POST", "service": "bank", "action_type": action,
            "resource_target": "account"}


# --- Without an engine: each answer it could give ----------------------------------

def with_engine_that(guide, evaluate, sessions=lambda: httpx.Response(201, json={"session_id": "ses_x"})):
    client = guide["SentinelClient"]("http://engine", "user", "laptop")
    client._http = httpx.Client(transport=httpx.MockTransport(lambda r: sessions() if r.url.path == "/sessions" else evaluate()))
    return client


@pytest.mark.parametrize("status", [302, 400, 401, 403, 404, 409, 413, 422, 429])
@pytest.mark.parametrize("action", ["view_balance", "login", "withdraw"])
def test_a_refusal_is_never_an_allow(guide, status, action):
    refused = lambda: httpx.Response(status, json={"decision": "ALLOW"})
    assert guide["decide"](with_engine_that(guide, refused), **question(action)) == "HOLD"
    assert guide["decide"](with_engine_that(guide, refused, sessions=refused), **question(action)) == "HOLD"


def away(error):
    def answer():
        raise error("no answer")
    return answer


@pytest.mark.parametrize("answer", [lambda: httpx.Response(500), lambda: httpx.Response(503), away(httpx.ConnectError), away(httpx.ReadTimeout)],
                         ids=["500", "503", "not reachable", "too slow"])
@pytest.mark.parametrize("action, rule", [("view_balance", "ALLOW"), ("login", "CHALLENGE"), ("withdraw", "HOLD"), ("not in the list", "HOLD")])
def test_without_an_answer_the_apps_own_rule_counts(guide, answer, action, rule):
    assert guide["decide"](with_engine_that(guide, answer), **question(action)) == rule
    assert guide["decide"](with_engine_that(guide, answer, sessions=answer), **question(action)) == rule


@pytest.mark.parametrize("later", [404, 429, 500, 503])
def test_a_blocked_login_stays_blocked(guide, later):
    """Also when the session ends before the block does: no new session, and no rule of the app's own that says ALLOW."""
    answers, started = [httpx.Response(200, json={"decision": "BLOCK"})], []

    def sessions():
        started.append(1)
        return httpx.Response(201, json={"session_id": "ses_x"})
    client = with_engine_that(guide, lambda: answers.pop() if answers else httpx.Response(later), sessions)
    assert [guide["decide"](client, **question()) for _ in range(3)] == ["BLOCK"] * 3
    client.stream("keyboard", [])
    assert len(started) == 1


BROKEN = {"empty": b"", "a web page": b"<html>Welcome</html>", "nothing in it": b"{}", "a list": b"[]", "null": b"null", "a text": b'"ALLOW"',
          "not UTF-8": b"\xff", "half an answer": b'{"decision": "ALL'}
NO_DECISION = {"null as decision": b'{"decision": null}', "an unknown decision": b'{"decision": "YES"}', "a list as decision": b'{"decision": ["ALLOW"]}'}
NO_SESSION = {"null as session": b'{"session_id": null}', "an empty session": b'{"session_id": ""}', "a number as session": b'{"session_id": 1}'}


@pytest.mark.parametrize("body", (BROKEN | NO_DECISION).values(), ids=BROKEN | NO_DECISION)
@pytest.mark.parametrize("action", ["view_balance", "login", "withdraw"])
def test_a_broken_answer_is_held(guide, body, action):
    assert guide["decide"](with_engine_that(guide, lambda: httpx.Response(200, content=body)), **question(action)) == "HOLD"


@pytest.mark.parametrize("body", (BROKEN | NO_SESSION).values(), ids=BROKEN | NO_SESSION)
def test_a_broken_start_of_a_session_is_held_and_stops_nobody(guide, body):
    start = lambda: httpx.Response(200, content=body)
    client = with_engine_that(guide, lambda: httpx.Response(200, json={"decision": "ALLOW"}), sessions=start)
    assert guide["decide"](client, **question()) == "HOLD"
    assert client.stream("keyboard", []) is False


def test_a_batch_counts_only_when_the_engine_took_it(guide):
    page = with_engine_that(guide, lambda: httpx.Response(200, content=b"<html>Welcome</html>"))
    assert page.stream("keyboard", []) is False
    assert with_engine_that(guide, lambda: httpx.Response(204)).stream("keyboard", []) is True


# --- With the real engine ----------------------------------------------------------

@pytest.fixture
def client(guide, local_stack):
    with TestClient(app, raise_server_exceptions=False, headers={"Authorization": f"Bearer {APP_KEY}"}) as http:
        client = guide["SentinelClient"]("http://testserver", new_id("user"), "laptop")
        client._http = http
        yield client


def end(session):
    state.repo.client.delete(f"first:SESSION:{session}", f"first:KEYBOARD_STATE:{session}", f"first:MOUSE_STATE:{session}")


def test_the_engine_answers_the_client(guide, client):
    assert client.stream("keyboard", typing(3))
    assert guide["decide"](client, **question()) == "CHALLENGE"  # a new user


def test_after_the_session_ended_work_goes_on_in_a_new_one(guide, client):
    for _ in range(15):
        assert client.stream("keyboard", typing(1))
    first = client.session_id
    end(first)
    assert client.stream("keyboard", typing(3))  # this batch isn't lost
    second = client.session_id
    kept = state.repo.get_session(second)
    assert second != first
    assert (kept.user_id, kept.last_keyboard_batch_id, kept.strikes) == (client.user_id, 1, 0)  # counted from 1 again, so no gap
    end(second)
    assert guide["decide"](client, **question()) == "CHALLENGE"
    assert client.session_id not in (first, second)


def test_another_device_in_the_session_is_not_allowed(guide, client):
    client.stream("keyboard", typing(3))
    client.device_id = "phone"
    assert guide["decide"](client, **question()) == "HOLD"


def test_the_owner_proves_once_and_goes_on(guide, client):
    """One code for several actions, and none in the next session on this device."""
    client.stream("mouse", [{"x": 10, "y": 10, "event_type": "MOVE", "timestamp": time.time() * 1000}])
    assert guide["decide"](client, **question("withdraw")) == "CHALLENGE"
    assert client.prove()
    assert [guide["decide"](client, **question(action)) for action in ("withdraw", "change_email")] == ["ALLOW", "ALLOW"]
    end(client.session_id)
    client.stream("mouse", [{"x": 10, "y": 10, "event_type": "MOVE", "timestamp": time.time() * 1000}])
    assert guide["decide"](client, **question("withdraw")) == "ALLOW"


def test_a_proof_does_not_end_a_block(guide, client):
    assert client.stream("mouse", line())
    assert guide["decide"](client, **question()) == "BLOCK"
    assert not client.prove()
    assert guide["decide"](client, **question()) == "BLOCK"


def test_after_a_block_the_client_starts_no_new_session(guide, client):
    """The session ends 30 minutes after its last use, the block after an hour."""
    assert client.stream("mouse", line())
    assert guide["decide"](client, **question()) == "BLOCK"
    blocked = client.session_id
    end(blocked)
    assert not client.stream("keyboard", typing(3))
    assert guide["decide"](client, **question()) == "BLOCK"
    assert client.session_id == blocked


def test_an_outage_leaves_no_hole_in_the_batch_numbers(guide):
    """More than 10 missing numbers are half a strike, so a batch without an answer must not use one up."""
    client, accepted, away = guide["SentinelClient"]("http://engine", "user", "laptop"), [], []

    def engine(request):
        if request.url.path == "/sessions":
            return httpx.Response(201, json={"session_id": "ses_x"})
        number = json.loads(request.content)["batch_id"]
        if away and away[0] == "before":
            raise httpx.ConnectError("away")
        if number <= max(accepted, default=0):
            return httpx.Response(400, json={"detail": "Duplicate/old batch"})
        accepted.append(number)
        if away:  # the batch was taken, only its answer got lost
            raise httpx.ReadTimeout("slow")
        return httpx.Response(204)

    client._http = httpx.Client(transport=httpx.MockTransport(engine))
    assert client.stream("mouse", []) is True
    for kind_of_outage in ("before", "after"):
        away[:] = [kind_of_outage]
        assert [client.stream("mouse", []) for _ in range(15)] == [False] * 15
        away.clear()
        assert client.stream("mouse", []) is True
    assert all(b - a == 1 for a, b in zip(accepted, accepted[1:]))
