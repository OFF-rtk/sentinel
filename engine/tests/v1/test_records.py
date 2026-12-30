"""What the auditor gets of /v1. The records are kept in assets/v1_records.json, and eval/auditor/tests/test_v1_records.py asks the auditor's own
rules about them: it runs with the auditor's packages, this test with the engine's (D-072, D-074)."""

import json
import os

import pytest

from conftest import REPO
from main import state
from tests.v1.helpers import ANNA, SETTINGS, Visit, action

pytestmark = [pytest.mark.usefixtures("local_stack"), pytest.mark.integration]

FILE = REPO / "engine" / "tests" / "assets" / "v1_records.json"


def comparable(record):
    """Without what differs on every run."""
    record = json.loads(json.dumps(record))
    del record["event_id"], record["correlation_id"], record["timestamp"], record["actor"]["session_id"], record["actor"]["session_age_seconds"]
    record["action_context"]["service"] = "shop"
    return record


def test_the_kept_records_are_those_the_engine_writes(shop, monkeypatch):
    """Changed on purpose? Run this test once with WRITE_RECORDS=1, and then the auditor's."""
    for part in (state.audit_logger, state.orchestrator.context_processor):
        monkeypatch.setattr(part, "geoip", None)  # the same on a computer that has the location file
    shop.use({"actions": {**SETTINGS["actions"], "language": action("relaxed", proofs=("email", "code", "passkey"))}})
    visit = Visit(shop).like_a_person()
    visit.ask("login")
    visit.prove().ask("login")
    visit.log_in().like_a_person(seed=2).ask("withdraw", details={"amount": 250, "currency": "EUR"})
    visit.ask("withdraw", role="staff")
    Visit(shop).like_a_person().ask("login", user=None)
    shop.owner.execute("DELETE FROM engine.user_context WHERE app = %s", (shop.name,))
    thief = Visit(shop, ANNA).like_a_person()
    thief.ask("withdraw")
    thief.prove(proof="email").ask("language")
    thief.ask("withdraw")
    names = ("login on a new device", "the same login after a code", "a customer withdraws", "staff withdraws", "login with an unknown name",
             "withdrawal on a new device", "a small action after a weak proof", "withdrawal after a weak proof")
    records = dict(zip(names, map(comparable, shop.records()), strict=True))
    if os.environ.get("WRITE_RECORDS"):
        FILE.write_text(json.dumps(records, indent=1) + "\n")
    assert records == json.loads(FILE.read_text())
