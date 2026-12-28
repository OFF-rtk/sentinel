"""
An answer for a small action never changes what Sentinel knows for a big one.

"language" takes an email code, the other actions don't. An allow counts fully only without such a proof, and with a full proof or a risk that is low
enough for every level. Only then something may grow or be forgotten: the table in docs/api/settings.md.
"""

import json
import time

import psycopg
import pytest

from core.processors.context import NavigatorContextProcessor
from main import state
from persistence import apps
from persistence.database import Database
from tests.test_bad_input import typing
from tests.test_blocks import jump
from tests.v1.helpers import ANNA, BOB, SETTINGS, Visit, action, at, keys_of, pointer_of
from tests.v1.test_settings import with_risk

pytestmark = [pytest.mark.usefixtures("local_stack"), pytest.mark.integration]

WEAK = {"actions": {**SETTINGS["actions"], "language": action("relaxed", proofs=("email", "code", "passkey"))}}
LONDON, NEW_YORK = "81.2.69.142", "203.0.113.45"


@pytest.fixture
def shop(shop):
    shop.use(WEAK)
    shop.known(ANNA)
    return shop


@pytest.fixture
def map_of_places(monkeypatch):
    places = {LONDON: (51.5, -0.1), NEW_YORK: (40.7, -74.0)}
    monkeypatch.setattr(NavigatorContextProcessor, "_resolve_ip",
                        lambda self, address: {"coords": places.get(address), "city": "Unknown", "country": "XX"})


def stored(shop, *kinds):
    """What Redis holds for this app, without what counts requests."""
    keys = [k for k in state.repo.client.scan_iter(f"{shop.name}:*") if k.split(":")[1] in kinds]
    return {k: state.repo.client.get(k) for k in keys}


def place(shop):
    return [json.loads(v)[:2] for v in stored(shop, "LAST_PLACE").values()]


def from_place(address):
    return {"client": {"device": "laptop", "address": address, "browser": "Mozilla/5.0"}}


def strange_typing(visit):
    with apps.serving(apps.App(visit.shop.name)), state.repo.locked(visit.id):
        keyboard = state.repo.get_keyboard_state(visit.id)
        keyboard.strange_run = 25
        state.repo.save(visit.id, state.repo.get_session(visit.id), keyboard=keyboard)
    return visit


def make_device_strict(shop):
    gaps = Visit(shop, ANNA)
    for _ in range(3):
        assert gaps.send(number=gaps.number + 12).status_code == 204


# --- A weak proof ---

def test_an_email_code_does_not_remove_strange_typing(shop):
    visit = strange_typing(Visit(shop, ANNA).like_a_person())
    assert visit.answer("withdraw")["reasons"] == ["unusual_typing"]
    visit.prove(proof="email")
    assert visit.decision("language") == "allow"
    answer = visit.answer("withdraw")
    assert (answer["decision"], answer["reasons"]) == ("challenge", ["unusual_typing"])


def test_an_email_code_does_not_move_the_last_place(shop, map_of_places):
    assert Visit(shop, ANNA).like_a_person().decision("withdraw", **from_place(LONDON)) == "allow"
    thief = Visit(shop, ANNA).like_a_person(seed=2)
    assert thief.answer("withdraw", **from_place(NEW_YORK))["reasons"] == ["fast_travel"]
    thief.prove(proof="email")
    assert thief.decision("language", **from_place(NEW_YORK)) == "allow"
    answer = thief.answer("withdraw", **from_place(NEW_YORK))
    assert (answer["decision"], answer["reasons"]) == ("challenge", ["fast_travel"])
    assert thief.prove(proof="code").decision("withdraw", **from_place(NEW_YORK)) == "allow"  # a full one does
    assert place(shop) == [[40.7, -74.0]]


def test_an_email_code_does_not_forget_a_jump_of_the_cursor(shop):
    visit = Visit(shop, ANNA)
    assert visit.send(pointer=pointer_of(jump())).status_code == 204
    visit.prove(proof="email")
    assert visit.decision("language") == "allow"
    answer = visit.answer("withdraw")
    assert (answer["decision"], answer["reasons"]) == ("challenge", ["unusual_mouse"])


def test_an_email_code_on_a_strict_device_teaches_nothing(shop):
    make_device_strict(shop)
    visit = Visit(shop, ANNA).like_a_person()
    assert visit.answer("language")["reasons"] == ["blocked_before"]
    visit.prove(proof="email").like_a_person(seed=2)
    assert visit.decision("language") == "allow"
    assert shop.rows("user_behavior_models") == []


