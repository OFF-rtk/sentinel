"""What does the auditor do with records that came through /v1? The records are the engine's own: engine/tests/v1/test_records.py compares them with
what it writes. Only the rules without a model are asked.

    auditor/api/.venv/bin/pytest eval/auditor/tests/test_v1_records.py
"""

import json
import sys

import pytest

from conftest import REPO

RECORDS = json.loads((REPO / "engine" / "tests" / "assets" / "v1_records.json").read_text())
CLEARED = {"the same login after a code", "a customer withdraws", "a small action after a weak proof"}  # quiet, a customer, and no policy names the action (D-072)
SETTLED_BY_CODE = {"login on a new device", "login with an unknown name"}  # if a code was proven, which the auditor asks the database (D-074)


@pytest.fixture(scope="module")
def triage():
    sys.path.insert(0, str(REPO / "auditor" / "api"))
    from agents import triage
    return triage


def full(name):
    """With what every record has and the file leaves out, because it differs each time."""
    record = json.loads(json.dumps(RECORDS[name]))
    record.update(event_id="evt_1", correlation_id="corr_1", timestamp="2026-11-04T11:06:00+00:00")
    record["actor"].update(session_id="ses_1", session_age_seconds=60)
    return record


@pytest.mark.parametrize("name", RECORDS)
def test_who_is_cleared(triage, name):
    record = full(name)
    assert triage.is_harmless(record) == (name in CLEARED)
    assert triage.is_settled_by_code(record) == (name in SETTLED_BY_CODE)


@pytest.mark.parametrize("name", CLEARED)
def test_the_same_from_staff_is_reviewed(triage, name):
    record = full(name)
    record["actor"]["role"] = "staff"
    assert not triage.is_harmless(record)
