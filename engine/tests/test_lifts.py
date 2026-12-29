"""
A person lifts a block, and the session goes on (issue 54: FR-016, US5.2, US5.4, D-086, P-092).

A block that is only ignored comes back at the next question, because what led to it stays in the session. Everything goes through the
real API, Redis and Postgres, and through the function that the dashboard calls. The typing and the mouse events are made up.
"""

import json
import secrets
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import psycopg
import pytest
from fastapi.testclient import TestClient

from main import app, state
from persistence import audit_logger
from persistence.database import Database
from persistence.session_repository import SessionBusy
from tests.test_app_keys import KEY, batch
from tests.test_bad_input import changed, empty_redis, moves, new_id, typing  # noqa: F401 (empty_redis runs by itself)
from tests.test_blocks import App, blocks, known, line, records
from tests.test_part_down import HOW, PARTS, both, failing, forget_failures, no_rate_limit, nobody_waits, one_after_another, query, slow  # noqa: F401 (two run by themselves)
from tests.test_proof import learned, prove
from tests.v1.helpers import ANNA, BOB, Visit, at, pointer_of
from tests.v1.test_full_allow import WEAK, lose_answers, only_downs

pytestmark = [pytest.mark.usefixtures("local_stack"), pytest.mark.integration]


@pytest.fixture(scope="module")
def client():
    with TestClient(app, raise_server_exceptions=False, headers=KEY) as client:
        yield client


@pytest.fixture
def owner(database):
    with psycopg.connect(database["owner"], autocommit=True) as conn:
        yield conn


@pytest.fixture
def lift(database, owner):
    """What the dashboard does for an admin who is logged in. Gives the function's answer."""
    login = secrets.token_hex(16)
    owner.execute("WITH person AS (INSERT INTO dashboard.users (email, role) VALUES (%s, 'admin') RETURNING id) INSERT INTO dashboard.sessions "
                  "(user_id, token, expires_at) SELECT id, %s, now() + interval '1 hour' FROM person", (f"{new_id('admin')}@example.com", login))

    def lift(event):
        with psycopg.connect(database["dashboard"], autocommit=True) as conn:
            return conn.execute("SELECT dashboard.lift_block(%s, %s, 'It was the owner')", (login, event)).fetchone()[0]
    return lift


def robot_mouse(session):
    session.send("mouse", line())
    return session.question(eval_id=new_id("eval"))


def strikes(session):
    session.send("mouse", moves())
    for _ in range(6):
        session.send("mouse", moves(), skip=14)
    return session.question(eval_id=new_id("eval"))


def forbidden_action(session):
    return changed(changed(session.question(eval_id=new_id("eval")), "role", "intern"), "business_context.resource_target", "prod-db")


REASONS = pytest.mark.parametrize("cause", [robot_mouse, strikes, forbidden_action])


def blocked(client, owner, cause=robot_mouse, user=None, device="laptop"):
    """A session that behaved like a person, and was then blocked. Gives it with its block's record and the question."""
    user = user or new_id("owner")
    session = App(client, user, device).like_a_person()
    body = cause(session)
    assert session.decision(body) == "BLOCK"
    [(event, reason)] = [(b[4], b[2]) for b in blocks(owner, user) if b[0] == session.id][-1:]
    assert reason == cause.__name__
    return session, event, body


def ask_anew(session):
    return session.ask(session.question(eval_id=new_id("eval"))).json()


# --- The session goes on, whatever the reason was -----------------------------------------

@REASONS
def test_after_a_lift_the_next_question_is_judged_normally(client, owner, lift, cause):
    user = new_id("owner")
    known(user)
    session, event, _ = blocked(client, owner, cause, user)
    assert ask_anew(session)["mode"] == "BANNED"
    assert lift(event) == "lifted"
    for _ in range(3):
        answer = ask_anew(session)
        assert (answer["decision"], answer["mode"], answer["ban_expires_in_seconds"]) == ("ALLOW", "NORMAL", None)
    assert session.strikes() == 0 and len(blocks(owner, user)) == 1
    assert session.like_a_person(seed=2).decision() == "ALLOW"


