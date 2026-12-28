"""Every address of /v1: a right, a wrong and a repeated request (FR-006, FR-008, US1.2, US1.3, US3.3)."""

import json
import re
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from main import state
from tests.test_bad_input import BROKEN, LONE, LONG, NUL, changed, empty_redis, stored  # noqa: F401 (a fixture for each test here)
from tests.v1.helpers import ANNA, BOB, Shop, Visit, at, word

pytestmark = [pytest.mark.usefixtures("local_stack"), pytest.mark.integration]


def logged_in(shop, user=ANNA):
    return Visit(shop, user).prove(user)


# --- Right ---------------------------------------------------------------------------------

def test_a_whole_visit(shop):
    """The way that docs/api/README.md describes: a new device, a code, a login, a withdrawal."""
    visit = Visit(shop).like_a_person()
    first = visit.answer("login")
    assert (first["decision"], first["reasons"], first["missing"], first["proofs"]) == ("challenge", ["unknown_device"], [], ["code", "passkey"])
    assert visit.prove().decision("login") == "allow"
    second = visit.log_in().like_a_person(seed=2).answer("withdraw", details={"amount": 250, "currency": "EUR"})
    assert (second["decision"], second["reasons"], second["missing"], second["proofs"], second["test"]) == ("allow", [], [], [], False)


def test_an_answer_names_its_record_and_when_it_ends(shop):
    answer = logged_in(shop).like_a_person().answer()
    assert set(answer) == {"decision", "reasons", "missing", "proofs", "sentence", "reference", "counts_until", "test"}
    [record] = shop.records()
    assert answer["reference"] == record["event_id"]
    left = (datetime.fromisoformat(answer["counts_until"]) - datetime.now(timezone.utc)).total_seconds()
    assert 290 < left <= 300


def test_a_block_says_when_it_ends(shop):
    robot = Visit(shop, ANNA).like_a_robot()
    first = robot.answer()
    assert (first["decision"], first["reasons"]) == ("block", ["robot_mouse"])
    left = (datetime.fromisoformat(first["counts_until"]) - datetime.now(timezone.utc)).total_seconds()
    assert 3500 < left <= 3600
    later = robot.answer()
    assert (later["decision"], later["reasons"]) == ("block", ["blocked_before"])
    assert word(robot.ask()) == (429, "still_blocked")
    assert robot.ask().headers["retry-after"] == "10"


def test_without_any_behaviour_something_is_missing(shop):
    shop.known(ANNA)
    answer = Visit(shop, ANNA).answer()
    assert (answer["decision"], answer["reasons"], answer["missing"]) == ("challenge", [], ["no_behaviour"])


def test_the_engine_says_itself_what_the_app_could_get_wrong(shop):
    """The start of the session, the second proof and the service are not taken from the question."""
    visit = Visit(shop, ANNA).like_a_person()
    visit.ask()
    visit.prove().ask()
    before, after = shop.records()
    assert [r["security_enforcement"]["mfa_status"] for r in (before, after)] == ["not_verified", "verified"]
    assert before["action_context"]["service"] == shop.name
    assert 0 <= before["actor"]["session_age_seconds"] < 10


def test_the_age_of_a_session_is_the_engines(shop):
    visit = Visit(shop, ANNA).like_a_person()
    key = f"{shop.name}:SESSION:{visit.id}"
    started = json.loads(state.repo.client.get(key))
    state.repo.client.set(key, json.dumps({**started, "started_ts": started["started_ts"] - 600_000}), keepttl=True)
    visit.ask()
    assert 600 <= shop.records()[-1]["actor"]["session_age_seconds"] < 620


