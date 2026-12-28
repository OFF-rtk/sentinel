"""Does the auditor find the policies that decide a record? With the real embedding model, which runs here: no key, nothing is sent.

    EMBEDDING_MODEL=<folder or name of the model> auditor/api/.venv/bin/pytest -s eval/auditor/tests/test_policy_search.py
"""

import itertools
import math
import os
import re
import sys
from collections import Counter

import pytest

import cases as tool
from conftest import REPO
from test_cases import PLAIN, rules_against


pytestmark = pytest.mark.skipif("EMBEDDING_MODEL" not in os.environ, reason="needs the embedding model: set EMBEDDING_MODEL")

ACTIONS = ("Payment Approval", "Payment Rejection", "Account Limit Update", "Account Limit Change Request", "Account Balance Update",
           "Limit Request Approval", "Limit Request Rejection", "User Approval", "User Rejection", "User Deactivation", "ERP Simulator Start",
           "ERP Simulator Stop", "ERP Simulator Config Update", "Login", "Withdrawal")
SIGNS = ([], ["impossible_travel"], ["infra_mismatch"], ["policy_violation"], ["impossible_travel", "infra_mismatch"],
         ["impossible_travel", "keystroke_anomaly_0.90_confidence_1.00"], ["mouse_teleportation_1.00"])


@pytest.fixture(scope="module")
def search():
    """The numbers of the policies that a record's review shows, or None when it needs no review."""
    sys.path.insert(0, str(REPO / "auditor" / "api"))
    from agents.intel import NEAREST_POLICY
    from agents.policies import POLICIES
    from agents.triage import brain_triage
    from agents.utils import Embeddings
    most = int(re.findall(r"LIMIT (\d+)", NEAREST_POLICY)[0])
    model = Embeddings(os.environ["EMBEDDING_MODEL"])
    vectors = dict(zip([p.metadata["policy_id"] for p in POLICIES], model.embed_documents([p.page_content for p in POLICIES]), strict=True))
    near: dict[str, set[str]] = {}

    def nearest(term):
        """The same rule as in the database: agents/intel.py."""
        if term not in near:
            asked = model.embed_query(term)
            like = {name: sum(a * b for a, b in zip(asked, v, strict=True)) / (math.hypot(*asked) * math.hypot(*v)) for name, v in vectors.items()}
            near[term] = {name for name in sorted(like, key=like.__getitem__, reverse=True)[:most] if like[name] > 0.3}
        return near[term]

    def found(record):
        plan = brain_triage(record)
        return None if plan["status"] == "SAFE" else set().union(*map(nearest, plan["search_terms"]))
    return found


def deciding(record):
    """Those that forbid the record and leave no choice."""
    details, action = record["action_context"]["details"], record["action_context"]["action_type"]
    many = details.get("actions_last_10_minutes", 0) > 5 and details.get("amount", 0) > 10_000 and action in ("Payment Approval", "Payment Rejection")
    return {*rules_against(record), *(["TREASURY-07"] if many else [])}


def measure(search, records):
    wanted, missed, shown, cleared = Counter(), Counter(), [], 0
    for name, record in records:
        got = search(record)
        if got is None:  # cleared before the search: right only when no policy forbids it (issue 37)
            cleared += 1
            missed.update((policy, f"cleared: {name}") for policy in deciding(record))
            continue
        shown.append(len(got))
        wanted.update(deciding(record))
        missed.update((policy, name) for policy in deciding(record) - got)
    print(f"\n{cleared} records cleared without a search, {len(shown)} reviewed: a policy decides {wanted.total()} times, missed {missed.total()} times; "
          f"{sum(shown) / len(shown):.1f} policies shown on average, {max(shown)} at most. {dict(sorted(wanted.items()))}", file=sys.stderr)
    return missed


def test_every_policy_that_decides_a_case_is_found(search):
    assert not measure(search, [(case.id, case.record) for case in PLAIN])


def combinations():
    """Records that aren't the cases: the search was shaped on those (P-057)."""
    base = tool.copy.deepcopy(next(c for c in PLAIN if c.record["network_context"]["geo_location"]["country"] == "NL").record)
    moments = ("2026-11-04T11:06:00+00:00", "2026-11-04T03:06:00+00:00", "2026-11-07T11:06:00+00:00")
    amounts = ({}, {"amount": 400, "currency": "USD"}, {"amount": 14_200, "currency": "USD", "actions_last_10_minutes": 7}, {"amount": 60_000, "currency": "USD"})
    for action, role, country, details, at, signs, risk, proof in itertools.product(
            ACTIONS, ("treasurer", "treasury_admin", "customer"), ("NL", "US", "IR", "KP", "SY"), amounts, moments, SIGNS, (0.3, 0.8, 0.86, 1.0),
            ("verified", "not_verified")):
        base["action_context"].update(action_type=action, details=details)
        base["actor"].update(role=role, session_age_seconds=3420)
        base["network_context"]["geo_location"]["country"] = country
        base["timestamp"] = at
        base["sentinel_analysis"].update(anomaly_vectors=signs, risk_score=risk, decision="CHALLENGE")
        base["security_enforcement"]["mfa_status"] = proof
        yield f"{action}, {signs}", base


def test_every_policy_that_decides_another_record_is_found(search):
    missed = measure(search, combinations())
    assert not missed, missed.most_common(12)