@REASONS
def test_after_a_lift_the_device_is_no_longer_strict_because_of_it(client, owner, lift, cause):
    """Neither for a new session, nor for one that started during the block: that one took the strictness over when it started."""
    user = new_id("owner")
    known(user)
    _, event, _ = blocked(client, owner, cause, user)
    during = App(client, user).like_a_person()
    assert during.decision() == "CHALLENGE"
    assert lift(event) == "lifted"
    assert during.decision() == "ALLOW"
    assert App(client, user).like_a_person().decision() == "ALLOW"


@REASONS
def test_on_an_unknown_device_a_lift_is_no_proof(client, owner, lift, cause):
    """The user types one new code, as on every new device. A robot's line from before the lift no longer stands against it."""
    session, event, _ = blocked(client, owner, cause)
    assert prove(session).status_code == 409
    assert lift(event) == "lifted"
    assert ask_anew(session)["decision"] == "CHALLENGE"
    signs = "SELECT payload #> '{sentinel_analysis,anomaly_vectors}' FROM engine.audit_logs WHERE payload #>> '{actor,user_id}' = %s ORDER BY id DESC LIMIT 1"
    assert owner.execute(signs, (session.user,)).fetchone() == (["unknown_device"],)
    assert prove(session).status_code == 204
    assert ask_anew(session)["decision"] == "ALLOW"


def test_a_code_right_after_the_lift_counts(client, owner, lift):
    """No question in between, so the proof is the first thing that notices the lift."""
    session, event, _ = blocked(client, owner)
    assert lift(event) == "lifted"
    assert prove(session).status_code == 204
    assert ask_anew(session)["decision"] == "ALLOW"


def test_the_block_is_not_given_again_to_the_same_question(client, owner, lift):
    """The app waits and asks again with the same number. For a minute the engine keeps its answer, and that was a BLOCK."""
    user = new_id("owner")
    known(user)
    session, event, body = blocked(client, owner, user=user)
    assert session.decision(body) == "BLOCK"
    lift(event)
    assert session.decision(body) == "ALLOW"
    assert session.decision(body) == "ALLOW" and len(records(owner, user)) == 2  # the new answer is kept again


def test_an_answer_from_before_the_lift_is_not_given_again(client, owner, lift):
    """An ALLOW from before the block says as little about now as the BLOCK does. After it was judged anew, it is kept as always."""
    user = new_id("owner")
    known(user)
    session = App(client, user).like_a_person()
    allowed = session.question(eval_id=new_id("eval"))
    assert session.decision(allowed) == "ALLOW"
    assert session.decision(robot_mouse(session)) == "BLOCK"
    lift(blocks(owner, user)[-1][4])
    count = len(records(owner, user))
    assert [session.decision(allowed) for _ in range(3)] == ["ALLOW"] * 3
    assert len(records(owner, user)) == count + 1


def test_what_was_typed_before_the_lift_is_never_learned(client, owner, lift):
    user = new_id("owner")
    known(user)
    session, event, _ = blocked(client, owner, user=user)
    lift(event)
    before = learned(user)
    assert ask_anew(session)["decision"] == "ALLOW"
    assert learned(user) == before
    session.like_a_person(seed=2)
    assert ask_anew(session)["decision"] == "ALLOW"
    assert learned(user) != before


def test_what_came_during_the_block_is_from_before_the_lift(client, owner, lift):
    user = new_id("owner")
    known(user)
    session, event, _ = blocked(client, owner, forbidden_action, user)
    session.send("mouse", line())
    for _ in range(6):
        session.send("keyboard", typing(3), skip=14)
    lift(event)
    assert ask_anew(session)["decision"] == "ALLOW"
    assert App(client, user).like_a_person().decision() == "ALLOW"


# --- What a lift must not do ----------------------------------------------------------------

def test_a_forbidden_action_stays_forbidden(client, owner, lift):
    """A lift frees the session, not the action."""
    user = new_id("owner")
    known(user)
    session, event, _ = blocked(client, owner, forbidden_action, user)
    lift(event)
    assert ask_anew(session)["decision"] == "ALLOW"
    assert session.decision(forbidden_action(session)) == "BLOCK"
    assert ask_anew(session)["mode"] == "BANNED"
    assert [b[2] for b in blocks(owner, user)] == ["forbidden_action"] * 2


