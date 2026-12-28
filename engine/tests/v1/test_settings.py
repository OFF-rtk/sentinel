"""Per action: how strict, and which proofs count (FR-005, FR-017)."""

import pytest

from main import state
from persistence.session_repository import MouseState
from tests.v1.helpers import ANNA, SETTINGS, Visit, action, word

pytestmark = [pytest.mark.usefixtures("local_stack"), pytest.mark.integration]


def with_risk(visit, risk, mode="NORMAL", trust=0.0):
    """The session as if its mouse had looked so strange."""
    from persistence import apps
    with apps.serving(apps.App(visit.shop.name)):
        with state.repo.locked(visit.id):
            session = state.repo.get_session(visit.id)
            session.mode, session.trust_score = mode, trust
            weight = {"NORMAL": 0.9, "CHALLENGE": 1.0}[mode]
            state.repo.save(visit.id, session, mouse=MouseState(last_score=risk / weight, completed_strokes=[{"score": risk / weight, "features": {}}]))
    return visit


CASES = [  # mode, trust, known device, and per level from which risk a proof is asked. The table in docs/api/settings.md
    ("NORMAL", 0.0, True, {"strict one": 0.40, "withdraw": 0.50, "relaxed one": 0.60}),
    ("NORMAL", 0.0, False, {"strict one": 0.40, "withdraw": 0.50, "relaxed one": 0.50}),
    ("CHALLENGE", 0.0, True, {"strict one": 0.40, "withdraw": 0.40, "relaxed one": 0.40}),
    ("NORMAL", 0.9, True, {"strict one": 0.40, "withdraw": 0.60, "relaxed one": 0.60}),
    ("CHALLENGE", 0.9, True, {"strict one": 0.40, "withdraw": 0.60, "relaxed one": 0.60}),
]


@pytest.mark.parametrize("mode, trust, known, limits", CASES)
def test_the_three_levels(shop, monkeypatch, mode, trust, known, limits):
    import time
    if known:
        shop.known(ANNA)
    for name, limit in limits.items():
        for risk, decision in ((limit - 0.02, "allow"), (limit + 0.02, "challenge")):
            with monkeypatch.context() as clock:
                visit = Visit(shop, ANNA)
                if not known:  # a proof long ago vouches for the session, and answers nothing any more. Its device isn't known: it has none
                    visit = Visit(shop, ANNA, device=None).prove()
                    real = time.time
                    clock.setattr(time, "time", lambda: real() + 301)
                assert with_risk(visit, risk, mode, trust).decision(name) == decision, (name, risk)


def test_no_level_blocks_or_saves_from_a_block(shop):
    shop.known(ANNA)
    for name in ("strict one", "withdraw", "relaxed one"):
        assert with_risk(Visit(shop, ANNA), 0.85).decision(name) == "challenge"
        assert Visit(shop, ANNA, device=name).like_a_robot().decision(name) == "block"


def test_a_new_device_needs_a_proof_on_every_level(shop):
    for name in ("strict one", "withdraw", "relaxed one"):
        assert Visit(shop, ANNA).like_a_person().decision(name) == "challenge"


WEAK = {"actions": {**SETTINGS["actions"], "language": action("relaxed", proofs=("email", "code", "passkey"))}}


def test_a_weak_proof_opens_only_what_takes_it(shop):
    """A thief with the mailbox can change the language, and is still a stranger when they withdraw."""
    shop.use(WEAK)
    thief = Visit(shop, ANNA).like_a_person().prove(proof="email")
    assert thief.decision("language") == "allow"
    answer = thief.answer("withdraw")
    assert (answer["decision"], answer["reasons"], answer["proofs"]) == ("challenge", ["unknown_device"], ["code", "passkey"])
    assert shop.rows("user_context") == [] and shop.rows("user_behavior_models") == []
    assert [r["security_enforcement"]["mfa_status"] for r in shop.records()] == ["verified", "not_verified"]
    assert Visit(shop, ANNA).like_a_person(seed=2).decision("language") == "challenge"  # the next session starts anew
    assert thief.prove(proof="code").like_a_person(seed=3).decision("withdraw") == "allow"


def test_a_weak_proof_forgives_nothing(shop):
    shop.use(WEAK)
    visit = Visit(shop, ANNA).like_a_person()
    visit.send(number=20)
    assert visit.state()["strikes"] == 0.5
    visit.prove(proof="email")
    assert visit.state()["strikes"] == 0.5


def test_a_proof_that_no_action_takes_is_refused(shop):
    assert word(Visit(shop, ANNA).report("proof_passed", proof="email")) == (422, "proof_does_not_count")


def test_an_answer_covers_a_stricter_action_only_with_its_own_proof(shop):
    """The five minutes of a code don't answer for an action that wants a passkey."""
    shop.use({"actions": {**SETTINGS["actions"], "payout": action(proofs=("passkey",))}})
    shop.known(ANNA)
    visit = Visit(shop, ANNA).prove(proof="code")
    with_risk(visit, 0.7)
    assert visit.decision("withdraw") == "allow"
    assert visit.decision("payout") == "challenge"
    assert with_risk(visit.prove(proof="passkey"), 0.7).decision("payout") == "allow"


def test_each_record_names_the_settings_and_the_model(shop):
    visit = Visit(shop, ANNA).like_a_person().prove()
    for seed in (2, 3):
        assert visit.like_a_person(seed=seed).decision() == "allow"
    number = shop.use(SETTINGS)
    visit.ask()
    assert shop.post("/evaluate", old(visit)).status_code == 200
    rows = shop.owner.execute("SELECT settings_number, typing_model_version FROM engine.audit_logs WHERE app = %s ORDER BY id", (shop.name,)).fetchall()
    assert [r[0] for r in rows] == [number - 1, number - 1, number, None]
    assert rows[0][1] is None and rows[1][1] >= 1 and rows[2][1] == rows[1][1]


def old(visit):
    from tests.test_app_keys import ask
    return ask(visit.id, ANNA)
