"""What is cleared without a model, and what isn't (issue 37). Combinations against the policies: eval/auditor/tests/test_quiet_records.py."""

import copy
import uuid

import pytest
from psycopg.types.json import Jsonb

from conftest import query, verdict

ORDINARY = {
    "timestamp": "2026-11-04T11:06:00+00:00",
    "actor": {"user_id": "priya", "role": "customer", "session_age_seconds": 120},
    "network_context": {"geo_location": {"country": "NL"}},
    "action_context": {"service": "payouts", "action_type": "Withdrawal", "details": {"amount": 400, "currency": "USD"}},
    "sentinel_analysis": {"risk_score": 0.1, "decision": "ALLOW", "anomaly_vectors": []},
    "security_enforcement": {"mfa_status": "not_verified"},
}
ROLE, AGE, COUNTRY, ACTION = "actor.role", "actor.session_age_seconds", "network_context.geo_location.country", "action_context.action_type"
RISK, SIGNS, DECISION = "sentinel_analysis.risk_score", "sentinel_analysis.anomaly_vectors", "sentinel_analysis.decision"
MISSING = object()


def record(place=None, value=None):
    """The ordinary record, with one value changed or taken out."""
    changed = copy.deepcopy(ORDINARY)
    if place:
        *path, last = place.split(".")
        part = changed
        for key in path:
            part = part[key]
        if value is MISSING:
            del part[last]
        else:
            part[last] = value
    return changed


STILL_CLEARED = [(None, None), (COUNTRY, "private"), (COUNTRY, "unknown"), (AGE, 28_800), (RISK, 0.49), (DECISION, "CHALLENGE"), (ACTION, "Login")]
REVIEWED = [
    *((COUNTRY, value) for value in ("IR", "KP", "SY", "ir", "Iran", "", None, 7, MISSING)),
    *((ROLE, value) for value in ("treasurer", "treasury_admin", "seller", "Customer", "customer ", "", None, ["customer"], MISSING)),
    *((AGE, value) for value in (28_801, 10**6, "120", None, True, MISSING, -1, -0.5)),
    *((ACTION, value) for value in ("Payment Approval", "Account Limit Update", "Account Balance Update", "ERP Simulator Start",
                                    "payment approval", "PAYMENT_APPROVAL", "Payment  Approval", "PaymentApproval", "payment-approval",
                                    "Zahlung.freigeben", "", None, MISSING)),
    *((RISK, value) for value in (0.5, "0.1", None, True, MISSING, -1, -0.01)),
    *((SIGNS, value) for value in (["impossible_travel"], ["?"], "none", None, MISSING)),
    *((DECISION, value) for value in ("BLOCK", "block", None, MISSING)),
]


@pytest.fixture
def ask(fake_embeddings, provider, monkeypatch):
    """Reviews one record as the worker does. Returns its outcome, and how often a model was asked."""
    import main
    monkeypatch.setattr(main, "PAUSE_BEFORE_RETRY", 0)
    provider.answers = [verdict("ALLOW")]

    def reviewed(payload):
        event = f"evt_{uuid.uuid4()}"
        query("INSERT INTO engine.audit_logs (app, event_id, payload) VALUES ('first', %s, %s)", (event, Jsonb({"event_id": event, **payload})), "engine")
        while main.review_next_record():
            pass
        [(outcome,)] = query("SELECT outcome FROM auditor.reviews WHERE event_id = %s", (event,))
        return outcome, len(provider.asked)
    return reviewed


@pytest.mark.parametrize("place, value", STILL_CLEARED)
def test_a_quiet_record_of_a_customer_is_cleared_without_a_model(ask, place, value):
    assert ask(record(place, value)) == ("CLEARED", 0)


@pytest.mark.parametrize("place, value", REVIEWED)
def test_any_other_quiet_record_is_reviewed(ask, place, value):
    outcome, asked = ask(record(place, value))
    assert (outcome, asked) == ("RECOMMENDED", 1)


# --- Records that are too large for a model: the same rule

def large(place=None, value=None):
    changed = record(place, value)
    changed["action_context"]["resource_target"] = "x" * 100_000
    return changed


@pytest.mark.parametrize("place, value", STILL_CLEARED)
def test_a_large_quiet_record_of_a_customer_is_cleared(ask, place, value):
    assert ask(large(place, value)) == ("CLEARED", 0)


@pytest.mark.parametrize("place, value", REVIEWED)
def test_any_other_large_quiet_record_waits_for_a_person(ask, place, value):
    assert ask(large(place, value)) == ("WAITS_FOR_PERSON", 0)


# --- The countries, actions and hours are read from the policies' own text

def test_what_the_policies_name_is_found_in_their_text():
    """A policy that is worded differently must not make a list empty without anybody noticing."""
    from agents.policies import LONG_SESSION, NAMED_ACTIONS, SANCTIONED
    assert SANCTIONED == {"KP", "IR", "SY"}
    assert LONG_SESSION == 28_800
    assert NAMED_ACTIONS == {
        "Payment Approval", "Payment Rejection", "Account Limit Update", "Account Limit Change Request", "Account Balance Update",
        "Limit Request Approval", "User Approval", "User Deactivation", "ERP Simulator Start", "ERP Simulator Stop",
        "ERP Simulator Config Update"}