@pytest.mark.parametrize("asked_first", [True, False])
def test_a_robot_right_after_the_lift_is_blocked_again(client, owner, lift, asked_first):
    """Its new line comes before any question noticed the lift: it must not be forgotten together with the old one."""
    user = new_id("owner")
    known(user)
    session, first, _ = blocked(client, owner, user=user)
    lift(first)
    if asked_first:
        assert ask_anew(session)["decision"] == "ALLOW"
    assert session.decision(robot_mouse(session)) == "BLOCK"
    assert ask_anew(session)["mode"] == "BANNED"
    assert App(client, user).like_a_person().decision() == "CHALLENGE"  # strict again, for the new block
    second = blocks(owner, user)[-1][4]
    assert second != first and lift(second) == "lifted"
    assert ask_anew(session)["decision"] == "ALLOW"
    assert App(client, user).like_a_person().decision() == "ALLOW"


def test_another_block_on_the_device_still_counts(client, owner, lift):
    user = new_id("owner")
    known(user)
    session, event, _ = blocked(client, owner, user=user)
    other, others_event, _ = blocked(client, owner, user=user)
    lift(event)
    assert ask_anew(session)["decision"] == "CHALLENGE"  # free, but the device is strict because of the other one
    assert ask_anew(other)["mode"] == "BANNED"
    assert App(client, user).like_a_person().decision() == "CHALLENGE"
    lift(others_event)
    assert App(client, user).like_a_person().decision() == "ALLOW"


def test_strikes_of_another_session_still_count(client, owner, lift):
    """They make the device strict for some seconds without any block, so no lift can end that."""
    user = new_id("owner")
    known(user)
    _, event, _ = blocked(client, owner, user=user)
    gaps = App(client, user).send("mouse", moves())
    for _ in range(4):
        gaps.send("mouse", moves(), skip=14)
    lift(event)
    after = App(client, user).like_a_person()
    assert after.decision() == "CHALLENGE"
    state.repo.client.delete(*state.repo.client.scan_iter("first:STRICT:*"))
    assert App(client, user).like_a_person().decision() == "ALLOW"


def test_only_the_newest_twenty_strikes_of_a_device_are_kept_apart(client):
    """Else somebody who starts session after session makes one name in Redis longer and longer."""
    user = new_id("owner")
    for _ in range(25):
        App(client, user).send("mouse", moves()).send("mouse", moves(), skip=14)
    [name] = state.repo.client.scan_iter("first:STRICT:*")
    assert len(json.loads(state.repo.client.get(name))) == 20
    assert state.repo.get_session(App(client, user).id).strict_until > 0


def test_the_records_stay_as_they_were(client, owner, lift):
    session, event, _ = blocked(client, owner)
    everything = "SELECT to_jsonb(l)::text FROM engine.audit_logs l WHERE payload #>> '{actor,user_id}' = %s ORDER BY id"
    before = owner.execute(everything, (session.user,)).fetchall()
    kept = owner.execute("SELECT to_jsonb(b) - 'lifted_at' FROM engine.blocks b WHERE event_id = %s", (event,)).fetchone()
    lift(event)
    ask_anew(session)
    assert owner.execute(everything, (session.user,)).fetchall()[:len(before)] == before
    assert owner.execute("SELECT to_jsonb(b) - 'lifted_at' FROM engine.blocks b WHERE event_id = %s", (event,)).fetchone() == kept


# --- At the same moment ------------------------------------------------------------------------

def test_a_lift_while_a_try_is_answered(client, owner, lift, monkeypatch):
    user = new_id("owner")
    known(user)
    session, event, _ = blocked(client, owner, user=user)
    begun = slow(monkeypatch, state.audit_logger, "find_blocks")
    answer, lifted = both(lambda: session.ask(session.question(eval_id=new_id("eval"))), lambda: lift(event), begun)
    assert (answer.json()["mode"], lifted) == ("BANNED", "lifted")  # it was read before
    assert ask_anew(session)["decision"] == "ALLOW"


def test_a_lift_before_the_blocks_own_answer_is_given(client, owner, lift, monkeypatch):
    """The block is saved, a person sees it at once, and only then the engine keeps its answer for the same question."""
    user = new_id("owner")
    known(user)
    session = App(client, user)
    body, keep = robot_mouse(session), state.repo.keep_answer

    def lift_first(*args, **kwargs):
        assert lift(blocks(owner, user)[-1][4]) == "lifted"
        keep(*args, **kwargs)
    with monkeypatch.context() as at_once:
        at_once.setattr(state.repo, "keep_answer", lift_first)
        assert session.decision(body) == "BLOCK"
    assert session.decision(body) == "ALLOW"


