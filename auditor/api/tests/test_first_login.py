"""A first login on a new device that ended well costs no model call (issue 45, D-074). No model is asked: the answers are fixed."""

import copy
import json
import uuid
from collections import Counter
from pathlib import Path

import pytest
from psycopg.types.json import Jsonb

from conftest import query, verdict
from test_quiet_records import ACTION, AGE, COUNTRY, ORDINARY, ROLE

RECORDS = json.loads((Path(__file__).resolve().parents[3] / "eval" / "auditor" / "engine-records.json").read_text())
TAPS = "mouse_teleportation_1.00"
LOGIN = {**ORDINARY, "action_context": {**ORDINARY["action_context"], "action_type": "Login"}}
WITHDRAWAL = ORDINARY
MINUTE = 60


def quiet(payload):
    """What was cleared before this issue."""
    seen = payload["sentinel_analysis"]
    return seen["decision"] != "BLOCK" and seen["risk_score"] < 0.5 and not seen["anomaly_vectors"]


@pytest.fixture
def worker(fake_embeddings, provider, monkeypatch):
    """Reviews all that waits now, with no limit per user. Gives the models that were asked."""
    import main
    from agents import reviews
    provider.answers = [verdict("ALLOW")]
    for choice in ("CLAIM", "CLAIM_OLDEST"):
        monkeypatch.setattr(reviews, choice, getattr(reviews, choice).replace("count(*) >= 5", "count(*) >= 1000"))
        assert "1000" in getattr(reviews, choice)

    def run():
        while main.review_next_record():
            pass
        return provider.asked
    return run


def write(payload, session="ses_1", user="priya", app="first", **seen):
    """One record, as the engine adds it."""
    payload, event = copy.deepcopy(payload), f"evt_{uuid.uuid4()}"
    payload["event_id"] = event
    payload["actor"].update(session_id=session, user_id=user)
    payload["sentinel_analysis"].update(seen)
    query("INSERT INTO engine.audit_logs (app, event_id, payload) VALUES (%s, %s, %s)", (app, event, Jsonb(payload)), "engine", app)
    return event


def asked_for_a_code(signs=("unknown_device",), risk=0.5, payload=LOGIN, **more):
    return write(payload, decision="CHALLENGE", risk_score=risk, anomaly_vectors=list(signs), **more)


def allowed(signs=(), payload=LOGIN, **more):
    return write(payload, decision="ALLOW", risk_score=0.0, anomaly_vectors=list(signs), **more)


def later(seconds):
    """Lets time pass for everything that waits."""
    query("UPDATE auditor.review_queue SET created_at = created_at - %s * interval '1 second', not_before = not_before - %s * interval '1 second'",
          (seconds, seconds))


def outcome(event):
    found = query("SELECT outcome FROM auditor.reviews WHERE event_id = %s", (event,))
    return found[0][0] if found else "waits"


# --- It ended well

@pytest.mark.parametrize("signs, risk", [(["unknown_device"], 0.5), (["unknown_device", TAPS], 1.0)], ids=["laptop", "touch screen"])
def test_a_first_login_that_ended_well_costs_no_model_call(worker, signs, risk):
    first, then = asked_for_a_code(signs, risk), allowed(signs[1:])
    assert worker() == []
    assert (outcome(first), outcome(then)) == ("CLEARED", "CLEARED")


def test_the_code_may_come_after_the_first_look(worker):
    first = asked_for_a_code()
    assert worker() == [] and outcome(first) == "waits"
    allowed()
    later(1 * MINUTE)
    assert worker() == [] and outcome(first) == "CLEARED"


def test_a_case_says_why_it_was_cleared_and_names_every_sign_it_had(worker):
    first, then, plain = asked_for_a_code(["unknown_device", TAPS], 1.0), allowed([TAPS]), asked_for_a_code(user="other")
    allowed(user="other")
    assert worker() == []
    reason = {event: query("SELECT reason FROM auditor.reviews WHERE event_id = %s", (event,))[0][0] for event in (first, then, plain)}
    for event, signs in ((first, ["unknown_device", TAPS]), (then, [TAPS]), (plain, ["unknown_device"])):
        assert [sign for sign in ("unknown_device", TAPS) if sign in reason[event]] == signs
        assert ("a program" in reason[event]) == (TAPS in signs), "an analyst must see that these clicks may be a program's"
        assert "or in another" in reason[event], "the proof may come from another session of the same user (test_proof.py in the engine)"
        assert "after" not in reason[event].lower(), "a record may be from before the code or from after it"
        assert "no other" not in reason[event]
    steps = query("SELECT agent_role, status, output->>'reason' FROM auditor.agent_traces WHERE event_id = %s ORDER BY id", (first,))
    assert steps[-1] == ("TRIAGE", "COMPLETED", reason[first])