def test_a_weak_proof_changes_nothing_that_counts_for_the_others(shop):
    """All of it at once, field by field. A new field of the session has to be put in one of the two groups."""
    visit = with_risk(Visit(shop, ANNA).like_a_person(), 0.3, mode="CHALLENGE")
    visit.send(number=4)  # two are missing
    before, others = visit.state(), stored(shop, "KEYBOARD_STATE", "MOUSE_STATE", "STRICT", "LAST_PLACE")
    visit.prove(proof="email")
    for _ in range(6):
        assert visit.decision("language") == "allow"
    after = visit.state()
    only_about_the_question = {"last_decision", "last_risk", "last_eval_ts", "last_eval_id", "last_activity_ts", "last_verified_ts", "last_strike_decay_ts", "proofs"}
    assert {k for k in after if after[k] != before[k]} <= only_about_the_question
    assert stored(shop, "KEYBOARD_STATE", "MOUSE_STATE", "STRICT", "LAST_PLACE") == others
    assert shop.rows("user_behavior_models") == []


def test_the_auditor_counts_only_an_allow_of_the_same_action(shop, database):
    """The app lets somebody in although the login was a challenge. An email code for the language is no proof for the login."""
    def proven():
        [event] = [r["event_id"] for r in shop.records() if r["action_context"]["action_type"] == "login"][:1]
        with psycopg.connect(database["auditor"]) as conn:
            return conn.execute("SELECT auditor.new_device_proven(%s)", (event,)).fetchone()[0]
    visit = Visit(shop, device="new phone").like_a_person()
    assert visit.decision("login") == "challenge"
    visit.log_in().prove(proof="email")
    assert visit.decision("language") == "allow"
    assert proven() is False


def test_the_auditor_counts_the_login_that_was_asked_again(shop, database):
    visit = Visit(shop, device="new phone").like_a_person()
    assert visit.decision("login") == "challenge"
    assert visit.prove(proof="code").decision("login") == "allow"
    with psycopg.connect(database["auditor"]) as conn:
        assert conn.execute("SELECT auditor.new_device_proven(%s)", (shop.records()[0]["event_id"],)).fetchone() == (True,)


# --- An allow that a stricter level would not have given ---

@pytest.mark.parametrize("name, risk", [("relaxed one", 0.55), ("withdraw", 0.45)])
def test_an_allow_near_the_limit_teaches_nothing(shop, name, risk):
    visit = with_risk(Visit(shop, ANNA).like_a_person(), risk)
    assert visit.decision(name) == "allow"
    assert shop.rows("user_behavior_models") == []
    assert with_risk(visit, 0.38).decision(name) == "allow"
    assert len(shop.rows("user_behavior_models")) == 2  # the same typing, with a low risk


@pytest.mark.parametrize("name, speed", [("relaxed one", 275.0), ("withdraw", 225.0)])
def test_an_allow_near_the_limit_does_not_move_the_last_place(shop, map_of_places, monkeypatch, name, speed):
    assert Visit(shop, ANNA).like_a_person().decision("withdraw", **from_place(LONDON)) == "allow"
    monkeypatch.setattr(NavigatorContextProcessor, "_calc_geo_velocity", lambda *_: speed)
    visit = Visit(shop, ANNA).like_a_person(seed=2)
    assert visit.decision(name, **from_place(NEW_YORK)) == "allow"
    assert place(shop) == [[51.5, -0.1]]


def test_allows_near_the_limit_do_not_end_the_challenge_mode(shop):
    """It lowers the limit from 0.50 to 0.40. A trusted session is allowed up to 0.60 in it."""
    visit = with_risk(Visit(shop, ANNA), 0.45, mode="CHALLENGE", trust=0.95)
    for _ in range(6):
        assert visit.decision("relaxed one") == "allow"
    assert (visit.state()["mode"], visit.state()["consecutive_allows"]) == ("CHALLENGE", 0)


def test_trust_grows_only_from_a_full_allow(shop):
    visit = with_risk(Visit(shop, ANNA).like_a_person(), 0.45)
    assert visit.decision("withdraw") == "allow"
    assert visit.state()["trust_score"] == 0
    assert with_risk(visit, 0.0).decision("withdraw") == "allow"
    assert visit.state()["trust_score"] > 0


# --- The login ---