def test_a_batch_under_way_during_the_lift_brings_nothing_back(client, owner, lift, monkeypatch):
    """It read the old mouse before the lift, and writes it back after it."""
    user = new_id("owner")
    known(user)
    session, event, _ = blocked(client, owner, user=user)
    begun = slow(monkeypatch, state.repo, "get_mouse_state")
    both(lambda: session.send("mouse", moves()), lambda: lift(event), begun)
    assert state.repo.get_mouse_state(session.id).last_score == 1.0  # it did
    assert ask_anew(session)["decision"] == "ALLOW"


def test_two_people_lift_the_same_block_at_once(client, owner, lift):
    _, event, _ = blocked(client, owner)
    ready = threading.Barrier(5)

    def at_once(_):
        ready.wait()
        return lift(event)
    with ThreadPoolExecutor() as pool:
        assert sorted(pool.map(at_once, range(5))) == ["lifted"] + ["lifted_before"] * 4
    assert owner.execute("SELECT count(*) FROM dashboard.lifts WHERE event_id = %s", (event,)).fetchone() == (1,)


@pytest.mark.parametrize("hours, answer", [(2, "lifted"), (25, "over")])
def test_a_lift_after_the_block_has_ended(client, owner, lift, hours, answer):
    """For 24 hours it still makes the device strict, so a lift has a use. After that it has none, and says so."""
    user = new_id("owner")
    known(user)
    _, event, _ = blocked(client, owner, user=user)
    owner.execute("UPDATE engine.blocks SET created_at = created_at - make_interval(hours => %s), ends_at = ends_at - make_interval(hours => %s) "
                  "WHERE event_id = %s", (hours, hours, event))
    state.repo.client.flushdb()  # everything there ended long ago
    assert App(client, user).like_a_person().decision() == ("CHALLENGE" if hours < 24 else "ALLOW")
    assert lift(event) == answer
    assert App(client, user).like_a_person().decision() == "ALLOW"


# --- When a part is away ---------------------------------------------------------------------------

@pytest.mark.parametrize("how", HOW.values(), ids=HOW)
@PARTS
def test_the_question_after_a_lift_while_a_part_fails_at_any_moment(client, owner, lift, part, how):
    def prepare():
        user = new_id("owner")
        known(user)
        session, event, _ = blocked(client, owner, user=user)
        assert lift(event) == "lifted"
        return session

    def check(session, reply, when):
        assert reply.status_code == 503 or reply.json()["decision"] in ("ALLOW", "CHALLENGE"), when
        state.repo.client.delete(f"first:LOCK:{session.id}")
        assert ask_anew(session)["decision"] == "ALLOW", when

    one_after_another(part, how, prepare, lambda session: session.ask(session.question(eval_id=new_id("eval"))), check)


@pytest.mark.parametrize("kind, events", [("mouse", line), ("keyboard", lambda: typing(20))])
def test_a_batch_of_a_blocked_session_is_not_accepted_without_knowing_the_block(client, owner, kind, events):
    """Else it would be forgotten with what came before the lift. The app sends it again."""
    session, _, _ = blocked(client, owner)
    session.batches[kind] += 1
    body = batch(session.id, session.user, events(), session.batches[kind])
    with failing("postgres", at=1, on=True, only=query(audit_logger.SELECT_BLOCK)[1]) as count:
        assert client.post(f"/stream/{kind}", json=body).status_code == 503
    assert count.failed and client.post(f"/stream/{kind}", json=body).status_code == 204


def test_a_session_that_is_not_blocked_asks_for_no_block_at_each_batch(client):
    session = App(client, new_id("user"))
    with failing("postgres", at=1, on=True, only=query(audit_logger.SELECT_BLOCK)[1]) as count:
        session.like_a_person()
    assert count.calls == 0


# --- At /v1, and in two apps -------------------------------------------------------------------------

def test_a_block_before_the_login_can_be_lifted(shop, lift):
    shop.known(ANNA)
    visit = Visit(shop).like_a_person().like_a_robot()
    question = visit.question("login")
    assert shop.post("/v1/decisions", question).json()["decision"] == "block"
    [(event,)] = shop.rows("blocks", "event_id")
    assert lift(event) == "lifted"
    assert shop.post("/v1/decisions", question).json()["decision"] == "allow"  # /v1 keeps an answer for 5 minutes, but not this one
    visit.log_in()
    assert visit.answer()["missing"] == ["no_behaviour"]  # as after every login: nothing came since
    visit.send(pointer=pointer_of(moves()))
    assert visit.decision() == "allow"