def test_every_report_is_kept(shop):
    visit = Visit(shop)
    reference = visit.answer("login")["reference"]
    sent = [("login_failed", {}), ("proof_failed", {}), ("login_failed", {"user": None}), ("proof_passed", {"proof": "code", "reference": reference}),
            ("login_worked", {}), ("fraud_confirmed", {"reference": reference})]
    for outcome, more in sent:
        assert visit.report(outcome, **more).status_code == 204, outcome
    alone = {"report": "after-the-outage", "outcome": "went_on_without_answer", "user": ANNA, "action": "withdraw", "did": "held"}
    assert shop.post("/v1/outcomes", alone).status_code == 204  # there was no session: Sentinel was away
    kept = shop.owner.execute("SELECT outcome, user_id, reference, action, did FROM engine.outcomes WHERE app = %s ORDER BY id", (shop.name,)).fetchall()
    assert [k[0] for k in kept] == [outcome for outcome, _ in sent] + ["went_on_without_answer"]
    assert kept[2][1] is None and kept[3][2] == kept[5][2] == reference and kept[6][3:] == ("withdraw", "held")


def test_a_login_with_an_unknown_name_is_judged_like_a_new_device(shop):
    known, unknown = (Visit(shop).like_a_person().answer("login", user=user) for user in (ANNA, None))
    differs = ("reference", "counts_until")
    assert {k: v for k, v in known.items() if k not in differs} == {k: v for k, v in unknown.items() if k not in differs}


# --- Repeated ------------------------------------------------------------------------------

def test_the_same_question_gets_the_same_answer_and_counts_once(shop, monkeypatch):
    visit = Visit(shop, ANNA).like_a_person()
    question = visit.question()
    first = shop.post("/v1/decisions", question)
    visit.prove()  # what is known has changed, the answer hasn't
    at(280, monkeypatch)
    again = shop.post("/v1/decisions", question)
    assert first.json()["decision"] == "challenge" and again.json() == first.json()
    assert len(shop.records()) == 1


def test_a_question_number_can_not_be_used_for_something_else(shop):
    visit = logged_in(shop).like_a_person()
    question = visit.question(details={"amount": 5})
    assert shop.post("/v1/decisions", question).json()["decision"] == "allow"
    for other in ({"details": {"amount": 5000}}, {"action": "strict one"}, {"last_batch": 7}):
        assert word(shop.post("/v1/decisions", {**question, **other})) == (409, "question_used")


def test_two_sessions_may_count_their_questions_alike(shop):
    for _ in range(2):
        assert logged_in(shop).like_a_person().ask(question="1").json()["decision"] == "allow"


def test_a_report_counts_once(shop, monkeypatch):
    """A proof that is reported again an hour later must not give five new minutes."""
    visit = Visit(shop, ANNA).like_a_person()
    report = {"report": "r-1", "outcome": "proof_passed", "session": visit.id, "user": ANNA, "proof": "code"}
    assert shop.post("/v1/outcomes", report).status_code == 204
    proven_at = visit.state()["proven_at"]
    at(1200, monkeypatch)
    assert shop.post("/v1/outcomes", report).status_code == 204
    assert visit.state()["proven_at"] == proven_at
    assert len(shop.rows("outcomes")) == 1
    assert word(shop.post("/v1/outcomes", {**report, "proof": "passkey"})) == (409, "report_used")


def test_a_report_that_could_not_be_kept_is_sent_again(shop, monkeypatch):
    visit = Visit(shop, ANNA)
    report = {"report": "r-1", "outcome": "proof_passed", "session": visit.id, "user": ANNA, "proof": "code"}
    real = type(state.repo).save
    monkeypatch.setattr(type(state.repo), "save", away)
    assert word(shop.post("/v1/outcomes", report)) == (503, "not_kept")
    monkeypatch.setattr(type(state.repo), "save", real)
    assert visit.state()["proven_at"] == 0
    assert shop.post("/v1/outcomes", report).status_code == 204
    assert visit.state()["proven_at"] > 0


def away(*_, **__):
    from redis.exceptions import ConnectionError as RedisIsAway
    raise RedisIsAway("away")


# --- Wrong ---------------------------------------------------------------------------------

def test_another_users_or_devices_question_is_refused(shop):
    visit = logged_in(shop).like_a_person()
    assert word(visit.ask(user=BOB)) == (403, "other_user")
    question = visit.question()
    assert word(shop.post("/v1/decisions", changed(question, "client.device", "strangers"))) == (403, "other_device")
    del question["client"]["device"]
    assert word(shop.post("/v1/decisions", question)) == (403, "other_device")
    assert word(visit.report("proof_passed", BOB, proof="code")) == (403, "other_user")
    assert shop.records() == []