def test_a_login_on_a_strict_device_asks_for_a_proof(shop):
    """As a session that started with the user does."""
    make_device_strict(shop)
    shop.known(BOB)
    visit = Visit(shop).like_a_person()
    answer = visit.answer("login")
    assert (answer["decision"], answer["reasons"]) == ("challenge", ["blocked_before"])
    assert visit.decision("login", user=BOB) == "allow"  # only that user's sessions there
    assert visit.prove().decision("login") == "allow"


def test_silence_after_the_login_is_noticed(shop):
    """What came before it was never compared with this user."""
    visit = Visit(shop).like_a_person()
    assert visit.decision("login") == "allow"
    visit.log_in()
    answer = visit.answer("withdraw")
    assert (answer["decision"], answer["missing"]) == ("challenge", ["no_behaviour"])
    visit.send()  # an empty batch is silence too
    assert visit.answer("withdraw")["missing"] == ["no_behaviour"]
    visit.like_a_person(seed=2)
    assert visit.answer("withdraw")["missing"] == []


def test_behaviour_from_before_a_proof_still_counts_for_the_login(shop):
    """The proof drops the typing, and there was nothing else."""
    visit = Visit(shop, device="new phone")
    assert visit.send(keys_of(typing(60))).status_code == 204
    visit.prove(proof="email")
    assert visit.answer("login")["missing"] == []


@pytest.mark.parametrize("ends", ["readable typing", "a full proof"])
def test_an_email_code_before_the_login_does_not_make_typing_readable(shop, ends):
    visit = Visit(shop)
    only_downs(shop, visit)
    assert visit.answer("login")["missing"] == ["unreadable_typing"]
    visit.prove(proof="email")
    answer = visit.answer("login")
    assert (answer["decision"], answer["missing"]) == ("challenge", ["unreadable_typing"])
    if ends == "a full proof":
        assert visit.prove(proof="code").answer("login")["missing"] == []
        return
    visit.log_in()
    assert visit.answer("withdraw")["missing"] == ["unreadable_typing", "no_behaviour"]
    visit.like_a_person(seed=2)
    assert visit.answer("withdraw")["missing"] == []


# --- A report is kept whole or not at all ---

@pytest.mark.parametrize("outcome, more", [("proof_passed", {"proof": "code"}), ("proof_passed", {"proof": "email"}), ("login_worked", {})],
                         ids=["code", "email", "login"])
def test_a_report_that_can_not_be_saved_changes_nothing(shop, monkeypatch, outcome, more):
    make_device_strict(shop)
    visit = Visit(shop, device="new phone").like_a_person()
    kinds = ("SESSION", "KEYBOARD_STATE", "MOUSE_STATE", "STRICT")
    before, devices = stored(shop, *kinds), shop.rows("user_context")
    sessions = state.repo.client.smembers(f"{shop.name}:USER_SESSIONS:{ANNA}")
    execute = Database.execute

    def full(self, sql, params):
        if "engine.outcomes" in sql and "INSERT" in sql:
            raise psycopg.OperationalError("the disk is full")
        return execute(self, sql, params)
    body = {"report": "r-1", "outcome": outcome, "session": visit.id, "user": ANNA, **more}
    with monkeypatch.context() as broken:
        broken.setattr(Database, "execute", full)
        assert visit.shop.post("/v1/outcomes", body).status_code == 503
    assert stored(shop, *kinds) == before
    assert shop.rows("user_context") == devices and shop.rows("outcomes") == []
    assert state.repo.client.smembers(f"{shop.name}:USER_SESSIONS:{ANNA}") - {visit.id} == sessions
    assert visit.shop.post("/v1/outcomes", body).status_code == 204
    assert visit.state()["user_id"] == ANNA and len(shop.rows("outcomes")) == 1


@pytest.mark.parametrize("times_lost", [1, 2])
@pytest.mark.parametrize("outcome, more", [("proof_passed", {"proof": "code"}), ("proof_passed", {"proof": "email"}), ("login_worked", {})],
                         ids=["code", "email", "login"])