@pytest.mark.parametrize("name", ["Login", "login", "LOG IN", "log_in"])
def test_the_name_of_the_login_may_be_written_in_any_way(worker, name):
    payload = {**LOGIN, "action_context": {**LOGIN["action_context"], "action_type": name}}
    first = asked_for_a_code(payload=payload)
    allowed(payload=payload)
    assert worker() == [] and outcome(first) == "CLEARED"


# --- Only the login is cleared, never what is done after it

def test_a_program_with_a_stolen_code_is_reviewed_when_it_takes_money(worker):
    """The review of PR 49: a program that only clicks, with a code that somebody gave away. The engine allows it five withdrawals."""
    login, proven = asked_for_a_code(["unknown_device", TAPS], 1.0), allowed([TAPS])
    taken = [allowed([TAPS], payload=WITHDRAWAL) for _ in range(5)]
    worker()
    assert (outcome(login), outcome(proven)) == ("CLEARED", "CLEARED")
    assert [outcome(event) for event in taken] == ["RECOMMENDED"] * 5


@pytest.mark.parametrize("action", ["Withdrawal", "Payout Method Change", "Login Email Change", "sign_in", "anything new"])
def test_any_action_but_the_login_is_reviewed_at_once(worker, action):
    """The app names its actions as it likes, and nobody has a list of the sensitive ones. So a name that isn't the login is reviewed."""
    payload = {**LOGIN, "action_context": {**LOGIN["action_context"], "action_type": action}}
    first = asked_for_a_code(payload=payload)
    allowed(payload=payload)
    worker()
    assert outcome(first) == "RECOMMENDED"


# --- It didn't end well

def test_a_login_without_a_code_is_reviewed_after_ten_minutes(worker):
    first = asked_for_a_code()
    assert worker() == [] and outcome(first) == "waits"
    later(9 * MINUTE)
    assert worker() == [] and outcome(first) == "waits"
    later(2 * MINUTE)
    assert len(worker()) == 1 and outcome(first) == "RECOMMENDED"


def test_waiting_costs_two_looks_and_no_try(worker):
    """A flood of logins must not keep the auditor busy with looking, and an error later still gets its 3 tries."""
    first, looks = asked_for_a_code(), []
    for _ in range(60):
        before = query("SELECT not_before FROM auditor.review_queue WHERE event_id = %s", (first,))
        worker()
        after = query("SELECT not_before, tries FROM auditor.review_queue WHERE event_id = %s", (first,))
        if not after:
            break
        looks.append(after[0][0] != before[0][0])
        assert after[0][1] == 0
        later(15)
    assert sum(looks) == 2


@pytest.mark.parametrize("other", [{"session": "ses_2"}, {"user": "somebody_else"}], ids=["another session", "another user"])
def test_an_allow_somewhere_else_says_nothing(worker, other):
    first = asked_for_a_code()
    allowed(**other)
    later(11 * MINUTE)
    worker()
    assert outcome(first) == "RECOMMENDED"


def test_an_allow_before_the_question_says_nothing(worker):
    allowed()
    first = asked_for_a_code()
    later(11 * MINUTE)
    worker()
    assert outcome(first) == "RECOMMENDED"


def test_a_block_in_the_session_is_no_good_end(worker):
    first = asked_for_a_code()
    then = allowed([TAPS])
    block = write(ORDINARY, decision="BLOCK", risk_score=1.0, anomaly_vectors=["mouse_jump"])
    later(11 * MINUTE)
    worker()
    assert {outcome(first), outcome(then), outcome(block)} == {"RECOMMENDED"}


@pytest.mark.parametrize("extra", ["impossible_travel", "policy_violation", "unknown_user_agent", "no_input", "strict_device", "unreadable_typing",
                                   "mouse_jump", "keystroke_anomaly_0.90_confidence_1.00", "a_word_nobody_knows", "?"])