def test_a_login_right_after_the_lift(shop, lift):
    """The report of the login is the first thing that notices the lift."""
    shop.known(BOB)
    visit = Visit(shop).like_a_robot()
    assert visit.decision("login", user=BOB) == "block"
    lift(shop.rows("blocks", "event_id")[0][0])
    visit.log_in(BOB).send(pointer=pointer_of(moves()))
    assert visit.decision(user=BOB) == "allow"


def test_a_device_that_was_strict_for_a_login_is_free_after_the_lift(shop, lift):
    """Before its login a session has no user, so the question looks up whose strikes count on this device."""
    shop.known(ANNA)
    robot = Visit(shop, ANNA).like_a_robot()
    assert robot.decision() == "block"
    login = Visit(shop).like_a_person()
    assert login.decision("login") == "challenge"
    lift(shop.rows("blocks", "event_id")[0][0])
    assert login.decision("login") == "allow"

def test_a_robot_right_after_the_lift_is_blocked_again_at_v1(shop, lift):
    shop.known(ANNA)
    visit = Visit(shop, ANNA).like_a_robot()
    assert visit.decision() == "block"
    lift(shop.rows("blocks", "event_id")[0][0])
    assert visit.like_a_robot().decision() == "block"


@pytest.mark.parametrize("has_a_user", [False, True])
def test_typing_that_could_not_be_read_is_forgotten_too(shop, lift, has_a_user):
    """An email code gives the session its user and drops the typing, but leaves the sign. A lift takes the sign as well."""
    shop.use(WEAK)
    shop.known(ANNA)
    visit = Visit(shop)
    only_downs(shop, visit)
    if has_a_user:
        visit.prove(proof="email").user = ANNA  # from now on a batch has to name them
    assert visit.answer("login")["missing"] == ["unreadable_typing"]
    assert visit.like_a_robot().decision("login") == "block"
    lift(shop.rows("blocks", "event_id")[0][0])
    answer = visit.answer("login")
    assert (answer["decision"], answer["missing"]) == ("allow", [])


def lost_then_blocked_then_lifted(shop, lift, monkeypatch, visit, kept, **report):
    body = {"report": "r-1", "session": visit.id, "user": ANNA, **report}
    with monkeypatch.context() as broken:
        lose_answers(broken, kept)
        assert shop.post("/v1/outcomes", body).status_code == 503
    assert visit.like_a_robot().decision("withdraw" if visit.user else "login") == "block"
    assert shop.post("/v1/outcomes", body).status_code == 409
    assert visit.state()["proofs"] == {}
    lift(shop.rows("blocks", "event_id")[0][0])
    return body


@pytest.mark.parametrize("kept", [True, False], ids=["Postgres has it", "Postgres never had it"])
@pytest.mark.parametrize("proof", ["code", "email"])
def test_a_proof_from_before_the_lift_that_is_sent_again_stays_ended(shop, lift, monkeypatch, proof, kept):
    """The engine took the proof back because Postgres gave no answer. Sent again after the lift, it is still the old one (D-086)."""
    shop.use(WEAK)
    visit = Visit(shop, device="new phone").like_a_person().log_in()
    body = lost_then_blocked_then_lifted(shop, lift, monkeypatch, visit, kept, outcome="proof_passed", proof=proof)
    for _ in range(2):
        assert shop.post("/v1/outcomes", body).status_code == 204
        assert (visit.state()["proven_at"], visit.state()["proofs"]) == (0.0, {})
    assert len(shop.rows("outcomes")) == 2  # the login and this one: what happened stays in the record
    if not kept:
        assert visit.send(pointer=pointer_of(moves())).status_code == 204
        assert visit.decision() == "challenge"
    visit.prove(proof=proof)  # a new one counts
    assert list(visit.state()["proofs"]) == [proof]