def test_a_session_that_never_was_or_belongs_to_another_app(shop, http, owner):
    visit = Visit(shop, ANNA)
    other = Shop(http, owner)
    for asked in (other.post("/v1/decisions", visit.question()), other.post(f"/v1/sessions/{visit.id}/behaviour", visit.batch()),
                  other.post("/v1/outcomes", {"report": "1", "outcome": "login_worked", "session": visit.id, "user": ANNA}),
                  shop.post("/v1/decisions", {**visit.question(), "session": "ses_nobody"})):
        assert word(asked) == (404, "no_session")


def test_a_blocked_session_takes_no_proof(shop):
    robot = Visit(shop, ANNA).like_a_robot()
    assert robot.decision() == "block"
    assert word(robot.report("proof_passed", proof="code")) == (409, "blocked")
    assert shop.rows("user_context") == []


@pytest.mark.parametrize("path", ["/v1/sessions", "/v1/sessions/ses_x/behaviour", "/v1/sessions/ses_x/sentence", "/v1/decisions", "/v1/outcomes"])
def test_what_every_address_refuses(shop, path):
    assert word(shop.post(path, {}, headers={})) == (401, "key_needed")
    assert word(shop.post(path, content=b"{")) == (422, "unreadable")
    assert word(shop.post(path, content=b"x" * 1_100_000)) == (413, "too_large")
    assert word(shop.http.get(path, headers={"Authorization": f"Bearer {shop.key}"})) == (405, "no_such_address")
    assert word(shop.post("/v1/nothing", {})) == (404, "no_such_address")
    for slashes in ("/", "//"):  # a redirect would send the key along, behind a proxy without TLS
        assert word(shop.post(path + slashes, {}, follow_redirects=False)) == (404, "no_such_address")
        assert word(shop.post(path + slashes, {}, headers={})) == (401, "key_needed")


SECRET = "what-was-typed-in-here"


def wrong_values(visit):
    """Every field with values it doesn't take. Each holds a text that must not come back."""
    behaviour, press = visit.batch(), {"press": 1, "kind": "letter", "down": 1.0, "up": 2.0}
    question = visit.question(details={"note": "x"})
    outcome = {"report": "1", "outcome": "proof_passed", "session": visit.id, "user": ANNA, "proof": "code"}
    went_on = {"report": "1", "outcome": "went_on_without_answer", "user": ANNA, "action": "withdraw", "did": "held"}
    point = {"kind": "move", "x": 1, "y": 1, "at": 1.0}
    path = f"/v1/sessions/{visit.id}/behaviour"
    yield "/v1/sessions", {"device": SECRET + NUL}
    yield "/v1/sessions", {"device": "d", "user": ""}
    for wrong in ({**press, "key": SECRET}, {**press, "kind": SECRET}, {**press, "up": 0.5}, {"press": 1}, {**press, "press": 0}, {**press, "down": -1}):
        yield path, {**behaviour, "keys": [wrong]}
    yield path, {**behaviour, "keys": [press] * 1001}
    yield path, {**behaviour, "pointer": [point] * 5001}
    for wrong in ({**point, "kind": SECRET}, {**point, "x": 10**9}, {**point, "at": SECRET}):
        yield path, {**behaviour, "pointer": [wrong]}
    for number in (0, 2**60, SECRET, None):
        yield path, {**behaviour, "number": number}
    for where, values in {"question": ("", LONG, SECRET + LONE), "user": ("", 5, SECRET + NUL), "role": (SECRET, "treasurer", "Customer"),
                          "client.address": (SECRET, "10.anything", "", "1.2.3.4, 5.6.7.8"), "client.browser": (LONG,), "last_batch": (-1, SECRET),
                          "details": (SECRET, {"note": SECRET + NUL}, {"n": 1e40})}.items():
        for value in values:
            yield "/v1/decisions", changed(question, where, value)
    yield "/v1/decisions", {**question, SECRET: 1}
    yield "/v1/decisions", {**question, "mfa_status": "verified"}
    yield "/v1/outcomes", {**outcome, "outcome": SECRET}
    yield "/v1/outcomes", {**outcome, "proof": "password"}
    yield "/v1/outcomes", {**outcome, "reference": SECRET}
    for lost in ("report", "outcome", "session", "user", "proof"):
        yield "/v1/outcomes", {k: v for k, v in outcome.items() if k != lost}
    yield "/v1/outcomes", {**outcome, "user": None}
    yield "/v1/outcomes", {**went_on, "did": SECRET}
    yield "/v1/outcomes", {**went_on, "proof": "code"}