def test_any_other_sign_is_reviewed_at_once(worker, extra):
    first = asked_for_a_code(["unknown_device", extra])
    allowed()
    worker()
    assert outcome(first) == "RECOMMENDED"


def test_taps_without_a_new_device_are_reviewed(worker):
    event = allowed([TAPS])
    worker()
    assert outcome(event) == "RECOMMENDED"


@pytest.mark.parametrize("place, value", [(COUNTRY, "IR"), (COUNTRY, "Iran"), (ROLE, "treasurer"), (ROLE, None), (AGE, 28_801), (AGE, "120"),
                                          (ACTION, "Payment Approval"), (ACTION, "account_limit_update"), (ACTION, None)])
def test_what_a_policy_may_forbid_is_reviewed_even_when_it_ended_well(worker, place, value):
    from test_quiet_records import record
    changed = record(place, value)
    first = asked_for_a_code(payload=changed)
    then = allowed([TAPS], payload=changed)
    worker()
    assert (outcome(first), outcome(then)) == ("RECOMMENDED", "RECOMMENDED")


def test_a_record_that_is_too_large_follows_the_same_rule(worker):
    large = copy.deepcopy(LOGIN)
    large["action_context"]["resource_target"] = "x" * 100_000
    first = asked_for_a_code(payload=large)
    lonely = asked_for_a_code(payload=large, session="ses_2")
    allowed()
    assert worker() == [] and (outcome(first), outcome(lonely)) == ("CLEARED", "waits")
    later(11 * MINUTE)
    assert worker() == [] and outcome(lonely) == "WAITS_FOR_PERSON"


def test_the_auditor_learns_only_yes_or_no(worker):
    """Its login still can't read the engine's records, and the engine's login can't ask."""
    import psycopg
    event = asked_for_a_code()
    assert query("SELECT auditor.new_device_proven(%s)", (event,), "auditor") == [(False,)]
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        query("SELECT * FROM engine.audit_logs", (), "auditor")
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        query("SELECT auditor.new_device_proven(%s)", (event,), "engine")


# --- The records of the real engine (engine/tests/replay/ordinary_use.py)

def test_the_model_calls_on_the_engines_own_records_are_counted(worker):
    """The numbers are in auditor/api/README.md. Before: the same records, by the rule before this issue."""
    events = [(write(r["record"], r["record"]["actor"]["session_id"], r["record"]["actor"]["user_id"]), r) for r in RECORDS]
    asked = worker()
    before = Counter(r["use"] for _, r in events if not quiet(r["record"]))
    now = Counter(r["use"] for event, r in events if outcome(event) == "RECOMMENDED")
    print(f"\n{len(events)} records, reviewed before {before.total()}, now {now.total()}, calls {len(asked)} {dict(Counter(asked))}")
    for use in dict.fromkeys(r["use"] for _, r in events):
        print(f"  {use}: {sum(r['use'] == use for _, r in events)} records, {before[use]} before, {now[use]} now")
    assert {outcome(event) for event, _ in events} == {"CLEARED", "RECOMMENDED"}
    assert len(asked) == now.total()
    assert {r["step"] for event, r in events if outcome(event) == "RECOMMENDED" and "first login" in r["use"]} == {"Withdrawal after the code"}  # taps
    assert (before.total(), now.total()) == (19, 14)


# --- Names that the app doesn't know (/v1: "user": null, issue 52)

NO_ACCOUNT = "sentinel:no-account"  # as in engine/v1/forms.py, where nobody else can have it


def test_logins_with_unknown_names_share_the_limit_of_one_user(fake_embeddings, provider):
    """Anybody can cause them. Whatever number comes, 5 are reviewed in a minute, and the case behind them doesn't wait for the others."""
    import main
    assert f'NO_ACCOUNT = "{NO_ACCOUNT}"' in (Path(__file__).resolve().parents[3] / "engine" / "v1" / "forms.py").read_text()
    provider.answers = [verdict("ALLOW")]
    flood = [asked_for_a_code(session=f"ses_{n}", user=NO_ACCOUNT) for n in range(40)]
    case, looks = asked_for_a_code(payload=WITHDRAWAL, session="ses_real"), 0
    while main.review_next_record():
        looks += 1
    assert looks == 6  # nobody can type a code for them, so there is no look whether somebody did
    outcomes = Counter(outcome(event) for event in flood)
    assert outcomes["waits"] == 35 and outcome(case) != "waits"
