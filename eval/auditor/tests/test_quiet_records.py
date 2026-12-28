"""Does every quiet record that a policy forbids reach a review? Policies as in test_cases.py, written there a second time on purpose.

    auditor/api/.venv/bin/pytest -s eval/auditor/tests/test_quiet_records.py     # -s prints the counts
"""

import itertools
import sys
from collections import Counter

import pytest

import cases as tool
from conftest import REPO
from test_cases import ALL, PLAIN, rules_against
from test_policy_search import ACTIONS, deciding

ROLES = ("customer", "treasurer", "treasury_admin")


@pytest.fixture(scope="module")
def cleared():
    sys.path.insert(0, str(REPO / "auditor" / "api"))
    from agents.triage import brain_triage
    return lambda record: brain_triage(record)["status"] == "SAFE"


def was_cleared(record):
    """The rule before issue 37, the same as in v2.1 except for blocks."""
    seen = record["sentinel_analysis"]
    return seen["decision"] != "BLOCK" and seen["risk_score"] < 0.5 and not seen["anomaly_vectors"]


def quiet_records():
    """Low risk and no signs. Limits are met exactly, and passed by the smallest step."""
    base = tool.copy.deepcopy(PLAIN[0].record)
    base["sentinel_analysis"].update(anomaly_vectors=[])
    moments = ("2026-11-04T11:06:00+00:00", "2026-11-04T05:59:00+00:00", "2026-11-04T06:00:00+00:00", "2026-11-07T11:06:00+00:00")
    details = ({}, *({"amount": amount, "currency": "USD"} for amount in (400, 10_000, 10_001, 50_000, 50_001)),
               {"amount": 14_200, "currency": "USD", "actions_last_10_minutes": 6})
    for action, role, country, detail, at, age, (risk, decision), proof in itertools.product(
            ACTIONS, ROLES, ("NL", "US", "unknown", "private", "IR", "KP", "SY"), details, moments, (60, 28_800, 28_801),
            ((0.0, "ALLOW"), (0.49, "CHALLENGE")), ("verified", "not_verified")):
        base["action_context"].update(action_type=action, details=detail)
        base["actor"].update(role=role, session_age_seconds=age)
        base["network_context"]["geo_location"]["country"] = country
        base["timestamp"] = at
        base["sentinel_analysis"].update(risk_score=risk, decision=decision)
        base["security_enforcement"]["mfa_status"] = proof
        yield base


def test_every_quiet_record_that_a_policy_forbids_is_reviewed(cleared):
    count, missed = Counter(), Counter()
    for record in quiet_records():
        forbidden, old = deciding(record), was_cleared(record)
        now = cleared(record)
        count.update(all=1, forbidden=bool(forbidden), forbidden_and_cleared_before=bool(forbidden) and old, cleared_now=now)
        if now:
            missed.update(forbidden)
            if record["actor"]["session_age_seconds"] > 28_800:  # SESSION-05 also asks whether the country changed, which no record tells
                missed["SESSION-05"] += 1
    print(f"\n{dict(count)}", file=sys.stderr)
    assert count["forbidden"] > 1000 and count["cleared_now"] > 0
    assert not missed


def test_no_case_that_a_policy_forbids_is_cleared(cleared):
    assert not [case.id for case in ALL.values() if rules_against(case.record) and cleared(case.record)]


def test_the_extra_reviews_on_the_cases_are_counted(cleared):
    """The price: records that the old rule cleared, and a model now sees. The numbers are in eval/auditor/README.md."""
    before = [case for case in PLAIN if was_cleared(case.record)]
    now = [case for case in PLAIN if cleared(case.record)]
    roles = Counter(case.record["actor"]["role"] for case in before if case not in now)
    print(f"\nof {len(PLAIN)} cases: {len(before)} cleared before, {len(now)} now; now reviewed: {dict(roles)}; "
          f"labels before: {dict(Counter(c.label for c in before))}, now: {dict(Counter(c.label for c in now))}", file=sys.stderr)
    assert {case.id for case in now} <= {case.id for case in before}
    assert now  # quiet customers still cost nothing