@pytest.mark.parametrize("kept", [True, False], ids=["Postgres has it", "Postgres never had it"])
def test_a_login_from_before_the_lift_that_is_sent_again_is_still_a_login(shop, lift, monkeypatch, kept):
    """A lift ends proofs, not logins. The login proves nothing: the unknown device is asked for a code."""
    visit = Visit(shop, device="new phone")
    body = lost_then_blocked_then_lifted(shop, lift, monkeypatch, visit, kept, outcome="login_worked")
    assert shop.post("/v1/outcomes", body).status_code == 204
    after = visit.state()
    assert (after["user_id"], after["logged_in"], after["proven_at"], after["proofs"]) == (ANNA, True, 0.0, {})
    visit.user = ANNA
    assert visit.send(pointer=pointer_of(moves())).status_code == 204
    assert visit.decision() == "challenge"


def fail_at_call(monkeypatch, number):
    """Postgres goes away at this call of the request."""
    execute, calls = Database.execute, iter(range(1, 100))

    def away(self, sql, params):
        if next(calls) >= number:
            raise psycopg.OperationalError("Postgres is away")
        return execute(self, sql, params)
    monkeypatch.setattr(Database, "execute", away)


def busy(monkeypatch, _):
    def locked(*_):
        raise SessionBusy("Another request of this session takes too long")
    monkeypatch.setattr(state.repo, "locked", locked)


FAILS_EARLY = pytest.mark.parametrize("how, number", [*((fail_at_call, n) for n in range(1, 5)), (busy, 0)],  # a proof makes 4 calls since issue 55
                                      ids=[*(f"Postgres call {n}" for n in range(1, 5)), "the session is busy"])


def blocked_and_lifted(shop, visit, lift, first=lambda: None):
    assert visit.like_a_robot().decision() == "block"
    first()
    [event] = [e for e, session in shop.rows("blocks", "event_id, session_id") if session == visit.id]
    assert lift(event) == "lifted"


@FAILS_EARLY
def test_a_proof_whose_first_report_failed_anywhere_stays_ended_after_a_lift(shop, lift, monkeypatch, how, number):
    visit = Visit(shop, device="new phone").like_a_person().log_in()
    body = {"report": "r-1", "outcome": "proof_passed", "proof": "code", "session": visit.id, "user": ANNA}
    with monkeypatch.context() as broken:
        how(broken, number)
        assert shop.post("/v1/outcomes", body).status_code == 503
    blocked_and_lifted(shop, visit, lift)
    assert shop.post("/v1/outcomes", body).status_code == 204
    assert (visit.state()["proven_at"], visit.state()["proofs"]) == (0.0, {})
    assert visit.send(pointer=pointer_of(moves())).status_code == 204
    assert visit.decision() == "challenge"


def test_a_proof_reported_during_the_block_stays_ended_after_the_lift(shop, lift):
    visit = Visit(shop, device="new phone").like_a_person().log_in()
    body = {"report": "r-1", "outcome": "proof_passed", "proof": "code", "session": visit.id, "user": ANNA}

    def during():
        assert shop.post("/v1/outcomes", body).status_code == 409
    blocked_and_lifted(shop, visit, lift, during)
    assert shop.post("/v1/outcomes", body).status_code == 204
    assert (visit.state()["proven_at"], visit.state()["proofs"]) == (0.0, {})
    visit.prove()  # typed after the lift
    assert list(visit.state()["proofs"]) == ["code"]


def test_a_new_proof_can_be_the_first_thing_after_a_lift(shop, lift):
    visit = Visit(shop, device="new phone").like_a_person().log_in()
    blocked_and_lifted(shop, visit, lift)
    visit.prove().send(pointer=pointer_of(moves()))
    assert visit.decision() == "allow"


@FAILS_EARLY
@pytest.mark.parametrize("lifted", [True, False], ids=["after a lift", "without one"])
def test_a_proof_that_counted_is_not_renewed_by_a_repeat_that_fails(shop, lift, monkeypatch, lifted, how, number):
    """The repeat isn't its first try, so what is noted then must not bring the proof once more."""
    visit = Visit(shop, device="new phone").like_a_person().log_in()
    body = {"report": "r-1", "outcome": "proof_passed", "proof": "code", "session": visit.id, "user": ANNA}
    assert shop.post("/v1/outcomes", body).status_code == 204
    if lifted:
        blocked_and_lifted(shop, visit, lift)
        visit.send(pointer=pointer_of(moves()))  # the lift is noticed here
    before = visit.state()["proofs"]
    assert bool(before) != lifted
    at(400, monkeypatch)
    with monkeypatch.context() as broken:
        how(broken, number)
        assert shop.post("/v1/outcomes", body).status_code == (503 if number < 2 else 204)
    assert shop.post("/v1/outcomes", body).status_code == 204
    assert visit.state()["proofs"] == before


