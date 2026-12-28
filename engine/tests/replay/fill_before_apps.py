"""
Made tests/assets/before_apps.sql.gz: what the engine and the auditor of bea88d2 (M1, one app) leave in the database.

It ran once, in engine/ of that commit, and can't run in a version that knows apps. test_update.py loads its result. All of it is made up.

    DATABASE_URL=<engine's login> OWNER_DATABASE_URL=<owner> AUDITOR_DATABASE_URL=<auditor> REDIS_URL=... SENTINEL_APP_KEY=... \\
        PYTHONPATH=. python tests/replay/fill_before_apps.py
    pg_dump --data-only --inserts --schema=engine --schema=auditor <the database> | gzip -9n > tests/assets/before_apps.sql.gz
"""

import os
import random
import time

import psycopg
from fastapi.testclient import TestClient
from psycopg.types.json import Jsonb

from main import app


def typing(keys, seed):
    rng, at, events = random.Random(seed), time.time() * 1000 - keys * 250, []
    for _ in range(keys):
        key, hold = rng.choice("abcdefghijklmnopqrstuvwxyz "), max(40, rng.gauss(95, 18))
        events += [{"key": key, "event_type": "DOWN", "timestamp": at}, {"key": key, "event_type": "UP", "timestamp": at + hold}]
        at += hold + max(20, rng.gauss(110, 40))
    return events


def straight_line():
    at = time.time() * 1000 - 5000
    events = [{"x": 100 + i * 10, "y": 100 + i * 10, "event_type": "MOVE", "timestamp": at + i * 10} for i in range(60)]
    return [*events, {**events[-1], "event_type": "CLICK", "timestamp": at + 1000}]


def ask(client, session, user):
    return client.post("/evaluate", json={
        "session_id": session, "role": "customer", "mfa_status": "verified", "session_start_time": time.time() * 1000 - 60_000,
        "client_fingerprint": {"device_id": "laptop"},
        "request_context": {"ip_address": "203.0.113.10", "user_agent": "Mozilla/5.0 (X11; Linux x86_64) Firefox/140.0", "endpoint": "/withdraw",
                            "method": "POST", "user_id": user},
        "business_context": {"service": "payouts", "action_type": "withdraw", "resource_target": "demo_account", "transaction_details": {}},
    }).json()["decision"]


def main():
    with TestClient(app, headers={"Authorization": f"Bearer {os.environ['SENTINEL_APP_KEY']}"}) as client:
        def start(user):
            return client.post("/sessions", json={"user_id": user, "device_id": "laptop"}).json()["session_id"]

        session, said = start("old_owner"), []
        client.post(f"/sessions/{session}/proof", json={"user_id": "old_owner"}).raise_for_status()
        client.post("/stream/keyboard", json={"session_id": session, "user_id": "old_owner", "batch_id": 1, "events": typing(145, 1)}).raise_for_status()
        said.append(ask(client, session, "old_owner"))
        robot = start("old_robot")
        client.post("/stream/mouse", json={"session_id": robot, "user_id": "old_robot", "batch_id": 1, "events": straight_line()}).raise_for_status()
        said += [ask(client, robot, "old_robot"), ask(client, start("old_stranger"), "old_stranger")]
        assert said == ["ALLOW", "BLOCK", "CHALLENGE"], said
    with psycopg.connect(os.environ["OWNER_DATABASE_URL"]) as conn:  # the stranger's record stays in the queue
        [event] = conn.execute("DELETE FROM auditor.review_queue WHERE user_id = 'old_robot' RETURNING event_id").fetchone()
        conn.execute("DELETE FROM auditor.review_queue WHERE user_id = 'old_owner'")
    with psycopg.connect(os.environ["AUDITOR_DATABASE_URL"]) as conn:  # as agents/utils.py and agents/reviews.py write it
        conn.execute("INSERT INTO auditor.agent_traces (event_id, agent_role, status, output) VALUES (%s, 'TRIAGE', 'COMPLETED', %s)",
                     (event, Jsonb({"risk": "HIGH"})))
        conn.execute("INSERT INTO auditor.reviews (event_id, user_id, engine_decision, outcome, recommendation, reason) "
                     "VALUES (%s, 'old_robot', 'BLOCK', 'RECOMMENDED', 'BLOCK', 'made up')", (event,))


if __name__ == "__main__":
    main()
