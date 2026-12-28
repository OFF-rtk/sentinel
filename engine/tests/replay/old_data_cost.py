"""
How long one round of the hourly job takes with many rows (issue 55). A statement of the engine may take 2 seconds.

By hand, in engine/, with the local stack running: `.venv/bin/python tests/replay/old_data_cost.py`. It takes about a minute, in a database of its own.
"""

import sys
import time
from pathlib import Path

import psycopg
from dotenv import load_dotenv

ENGINE = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ENGINE / "tests"), str(ENGINE)]
import conftest  # noqa: E402

NAME = "sentinel_old_data_cost"
ADD = """
    INSERT INTO engine.audit_logs (app, event_id, payload, created_at)
    SELECT 'first', e, jsonb_build_object('event_id', e, 'actor', jsonb_build_object('user_id', {user}, 'session_id', 's' || i % 50),
        'network_context', jsonb_build_object('ip_address', '203.0.113.1'), 'action_context', jsonb_build_object('service', 's', 'details', repeat('x', 800)),
        'sentinel_analysis', jsonb_build_object('decision', '{decision}', 'risk_score', 0.5)), now() - interval '{age}'
    FROM (SELECT i, 'evt_' || gen_random_uuid() AS e FROM generate_series(1, {count}) AS i) AS x"""


def rounds(conn, title):
    took, done = [], 1
    while done:
        begun = time.monotonic()
        done = conn.execute("SELECT engine.remove_old_data(500)").fetchone()[0]
        took.append(time.monotonic() - begun)
    print(f"{title}: {len(took)} rounds, the longest {max(took) * 1000:.0f} ms, together {sum(took):.1f} s", flush=True)


def measure(conn):
    def add(count, user, decision, age):
        conn.execute(ADD.format(count=count, user=user, decision=decision, age=age))
    add(100_000, "'user' || i % 2000", "ALLOW", "10 days")
    conn.execute("INSERT INTO engine.user_context (app, user_id, updated_at) SELECT 'first', 'user' || i, now() - interval '100 days' FROM generate_series(1, 25000) i")
    conn.execute("VACUUM ANALYZE")
    rounds(conn, "100,000 records, 25,000 old profiles of which 2,000 users still come")
    rounds(conn, "Nothing to do")
    conn.execute("UPDATE engine.user_context SET updated_at = now() - interval '100 days'")
    add(50_000, "'user' || i % 50", "ALLOW", "9 days")
    rounds(conn, "2,000 old profiles, 50 of them with 1,050 records")
    add(5_000, "'heavy'", "ALLOW", "1 day")
    add(300, "'heavy'", "CHALLENGE", "1 hour")
    conn.execute("SELECT set_config('sentinel.app', 'first', false)")
    conn.execute("SELECT engine.forget_user('first', 'heavy')")
    rounds(conn, "Deleting a user with 5,300 records")
    add(6_000, "'flood'", "CHALLENGE", "1 minute")
    rounds(conn, "6,000 records of one user that wait")
    add(6_000, "'old' || i", "ALLOW", "100 days")
    rounds(conn, "6,000 records older than 90 days")


if __name__ == "__main__":
    load_dotenv(ENGINE.parent / ".env")
    owner = conftest.local_address("ADMIN_DATABASE_URL")
    with psycopg.connect(owner, autocommit=True) as server:
        server.execute(f"DROP DATABASE IF EXISTS {NAME} WITH (FORCE)")
        server.execute(f"CREATE DATABASE {NAME}")
        try:
            address = conftest.with_database(owner, NAME)
            conftest.load_migrate().migrate(address, {})
            with psycopg.connect(address, autocommit=True) as conn:
                measure(conn)
        finally:
            server.execute(f"DROP DATABASE {NAME} WITH (FORCE)")
