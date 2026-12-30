"""
What a question costs in Postgres, in two versions of Sentinel: round trips and time (issue 44, the price of the second check).

    python tests/replay/question_cost.py <a folder with the old version> <a folder with the new one>

Needs ADMIN_DATABASE_URL and REDIS_URL of the local stack, and nothing else that keeps the computer busy. Each version gets a database of its own,
built by its own migrations. They take turns, so that both see the same computer.
"""

import hashlib
import importlib.util
import inspect
import json
import os
import random
import secrets
import statistics
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit

import psycopg

USERS, QUESTIONS, ROUNDS = 40, 5, 4


def typing(seed, keys=60):
    rng, at, events = random.Random(seed), time.time() * 1000 - keys * 250, []
    for _ in range(keys):
        key, hold = rng.choice("abcdefghijklmnopqrstuvwxyz "), max(40, rng.gauss(95, 18))
        events += [{"key": key, "event_type": "DOWN", "timestamp": at}, {"key": key, "event_type": "UP", "timestamp": at + hold}]
        at += hold + max(20, rng.gauss(110, 40))
    return events


def ask_all():
    """In one version's own process: prints the round trips and the milliseconds of each question."""
    folder = Path(sys.argv[2])
    sys.path.insert(0, str(folder / "engine"))
    from fastapi.testclient import TestClient
    from main import app

    trips, execute = [], psycopg.Connection.execute
    psycopg.Connection.execute = lambda self, *args, **more: trips.append(1) or execute(self, *args, **more)
    found = []
    with TestClient(app, headers={"Authorization": f"Bearer {os.environ['SENTINEL_APP_KEY']}"}) as client:
        for user in range(USERS + 2):
            name = f"cost_{user}"
            session = client.post("/sessions", json={"user_id": name, "device_id": "laptop"}).json()["session_id"]
            client.post("/stream/keyboard", json={"session_id": session, "user_id": name, "batch_id": 1, "events": typing(user)}).raise_for_status()
            for question in range(QUESTIONS):
                body = {"session_id": session, "role": "customer", "mfa_status": "verified", "session_start_time": time.time() * 1000 - 60_000,
                        "client_fingerprint": {"device_id": "laptop"}, "business_context": {"service": "payouts", "action_type": "withdraw",
                                                                                           "resource_target": "demo_account"},
                        "request_context": {"user_id": name, "ip_address": "192.0.2.1", "endpoint": "/withdraw", "method": "POST", "user_agent": "Mozilla/5.0 (X11; Linux) Firefox/140"},
                        "eval_id": f"cost_{secrets.token_hex(6)}"}
                trips.clear()
                begun = time.perf_counter()
                answer = client.post("/evaluate", json=body)
                took = (time.perf_counter() - begun) * 1000
                assert answer.status_code == 200, answer.text
                if user >= 2:  # the first ones open connections
                    found.append((question == 0, len(trips), took))
    print("FOUND" + json.dumps(found))


def compare(folders):
    owner = os.environ["ADMIN_DATABASE_URL"]
    results, names = {f: [] for f in folders}, []
    with psycopg.connect(owner, autocommit=True) as conn:
        conn.execute("SELECT pg_advisory_lock(44)")
        try:
            for turn in range(ROUNDS):
                for folder in folders if turn % 2 else folders[::-1]:
                    name, key = f"sentinel_cost_{secrets.token_hex(4)}", secrets.token_hex(24)
                    names.append(name)
                    conn.execute(f"CREATE DATABASE {name}")
                    address = urlsplit(owner)._replace(path=f"/{name}").geturl()
                    spec = importlib.util.spec_from_file_location("migrate", Path(folder) / "db" / "migrate.py")
                    module = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(module)
                    apps = "first_key" in inspect.signature(module.migrate).parameters
                    module.migrate(address, {}, **({"first_key": hashlib.sha256(key.encode()).digest()} if apps else {}))
                    if apps:
                        with psycopg.connect(address) as new:
                            new.execute("SELECT engine.set_limits('first', 100000, 100000, 100000)")
                    login = urlsplit(address)
                    login = login._replace(netloc=f"sentinel_engine:{os.environ['ENGINE_DB_PASSWORD']}@{login.hostname}:{login.port}").geturl()
                    done = subprocess.run([sys.executable, __file__, "--one", str(Path(folder).resolve())], capture_output=True, text=True, timeout=120,
                                          env={**os.environ, "DATABASE_URL": login, "SENTINEL_APP_KEY": key})
                    lines = [line for line in done.stdout.splitlines() if line.startswith("FOUND")]
                    if not lines:
                        sys.exit(done.stderr[-2000:])
                    results[folder] += json.loads(lines[0][5:])
        finally:
            for name in names:
                conn.execute(f"DROP DATABASE IF EXISTS {name} WITH (FORCE)")
    print("| Version | Question | Questions | Round trips to Postgres | Median ms | 95 of 100 within ms |\n|---|---|---|---|---|---|")
    for label, folder in zip(("before", "after"), folders, strict=True):
        for first in (True, False):
            rows = [(trips, took) for f, trips, took in results[folder] if f == first]
            times = sorted(took for _, took in rows)
            print(f"| {label} | {'first of a session' if first else 'later'} | {len(rows)} | {statistics.mean(t for t, _ in rows):.1f} | "
                  f"{statistics.median(times):.1f} | {times[int(len(times) * 0.95)]:.1f} |")


if __name__ == "__main__":
    ask_all() if sys.argv[1] == "--one" else compare(sys.argv[1:3])