@FAILS_EARLY
def test_a_proof_whose_first_report_failed_anywhere_is_as_old_as_that_try(shop, monkeypatch, how, number):
    visit = Visit(shop, device="new phone").like_a_person().log_in()
    body = {"report": "r-1", "outcome": "proof_passed", "proof": "code", "session": visit.id, "user": ANNA}
    with monkeypatch.context() as broken:
        how(broken, number)
        assert shop.post("/v1/outcomes", body).status_code == 503
    first_try = time.time() * 1000.0
    at(400, monkeypatch)
    assert shop.post("/v1/outcomes", body).status_code == 204
    assert 0 < visit.state()["proven_at"] <= first_try


def robots_line(visit):
    visit.like_a_robot()


def skipped_batches(visit):
    for _ in range(6):
        assert visit.send(pointer=pointer_of(moves()), number=visit.number + 14).status_code == 204


@pytest.mark.parametrize("sign", [robots_line, skipped_batches])
def test_what_comes_after_a_late_lift_counts(shop, lift, monkeypatch, sign):
    """The block's hour was over and a question was answered since, so the last answer is no BLOCK any more."""
    shop.known(ANNA)
    visit = Visit(shop, ANNA)
    skipped_batches(visit)
    assert visit.decision() == "block"
    at(3700, monkeypatch)
    assert visit.decision() != "block"  # its strikes have faded
    lift(shop.rows("blocks", "event_id")[0][0])
    sign(visit)
    assert visit.decision() == "block"


# --- Every way a report can end, then a block, a lift and the same report again: the table in D-099 ---

def proof_of(visit, report="r-1"):
    return {"report": report, "outcome": "proof_passed", "proof": "code", "session": visit.id, "user": ANNA}


def stays_ended(shop, visit, body, when=""):
    assert shop.post("/v1/outcomes", body).status_code == 204, when
    assert (visit.state()["proven_at"], visit.state()["proofs"]) == (0.0, {}), when


@pytest.mark.parametrize("how", HOW.values(), ids=HOW)
@PARTS
def test_a_proof_stays_ended_wherever_its_first_report_failed(shop, lift, part, how):
    """Each call of the report to Redis and to Postgres fails in turn. Only one that never reached Redis can't be known."""
    unknown = []

    def prepare():
        return Visit(shop, device=new_id("phone")).like_a_person().log_in()

    def check(visit, reply, when):
        forget_failures()
        assert reply.status_code in (204, 503), when
        noted = visit.notes()
        for lock in state.repo.client.scan_iter(f"*LOCK*{visit.id}*"):
            state.repo.client.delete(lock)  # one that Redis couldn't end ends by itself, after some seconds
        blocked_and_lifted(shop, visit, lift)
        body = proof_of(visit, visit.id[-20:])
        assert shop.post("/v1/outcomes", body).status_code == 204, when
        if visit.state()["proofs"]:
            assert not noted and reply.status_code == 503, when
            unknown.append(when)
        else:
            assert visit.state()["proven_at"] == 0.0, when
    one_after_another(part, how, prepare, lambda visit: shop.post("/v1/outcomes", proof_of(visit, visit.id[-20:])), check)
    assert part == "redis" or not unknown
    assert len(unknown) <= 3, unknown  # reading the session, reading the notes, writing this one


def test_the_note_lasts_as_long_as_the_session(shop, lift):
    """A block can be lifted for 24 hours, and batches keep the session that long. When it ends, nothing can count in it any more."""
    visit = Visit(shop, device="new phone").like_a_person().log_in()

    def during():
        assert shop.post("/v1/outcomes", proof_of(visit)).status_code == 409
        for key in state.repo.client.scan_iter(f"*{visit.id}*"):
            state.repo.client.expire(key, 60)  # 29 minutes later
        assert visit.send(pointer=pointer_of(moves())).status_code == 204
        lasts = {key.split(":")[1]: state.repo.client.ttl(key) for key in state.repo.client.scan_iter(f"*{visit.id}*")}
        assert lasts["FIRST_TRIES"] >= lasts["SESSION"] > 1700
    blocked_and_lifted(shop, visit, lift, during)
    stays_ended(shop, visit, proof_of(visit))