def test_a_report_whose_saving_got_no_answer_works_when_sent_again(shop, monkeypatch, outcome, more, times_lost):
    """Postgres kept it, but the engine never heard so and put the session back."""
    visit = Visit(shop, device="new phone").like_a_person()
    execute = Database.execute

    def lost(self, sql, params):
        rows = execute(self, sql, params)
        if "engine.outcomes" in sql and "INSERT" in sql:
            raise psycopg.OperationalError("the connection was lost")
        return rows
    body = {"report": "r-1", "outcome": outcome, "session": visit.id, "user": ANNA, **more}
    with monkeypatch.context() as broken:
        broken.setattr(Database, "execute", lost)
        for _ in range(times_lost):
            assert shop.post("/v1/outcomes", body).status_code == 503
    assert len(shop.rows("outcomes")) == 1 and visit.state()["user_id"] is None
    assert shop.post("/v1/outcomes", body).status_code == 204
    after = visit.state()
    assert after["user_id"] == ANNA and after["logged_in"] == (outcome == "login_worked") and list(after["proofs"]) == list(more.values())
    at(60, monkeypatch)
    assert shop.post("/v1/outcomes", body).status_code == 204
    assert visit.state()["proofs"] == after["proofs"]  # once more is not a newer proof
    assert len(shop.rows("outcomes")) == 1


def lose_answers(monkeypatch, kept):
    """Postgres goes away while a report is saved: with the report (kept) or before it had it."""
    execute = Database.execute

    def lost(self, sql, params):
        if "engine.outcomes" not in sql or "INSERT" not in sql:
            return execute(self, sql, params)
        if kept:
            execute(self, sql, params)
        raise psycopg.OperationalError("the connection was lost")
    monkeypatch.setattr(Database, "execute", lost)


@pytest.mark.parametrize("newer", [False, True], ids=["the only one", "after a newer one"])
@pytest.mark.parametrize("proof", ["code", "email"])
def test_a_proof_sent_again_is_as_old_as_at_its_first_try(shop, monkeypatch, proof, newer):
    """Else the same code would get 5 new minutes, up to half an hour after it was typed."""
    visit = Visit(shop, device="new phone").like_a_person().log_in()
    body = {"report": "r-1", "outcome": "proof_passed", "proof": proof, "session": visit.id, "user": ANNA}
    begun = time.time() * 1000.0
    with monkeypatch.context() as broken:
        lose_answers(broken, kept=True)
        for _ in range(2):
            assert shop.post("/v1/outcomes", body).status_code == 503
    first_try = time.time() * 1000.0
    at(200, monkeypatch)
    if newer:
        visit.prove(proof=proof)
    before = visit.state()["proofs"]
    at(200, monkeypatch)
    assert shop.post("/v1/outcomes", body).status_code == 204
    after = visit.state()
    if newer:
        assert after["proofs"] == before
    else:
        assert begun <= after["proofs"][proof] <= first_try
    assert after["proven_at"] == (after["proofs"]["code"] if proof == "code" else 0.0)


# --- The rule itself: a small action before it never makes "withdraw" milder ---

def nothing_special(shop, visit):
    visit.like_a_person()


def typed_strangely(shop, visit):
    strange_typing(visit.like_a_person())


def jumped(shop, visit):
    assert visit.like_a_person().send(pointer=pointer_of(jump())).status_code == 204


def clicked_without_moving(shop, visit):
    visit.like_a_person()
    for n in range(4):
        assert visit.send(pointer=[{"kind": "click", "x": 5 + n, "y": 9, "at": 9_000_000.0 + 1000 * n}]).status_code == 204


def far_away(shop, visit):
    assert Visit(shop, visit.user).like_a_person(seed=3).decision("withdraw", user=visit.user, **from_place(LONDON)) == "allow"
    visit.like_a_person()


def strict_device(shop, visit):
    with apps.serving(apps.App(shop.name)), state.repo.locked(visit.id):
        session = state.repo.get_session(visit.id)
        session.strict_until = 9e15
        state.repo.save(visit.id, session)
    visit.like_a_person()


def was_challenged(shop, visit):
    with_risk(visit.like_a_person(), 0.45, mode="CHALLENGE")


def trusted_for_a_while(shop, visit):
    with_risk(visit.like_a_person(), 0.55, trust=0.74)


def many_strikes(shop, visit):
    for _ in range(5):
        assert visit.send(number=visit.number + 12).status_code == 204
    visit.like_a_person()


def batches_missing(shop, visit):
    visit.like_a_person().send(number=4)


def only_downs(shop, visit):
    """Keys that go down and never up: there was typing, and none of it can be measured."""
    keys = [{"press": n, "kind": "letter", "down": 100.0 * n} for n in range(1, 61)]
    assert visit.send(keys).status_code == 204
    visit.press = 61


def silent(shop, visit):
    pass


def on_a_new_device(shop, visit):
    shop.owner.execute("DELETE FROM engine.user_context WHERE app = %s AND user_id = %s", (shop.name, visit.user))
    visit.like_a_person()