def test_a_wrong_value_is_refused_and_not_repeated(shop, database, caplog):
    visit = Visit(shop, ANNA)
    before = stored(database)
    for path, body in wrong_values(visit):
        reply = shop.post(path, content=json.dumps(body).encode())
        assert word(reply) == (422, "bad_value"), (path, str(body)[:200], reply.text)
        assert SECRET not in reply.text and "xxxxx" not in reply.text
        assert reply.json()["error"]["where"], (path, str(body)[:200])
        assert all(re.fullmatch(r"[a-z_?]+(\.([a-z_?]+|\d+))*", place) for place in reply.json()["error"]["where"]), reply.text
    assert stored(database) == before
    assert SECRET not in caplog.text


@pytest.mark.parametrize("path", ["/v1/sessions", "/v1/decisions", "/v1/outcomes"])
@pytest.mark.parametrize("body", [b'{"details": ' + b"[" * 3000 + b"]" * 3000 + b"}", *BROKEN.values()], ids=["3,000 lists in each other", *BROKEN])
def test_a_broken_body_is_the_senders_mistake_not_ours(shop, database, path, body):
    """With 500 an app could take it for an outage, and somebody could cause that on purpose (review of PR 63)."""
    before = stored(database)
    reply = shop.post(path, content=body)
    assert word(reply) in ((422, "unreadable"), (422, "bad_value")), reply.text
    assert stored(database) == before


def test_an_unknown_action_is_refused_and_not_repeated(shop, database):
    visit = logged_in(shop)
    before = stored(database)
    for name in ("withdrawl", "Withdraw", "", "Login", SECRET):
        reply = visit.ask(name)
        assert word(reply)[0] == 422 and SECRET not in reply.text and "ithdraw" not in reply.text
        assert name == "" or word(reply)[1] == "unknown_action"
    report = {"report": "1", "outcome": "went_on_without_answer", "user": ANNA, "action": SECRET, "did": "held"}
    assert word(shop.post("/v1/outcomes", report)) == (422, "unknown_action")
    assert stored(database) == before


def test_an_app_without_settings_has_no_action(http, owner):
    assert word(Visit(Shop(http, owner, settings=None), ANNA).ask()) == (422, "unknown_action")


def test_too_many(shop, owner):
    visit = logged_in(shop).like_a_person()
    owner.execute("SELECT engine.set_limits(%s, 1, 1, 1)", (shop.name,))
    from tests.v1.helpers import read_keys_again
    read_keys_again()
    for one in (lambda: shop.post("/v1/sessions", {"device": "d"}), visit.send, visit.ask, lambda: visit.report("login_failed")):
        replies = [one() for _ in range(4)]  # 4 in at most 2 seconds, one a second allowed
        refused = [r for r in replies if r.status_code == 429]
        assert refused and all(word(r) == (429, "too_many") and r.headers["retry-after"] == "1" for r in refused)


def test_an_app_has_a_limit_for_proofs(shop, owner):
    """The same one as at the older address: each writes to Postgres."""
    from tests.v1.helpers import read_keys_again
    visit = Visit(shop, ANNA)
    owner.execute("SELECT engine.set_limits(%s, 100000, 100000, 1)", (shop.name,))
    read_keys_again()
    assert word([visit.report("proof_passed", proof="code") for _ in range(4)][-1]) == (429, "too_many")
    assert visit.report("login_failed").status_code == 204


