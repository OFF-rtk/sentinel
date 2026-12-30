"""A test key returns the answer asked for, and leaves nothing in real data (FR-010, US3.2, US3.5)."""

import time
from concurrent.futures import ThreadPoolExecutor

import pytest

from main import state
from tests.test_app_keys import requests_of
from tests.test_bad_input import empty_redis, stored  # noqa: F401 (a fixture for each test here)
from tests.v1.helpers import ANNA, BROWSER, Visit, word

pytestmark = [pytest.mark.usefixtures("local_stack"), pytest.mark.integration]


@pytest.fixture
def trial(shop):
    return lambda path, body: shop.post(path, body, key=shop.test_key)


def question(**more):
    return {"session": "ses_test_x", "question": "1", "action": "withdraw", "user": ANNA, "role": "customer",
            "client": {"device": "laptop", "address": "192.168.1.100", "browser": BROWSER}, **more}


def everything(database):
    """With the counters per second, which stored() leaves out: a test must not use up a limit either."""
    return {**stored(database), "counters": sorted(state.repo.client.keys("*_RATE:*"))}


def test_the_three_answers(trial):
    for decision in ("allow", "challenge", "block"):
        answer = trial("/v1/decisions", question(test_answer=decision)).json()
        assert (answer["decision"], answer["test"]) == (decision, True)
        assert answer["reference"].startswith("evt_test_")
        assert bool(answer["reasons"]) == (decision != "allow") and bool(answer["proofs"]) == (decision == "challenge")


def test_without_an_answer_asked_for_it_is_never_an_allow(trial):
    """A test key left in a real app must not open the door."""
    assert trial("/v1/decisions", question()).json()["decision"] == "challenge"


def test_answers_look_like_real_ones(shop, trial):
    real = Visit(shop, ANNA).like_a_person().answer()
    fixed = trial("/v1/decisions", question(test_answer="challenge")).json()
    assert {k: type(v) for k, v in real.items()} == {k: type(v) for k, v in fixed.items()}
    assert trial("/v1/sessions", {}).json().keys() == shop.post("/v1/sessions", {}).json().keys()


def test_nothing_is_left_anywhere(shop, trial, database):
    state.repo.client.flushdb()  # what earlier tests left ends by itself, perhaps just now
    real = Visit(shop, ANNA)
    time.sleep(1.05 - time.time() % 1)  # the counters of the visit are those of the second before
    state.repo.client.delete(*state.repo.client.keys("*_RATE:*"))
    before = everything(database)
    session = trial("/v1/sessions", {"device": "laptop", "user": ANNA}).json()["session"]
    assert session.startswith("ses_test_")
    assert trial(f"/v1/sessions/{session}/behaviour", {"number": 1, "keys": [], "pointer": []}).status_code == 204
    for decision in ("allow", "challenge", "block"):
        assert trial("/v1/decisions", question(session=session, test_answer=decision)).status_code == 200
    for outcome, more in (("login_worked", {}), ("proof_passed", {"proof": "code"}), ("fraud_confirmed", {"reference": "evt_test_1"})):
        body = {"report": "1", "outcome": outcome, "user": ANNA, **({} if outcome == "fraud_confirmed" else {"session": session}), **more}
        assert trial("/v1/outcomes", body).status_code == 204
    assert everything(database) == before
    assert real.state()["proven_at"] == 0


def test_the_code_for_test_keys_has_no_app(shop, trial, monkeypatch):
    """Without an app every read and write of the storage is an error, so nothing can be added there by mistake."""
    from contextvars import ContextVar
    from persistence import apps
    monkeypatch.setattr(apps, "_serving", ContextVar("nobody"))
    seen = []
    from v1 import trial as code
    real = code.Trial.decide
    monkeypatch.setattr(code.Trial, "decide", lambda *a: seen.append(apps._serving.get(None)) or real(*a))
    assert trial("/v1/decisions", question()).status_code == 200
    assert seen == [None]


def test_the_two_kinds_of_session_do_not_mix(shop, trial):
    real = Visit(shop, ANNA)
    for path, body in ((f"/v1/sessions/{real.id}/behaviour", real.batch()), ("/v1/decisions", real.question()),
                       ("/v1/outcomes", {"report": "1", "outcome": "login_worked", "session": real.id, "user": ANNA})):
        assert word(trial(path, body)) == (404, "no_session")
    made = trial("/v1/sessions", {"device": "laptop"}).json()["session"]
    assert word(shop.post("/v1/decisions", question(session=made))) == (404, "no_session")


def test_a_real_key_can_not_ask_for_an_answer(shop):
    visit = Visit(shop, ANNA)
    assert word(visit.ask(test_answer="allow")) == (422, "test_only")


def test_a_real_key_that_asks_for_an_answer_leaves_nothing(shop, database):
    """The dashboard's console relies on it: it sends only questions with a test_answer, so even a real key could do nothing there (D-141)."""
    visit = Visit(shop, ANNA)
    time.sleep(1.05 - time.time() % 1)  # the counters of the visit are those of the second before
    state.repo.client.delete(*state.repo.client.keys("*_RATE:*"))
    before = everything(database)
    for decision in ("allow", "challenge", "block"):
        assert word(visit.ask(test_answer=decision)) == (422, "test_only")
    for wrong in ("", "yes", 1, [], {}):
        assert word(visit.ask(test_answer=wrong)) == (422, "bad_value")
    assert everything(database) == before


def test_values_are_checked_as_with_a_real_key(trial):
    assert word(trial("/v1/decisions", question(action="withdrawl"))) == (422, "unknown_action")
    assert word(trial("/v1/decisions", question(role="boss"))) == (422, "bad_value")
    proof = {"report": "1", "outcome": "proof_passed", "session": "ses_test_x", "user": ANNA, "proof": "email"}
    assert word(trial("/v1/outcomes", proof)) == (422, "proof_does_not_count")


def test_a_test_key_works_on_v1_only(shop, trial, database):
    before = everything(database)
    for path, body in requests_of("ses_x", ANNA).items():
        reply = trial(path, body)
        assert reply.status_code == 403 and "/v1" in reply.json()["detail"]
    assert everything(database) == before


def test_many_test_requests_take_no_place_of_real_ones(shop, trial, monkeypatch):
    """30 requests of an app may run at once. Tests have a few places of their own."""
    from v1 import trial as code
    real, running, most = code.Trial.decide, [], []

    def slow(*a):
        running.append(1)
        most.append(len(running))
        time.sleep(0.2)
        running.pop()
        return real(*a)
    monkeypatch.setattr(code.Trial, "decide", slow)
    visit = Visit(shop, ANNA)
    with ThreadPoolExecutor(20) as many:
        tests = [many.submit(trial, "/v1/decisions", question()) for _ in range(19)]
        time.sleep(0.1)
        begun = time.monotonic()
        assert visit.ask().status_code == 200
        took = time.monotonic() - begun
        assert all(t.result().status_code == 200 for t in tests)
    assert took < 0.2 and max(most) <= 3
