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
MINUTE = 60


def quiet(payload):
    """What was cleared before this issue."""
    seen = payload["sentinel_analysis"]
    return seen["decision"] != "BLOCK" and seen["risk_score"] < 0.5 and not seen["anomaly_vectors"]


@pytest.fixture
def worker(fake_embeddings, provider, monkeypatch):
    """Reviews all that waits now, with no limit per user. Gives the models that were asked."""
    import main
    provider.answers = [verdict("ALLOW")]
    monkeypatch.setattr(main, "CLAIM", main.CLAIM.replace("count(*) >= 5", "count(*) >= 1000"))
    assert "1000" in main.CLAIM

    def run():
        while main.review_next_record():
            pass
        return provider.asked
    return run


def write(payload, session="ses_1", user="priya", **seen):
    """One record, as the engine adds it."""
    payload, event = copy.deepcopy(payload), f"evt_{uuid.uuid4()}"
    payload["event_id"] = event
    payload["actor"].update(session_id=session, user_id=user)
    payload["sentinel_analysis"].update(seen)
    query("INSERT INTO engine.audit_logs (event_id, payload) VALUES (%s, %s)", (event, Jsonb(payload)), "engine")
    return event


def asked_for_a_code(signs=("unknown_device",), risk=0.5, payload=ORDINARY, **more):
    return write(payload, decision="CHALLENGE", risk_score=risk, anomaly_vectors=list(signs), **more)


def allowed(signs=(), payload=ORDINARY, **more):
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


def test_a_case_says_why_it_was_cleared(worker):
    first = asked_for_a_code()
    allowed()
    worker()
    [(reason,)] = query("SELECT reason FROM auditor.reviews WHERE event_id = %s", (first,))
    assert "code" in reason
    steps = query("SELECT agent_role, status, output->>'reason' FROM auditor.agent_traces WHERE event_id = %s ORDER BY id", (first,))
    assert steps[-1] == ("TRIAGE", "COMPLETED", reason)


# --- It didn't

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
    large = copy.deepcopy(ORDINARY)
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
    assert not [use for use in now if "first login" in use]
    assert (before.total(), now.total()) == (19, 13)
