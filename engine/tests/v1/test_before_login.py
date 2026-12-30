"""A session can start before the login. It belongs to the first user whose login works, and to no other after that (FR-007, D-074)."""

import pytest

from main import state
from tests.test_app_keys import ask as old_question
from tests.test_bad_input import moves
from tests.v1.helpers import ANNA, BOB, Visit, pointer_of, word

pytestmark = [pytest.mark.usefixtures("local_stack"), pytest.mark.integration]


def sessions_of(shop, user):
    return state.repo.client.smembers(f"{shop.name}:USER_SESSIONS:{user}")


def test_the_first_login_that_works_keeps_the_session(shop):
    shop.known(ANNA)
    visit = Visit(shop).like_a_person()
    assert visit.decision("login", user=BOB) == "challenge"
    assert visit.report("login_failed", BOB).status_code == 204
    assert visit.decision("login") == "allow"
    assert sessions_of(shop, ANNA) == set()
    visit.log_in()
    assert sessions_of(shop, ANNA) == {visit.id}
    assert visit.like_a_person(seed=2).decision() == "allow"
    for asked in (visit.ask(user=BOB), visit.report("login_worked", BOB), visit.report("proof_passed", BOB, proof="code"),
                  visit.send_again({**visit.batch(), "user": BOB})):
        assert word(asked) == (403, "other_user")
    assert visit.report("login_worked").status_code == 204  # another report of the same thing


def test_a_proof_makes_the_session_theirs_too(shop):
    """Else a thief proves themselves as one user and then asks as another."""
    visit = Visit(shop).like_a_person().prove(BOB)
    assert word(visit.ask("login", user=ANNA)) == (403, "other_user")
    assert visit.decision("login", user=BOB) == "allow"
    assert [r[0] for r in shop.rows("user_context", "user_id")] == [BOB]


def test_before_the_login_only_a_login_can_be_asked(shop):
    shop.known(ANNA)
    visit = Visit(shop).like_a_person()
    assert word(visit.ask("withdraw")) == (409, "login_first")
    assert word(visit.send_again({**visit.batch(), "user": ANNA})) == (409, "login_first")


def test_after_the_login_no_withdrawal_can_be_called_a_login(shop):
    """A code clears whatever is called Login of its review (D-074)."""
    for visit in (Visit(shop, ANNA), Visit(shop).log_in()):
        assert word(visit.ask("login")) == (409, "after_login")


def test_a_proof_before_the_login_still_lets_the_login_be_asked(shop):
    visit = Visit(shop).like_a_person().prove()
    assert visit.decision("login") == "allow"
    visit.log_in()
    assert word(visit.ask("login")) == (409, "after_login")


def test_nothing_is_learned_or_noted_before_the_login(shop):
    shop.known(ANNA)
    visit = Visit(shop).like_a_person()
    assert visit.decision("login") == "allow"
    assert shop.rows("user_behavior_models") == []
    assert list(state.repo.client.scan_iter(f"{shop.name}:LAST_PLACE:*")) == []
    visit.log_in()
    assert visit.answer()["missing"] == ["no_behaviour"]  # nothing came since the login
    visit.send(pointer=pointer_of(moves()))
    assert visit.decision() == "allow"
    assert shop.rows("user_behavior_models") == []  # what was typed before isn't learned
    visit.like_a_person(seed=2)
    assert visit.decision() == "allow"
    assert len(shop.rows("user_behavior_models")) == 2


def test_a_block_before_the_login_counts_for_every_name(shop):
    robot = Visit(shop).like_a_robot()
    assert robot.decision("login") == "block"
    second = robot.answer("login", user=BOB)
    assert (second["decision"], second["reasons"]) == ("block", ["blocked_before"])
    assert word(robot.report("login_worked", BOB)) == (409, "blocked")
    assert word(robot.report("proof_passed", BOB, proof="code")) == (409, "blocked")
    assert [r[0] for r in shop.rows("blocks", "user_id")] == [ANNA]


def test_a_strict_device_is_noticed_at_the_login(shop):
    """M1 looked at that when the session started. Now nobody is known then."""
    shop.known(ANNA)
    gaps = Visit(shop, ANNA)
    for _ in range(3):
        assert gaps.send(number=gaps.number + 12).status_code == 204
    later = Visit(shop).like_a_person().log_in()
    assert later.state()["strict_until"] > 0
    answer = later.answer()
    assert (answer["decision"], answer["reasons"]) == ("challenge", ["blocked_before"])


def test_a_user_has_at_most_20_sessions_also_when_they_log_in_later(shop):
    first = Visit(shop).log_in()
    for _ in range(20):
        Visit(shop).log_in()
    assert len(sessions_of(shop, ANNA)) == 20
    assert word(first.ask()) == (404, "no_session")


def test_the_old_addresses_do_not_know_a_session_without_a_user(shop):
    visit = Visit(shop).like_a_person()
    assert shop.post("/evaluate", old_question(visit.id, ANNA)).status_code == 404
    assert shop.post(f"/sessions/{visit.id}/proof", {"user_id": ANNA}).status_code == 404
    visit.log_in()
    assert shop.post("/evaluate", old_question(visit.id, ANNA)).status_code == 200


def test_a_login_in_the_same_moment(shop, monkeypatch):
    """It comes after the first look at the session, and before its lock. So the engine looks again."""
    def login_comes_first(name, visit):
        real = getattr(state.repo, name)

        def limit(*a):
            monkeypatch.setattr(state.repo, name, real)
            visit.log_in(ANNA)
            visit.user = None
            return real(*a)
        monkeypatch.setattr(state.repo, name, limit)
    visit = Visit(shop)
    login_comes_first("check_stream_rate_limit", visit)
    assert word(visit.send(pointer=pointer_of(moves()))) == (422, "bad_value")
    assert state.repo.client.get(f"{shop.name}:MOUSE_STATE:{visit.id}") is None
    visit = Visit(shop)
    login_comes_first("check_eval_rate_limit", visit)
    assert word(visit.ask("login", user=BOB)) == (403, "other_user")


def test_after_the_login_a_batch_says_whose_it_is(shop):
    visit = Visit(shop).log_in()
    batch = visit.batch()
    del batch["user"]
    reply = visit.send_again(batch)
    assert word(reply) == (422, "bad_value") and reply.json()["error"]["where"] == ["user"]


def test_nobody_is_locked_out_by_logins_with_their_name(shop, monkeypatch):
    """Anybody can try to log in as anybody. That must not use up the 30 questions a second of the real user."""
    monkeypatch.setattr(state.repo, "USER_EVAL_RATE_LIMIT", 0)
    stranger, owner = Visit(shop).like_a_person(), Visit(shop, ANNA)
    assert {stranger.ask("login").status_code for _ in range(5)} == {200}
    assert word([owner.ask() for _ in range(5)][-1]) == (429, "too_many")
    assert state.repo.client.keys(f"{shop.name}:USER_EVAL_RATE:*") != []  # it is counted for the owner's own session only


def test_an_unknown_name_can_not_log_in(shop):
    visit = Visit(shop).like_a_person()
    assert visit.decision("login", user=None) == "challenge"
    assert word(visit.report("login_worked", None)) == (422, "bad_value")
    assert word(visit.ask(user=None)) == (409, "login_first")
    assert word(Visit(shop, ANNA).ask(user=None)) == (403, "other_user")