def test_a_body_that_comes_too_slowly(shop, monkeypatch):
    import main
    from tests.test_apps import SlowBody
    monkeypatch.setattr(main, "BODY_SECONDS", 0.3)
    for key in (shop.key, shop.test_key):
        slow = SlowBody(SimpleNamespace(key=key, http=shop.http), b"{", path="/v1/decisions")
        assert slow.status == 408 and json.loads(slow.answer[1]["body"])["error"]["word"] == "too_slow"


def test_when_a_part_is_away_there_is_an_error_or_a_challenge(shop, monkeypatch):
    """Never an allow."""
    visit = logged_in(shop).like_a_person()
    assert visit.decision() == "allow"
    with monkeypatch.context() as broken:
        broken.setattr(type(state.repo), "get_session", away)
        answer = visit.answer()
        assert (answer["decision"], answer["reasons"], answer["missing"]) == ("challenge", [], ["sentinel_fault"])
    with monkeypatch.context() as broken:
        import psycopg
        def gone(*_, **__):
            raise psycopg.OperationalError("away")
        broken.setattr("persistence.database.Database.execute", gone)
        assert word(visit.ask()) == (503, "not_kept")


def test_an_error_inside_says_nothing_about_it(shop, monkeypatch):
    def broken(*_, **__):
        raise RuntimeError(SECRET)
    visit = logged_in(shop)
    monkeypatch.setattr(type(state.orchestrator), "evaluate", broken)
    reply = visit.ask()
    assert word(reply) == (500, "internal") and SECRET not in reply.text


@pytest.mark.parametrize("miles, reasons", [(3, ["unusual_mouse"]), (400, ["unusual_mouse", "fast_travel"])])
def test_only_what_mattered_is_a_reason(shop, monkeypatch, miles, reasons):
    """Who walked a little since yesterday isn't told to be a fast traveller."""
    from core.processors.context import NavigatorContextProcessor
    from tests.v1.test_settings import with_risk
    monkeypatch.setattr(NavigatorContextProcessor, "_calc_geo_velocity", lambda *_: miles)
    shop.known(ANNA)
    assert with_risk(Visit(shop, ANNA), 0.55).answer()["reasons"] == reasons
    assert Visit(shop, ANNA).like_a_person().answer()["reasons"] == ([] if miles == 3 else ["fast_travel"])


# --- One decision path ---------------------------------------------------------------------

def test_both_ways_of_asking_write_the_same_record(shop):
    """The same person with the same behaviour: /v1 only translates. So a quiet record is cleared as before (D-072), and nothing is judged twice."""
    from tests.test_bad_input import moves, typing
    from tests.v1.helpers import BROWSER, keys_of, pointer_of
    keys, mouse = typing(145), moves()
    for user in (ANNA, BOB):
        shop.known(user)
    new = Visit(shop, ANNA)
    assert new.send(keys_of(keys), pointer_of(mouse)).status_code == 204
    assert new.decision() == "allow"

    old = shop.post("/sessions", {"user_id": BOB, "device_id": "laptop"}).json()["session_id"]
    for kind, events in (("keyboard", keys), ("mouse", mouse)):
        assert shop.post(f"/stream/{kind}", {"session_id": old, "user_id": BOB, "batch_id": 1, "events": events}).status_code == 204
    import time
    body = {"session_id": old, "role": "customer", "mfa_status": "not_verified", "session_start_time": time.time() * 1000, "eval_id": "e",
            "client_fingerprint": {"device_id": "laptop"},
            "request_context": {"ip_address": "192.168.1.100", "user_agent": BROWSER, "endpoint": "/", "method": "POST", "user_id": BOB},
            "business_context": {"service": shop.name, "action_type": "withdraw", "resource_target": "withdraw"}}
    assert shop.post("/evaluate", body).json()["decision"] == "ALLOW"
    first, second = shop.records()
    for record in (first, second):
        for once in ("event_id", "correlation_id", "timestamp"):
            del record[once]
        del record["actor"]["session_id"], record["actor"]["user_id"]
    assert first == second
    assert first["sentinel_analysis"]["anomaly_vectors"] == [] and first["sentinel_analysis"]["risk_score"] < 0.5