@pytest.mark.parametrize("limit", ["app_may_report", "app_may_prove"])
def test_a_proof_refused_for_the_apps_limit_stays_ended_after_a_lift(shop, lift, monkeypatch, limit):
    """A stranger can cause that on purpose, with many wrong logins at once."""
    visit = Visit(shop, device="new phone").like_a_person().log_in()
    with monkeypatch.context() as full:
        full.setattr(state.repo, limit, lambda: False)
        assert shop.post("/v1/outcomes", proof_of(visit)).status_code == 429
    blocked_and_lifted(shop, visit, lift)
    stays_ended(shop, visit, proof_of(visit))


def test_no_more_than_20_notes_and_those_without_one_stay_ended_too(shop, lift, monkeypatch):
    visit = Visit(shop, device="new phone").like_a_person().log_in()
    with monkeypatch.context() as full:
        full.setattr(state.repo, "app_may_report", lambda: False)
        for n in range(30):
            assert shop.post("/v1/outcomes", proof_of(visit, f"r-{n}")).status_code == 429
    assert len(visit.notes()) == 21  # and one that says that there was no room
    blocked_and_lifted(shop, visit, lift)
    stays_ended(shop, visit, proof_of(visit, "r-2"))
    stays_ended(shop, visit, proof_of(visit, "r-29"))


def test_a_report_that_is_settled_leaves_no_note(shop, lift):
    visit = Visit(shop, device="new phone").like_a_person().log_in().prove()
    assert not visit.notes()
    assert shop.post("/v1/outcomes", proof_of(visit)).status_code == 204
    assert shop.post("/v1/outcomes", proof_of(visit)).status_code == 204  # again
    assert not visit.notes()

    def during():
        assert shop.post("/v1/outcomes", proof_of(visit, "r-2")).status_code == 409
    blocked_and_lifted(shop, visit, lift, during)
    assert len(visit.notes()) == 1
    stays_ended(shop, visit, proof_of(visit, "r-2"))
    assert not visit.notes()


def test_a_session_blocked_before_the_update_knows_it(shop, lift):
    """It has no `was_blocked`. Its last answer says it, too."""
    shop.known(ANNA)
    visit = Visit(shop, ANNA)

    def before_the_update():
        old = visit.state()
        del old["was_blocked"]
        state.repo.client.set(f"{shop.name}:SESSION:{visit.id}", json.dumps(old), keepttl=True)
    blocked_and_lifted(shop, visit, lift, before_the_update)
    assert visit.like_a_robot().decision() == "block"


@pytest.mark.parametrize("outcome", [{"outcome": "login_worked"}, {"outcome": "proof_passed", "proof": "code"}], ids=["login", "proof"])
def test_a_repeat_that_crosses_a_report_whose_answer_gets_lost_brings_the_change(shop, monkeypatch, outcome):
    """Postgres has the first copy, but the engine never hears so. The second one comes in that moment and waits for the lock."""
    visit = Visit(shop, device="new phone").like_a_person()
    body = {"report": "r-1", "session": visit.id, "user": ANNA, **outcome}
    execute, note = Database.execute, state.repo.note_first_try
    crossing, second_noted, second = threading.Event(), threading.Event(), []

    def note_and_tell(*args):
        noted = note(*args)
        if crossing.is_set():
            second_noted.set()
        return noted

    def lost_once(self, sql, params):
        rows = execute(self, sql, params)
        if "engine.outcomes" in sql and "INSERT" in sql and not crossing.is_set():
            crossing.set()
            second.append(pool.submit(shop.post, "/v1/outcomes", body))
            assert second_noted.wait(0.8)
            raise psycopg.OperationalError("the connection was lost")
        return rows
    with ThreadPoolExecutor(1) as pool, monkeypatch.context() as broken:
        broken.setattr(Database, "execute", lost_once)
        broken.setattr(state.repo, "note_first_try", note_and_tell)
        assert shop.post("/v1/outcomes", body).status_code == 503
        assert second[0].result(5).status_code == 204
    after = visit.state()
    assert after["user_id"] == ANNA and after["logged_in"] == (outcome["outcome"] == "login_worked")
    assert list(after["proofs"]) == (["code"] if "proof" in outcome else [])
    assert len(shop.rows("outcomes")) == 1 and not visit.notes()