EVIDENCE = [nothing_special, typed_strangely, jumped, clicked_without_moving, far_away, strict_device, was_challenged, trusted_for_a_while,
            many_strikes, batches_missing, only_downs, silent, on_a_new_device]


def twin(shop, user, evidence):
    shop.known(user)
    visit = Visit(shop, user)
    evidence(shop, visit)
    return visit


@pytest.mark.parametrize("evidence", EVIDENCE)
@pytest.mark.parametrize("small, proof", [("language", "email"), ("relaxed one", None), ("language", None)])
def test_a_small_action_never_makes_a_big_one_milder(shop, map_of_places, evidence, small, proof):
    """Two users with the same evidence. One does the small action first, several times. Asked in the same session and in the next one."""
    direct, after = twin(shop, "u-direct", evidence), twin(shop, "u-after", evidence)
    if proof:
        after.prove(user=after.user, proof=proof)
    told = set()
    for _ in range(6):
        answer = after.answer(small, user=after.user, **from_place(NEW_YORK))
        if answer["decision"] == "allow" and not proof:
            told |= set(answer["missing"]) & {"behaviour_incomplete"}  # a note for the app, about what is new. It had it with this full allow
    for name in ("strict one", "withdraw"):
        assert_not_milder(told, after.answer(name, user=after.user, **from_place(NEW_YORK)), direct.answer(name, user=direct.user, **from_place(NEW_YORK)))
    next_ones = [Visit(shop, visit.user).like_a_person(seed=4).answer("withdraw", user=visit.user, **from_place(NEW_YORK)) for visit in (after, direct)]
    assert_not_milder(set(), *next_ones)


@pytest.mark.parametrize("evidence", [jumped, clicked_without_moving, batches_missing, only_downs, silent, on_a_new_device])
def test_a_weak_proof_before_the_login_makes_nothing_milder(shop, map_of_places, evidence):
    """The same with sessions that start without a user: the proof gives them one. The evidence is what can be there before that."""
    def visitor(user):
        shop.known(user)
        visit = Visit(shop)
        evidence(shop, visit)
        return visit
    direct, after = visitor("u-direct"), visitor("u-after")
    after.prove(user="u-after", proof="email")
    for name in ("login", "withdraw"):
        if name == "withdraw":
            direct.log_in("u-direct"), after.log_in("u-after")
        assert_not_milder(set(), *(visit.answer(name, user=user, **from_place(NEW_YORK)) for visit, user in ((after, "u-after"), (direct, "u-direct"))))


def assert_not_milder(told, after, direct):
    order = ["allow", "challenge", "block"]
    assert order.index(after["decision"]) >= order.index(direct["decision"]), (after, direct)
    assert set(after["reasons"]) >= set(direct["reasons"]) and set(after["missing"]) >= set(direct["missing"]) - told, (after, direct)


@pytest.mark.parametrize("evidence", [e for e in EVIDENCE if e != trusted_for_a_while])  # no real stroke has its 0.55: the rules say only yes or no
def test_an_honest_user_needs_one_code_for_each(shop, map_of_places, monkeypatch, evidence):
    """The other side: an email code for the small action, one full proof for the big one, and no third."""
    visit = twin(shop, "u-honest", evidence)
    codes = []

    def do(name, proof):
        answer = visit.answer(name, user=visit.user, **from_place(NEW_YORK))
        if answer["decision"] == "challenge":
            codes.append(proof)
            visit.prove(user=visit.user, proof=proof)
            answer = visit.answer(name, user=visit.user, **from_place(NEW_YORK))
        assert answer["decision"] == "allow", (name, answer)
    do("language", "email")
    for name in ("withdraw", "language", "withdraw"):
        do(name, "code")
    at(301, monkeypatch)  # the proof answers nothing new any more
    visit.like_a_person(seed=5)
    for name in ("withdraw", "language"):
        do(name, "code")
    assert codes.count("email") <= 1 and codes.count("code") <= 1, codes


def test_a_full_proof_replaces_a_damaged_model_and_a_weak_one_does_not(shop):
    visit = Visit(shop, ANNA).like_a_person()
    assert visit.decision("withdraw") == "allow" and len(shop.rows("user_behavior_models")) == 2
    shop.owner.execute("UPDATE engine.user_behavior_models SET model_blob = 'damaged' WHERE app = %s", (shop.name,))
    later = Visit(shop, ANNA)
    assert later.prove(proof="email").shop.rows("user_behavior_models", "model_blob") == [("damaged",)] * 2
    later.prove(proof="code")
    assert shop.rows("user_behavior_models") == []
