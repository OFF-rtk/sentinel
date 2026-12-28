"""The records that this engine writes when ordinary customers use an app. The auditor's tests count what a review of them costs.

    PYTHONHASHSEED=0 .venv/bin/python tests/replay/ordinary_use.py > ../eval/auditor/engine-records.json     # from engine/

Storage is in memory and the clock is fixed. The typing is one person's recording, the mouse and the taps are made up: examples, no rates.
"""

import json
import logging
import random
import sys
from datetime import datetime
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[2]), str(Path(__file__).parent)]
import run_engine  # noqa: E402
import sessions  # noqa: E402
import visits  # noqa: E402

HOUR, DAY = 3600, 86_400
AMSTERDAM, NEW_YORK = ("NL", 52.37, 4.90), ("US", 40.71, -74.01)
records: list[dict] = []


class Customer:
    """One person with one device. `place` is where the location file puts their address."""
    place = AMSTERDAM

    def __init__(self, client, name, device="laptop", touch=False):
        self.client, self.name, self.device, self.touch, self.rng = client, name, device, touch, random.Random(name)
        self.keys = sessions.keyboard_recording()

    def move(self, visit, clicks=2):
        for _ in range(clicks):
            events = visits.curve(self.rng)
            visit.send("mouse", events[-1:] if self.touch else events)  # a tap is a click without movement
            run_engine.Clock.now += 3

    def ask(self, visit, use, action, proven=False):
        body = sessions.Session(visit.id, self.name, 0, device=self.device, role="customer").evaluate().steps[0]["body"]
        body.update(session_start_time=visit.started, mfa_status="verified" if proven else "not_verified")
        body["business_context"].update(service="payouts", action_type=action)
        before = len(visits.tables["audit_logs"])
        reply = visit.post("/evaluate", body)
        assert reply.status_code == 200, reply.text
        for row in visits.tables["audit_logs"][before:]:
            kept = {key: value for key, value in row["payload"].items() if key not in ("event_id", "correlation_id")}  # new in every run
            kept["actor"]["session_id"] = f"{self.name}-{visit.started:.0f}"
            records.append({"use": use, "step": f"{action}{' after the code' if proven else ''}", "record": kept})
        return reply.json()["decision"]

    def visit(self, use, typed=140, actions=("Login", "Withdrawal")):
        """Log in and take money out. When Sentinel asks for a code, they type it, and the app asks again."""
        Customer.now = self
        visit, proven = visits.Visit(self.client, self.name, self.device), False
        visit.started = run_engine.Clock.now * 1000
        for action in actions:
            if typed:
                start = self.rng.randrange(0, len(self.keys) - typed, 2)
                visit.send("keyboard", self.keys[start:start + typed])
            self.move(visit)
            if self.ask(visit, use, action, proven) == "CHALLENGE":
                run_engine.Clock.now += 25
                visit.prove()
                proven = True
                assert self.ask(visit, use, action, proven) == "ALLOW"
            run_engine.Clock.now += 20
        run_engine.Clock.now += 12 * HOUR


def run(client):
    regular = Customer(client, "regular")
    regular.visit("a first login with a code")
    regular.visit("a second visit")
    for _ in range(18):
        regular.visit("visits 3 to 20")
    regular.place = NEW_YORK
    run_engine.Clock.now -= 11 * HOUR
    regular.visit("a VPN")

    phone = Customer(client, "touch", "phone", touch=True)
    phone.visit("a touch screen, first login")
    phone.visit("a touch screen, second visit")

    manager = Customer(client, "manager")
    manager.visit("a password manager, first login", typed=0)
    manager.visit("a password manager, second visit", typed=0)

    owner = Customer(client, "strict")
    owner.visit("a first login with a code")
    stranger = visits.Visit(client, "strict")
    stranger.send("mouse", sessions._line(60, 10, 10))
    assert stranger.ask()["decision"] == "BLOCK"  # somebody else, who names the owner's device
    owner.visit("a strict device")


def write():
    run_engine.install_fakes("fake", visits.tables)
    run_engine.use_fake_database("fake", visits.tables)
    import main as engine
    from fastapi.testclient import TestClient
    from persistence import audit_logger

    class FixedClock(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls.fromtimestamp(run_engine.Clock.now, tz)

    audit_logger.datetime = FixedClock
    logging.disable(logging.CRITICAL)
    with TestClient(engine.app, raise_server_exceptions=False, headers=run_engine.KEY) as client:
        engine.state.orchestrator.context_processor._resolve_ip = lambda ip: {
            "country": Customer.now.place[0], "city": "unknown", "coords": Customer.now.place[1:]}
        engine.state.audit_logger._resolve_ip = lambda ip: dict(zip(("country", "lat", "lng"), Customer.now.place), city="unknown")
        run(client)
    return records


if __name__ == "__main__":
    print(json.dumps(write(), indent=1))
