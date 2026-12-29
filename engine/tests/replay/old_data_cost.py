"""
How long one round of the hourly job takes with many rows (issue 55). A statement of the engine may take 2 seconds.

By hand, in engine/, with the local stack running: `.venv/bin/python tests/replay/old_data_cost.py`. It takes about a minute, in a database of its own.
With `--queue 800000`: only a waiting queue of that size, as in the review of PR 72. That takes some minutes and about 2 GB of disk.
With `--stays 300000`: a queue of that size that rightly waits, 6,000 old records beside it, and what the index on `event_id` costs a write.
"""

import statistics
import sys
import time
from pathlib import Path

import psycopg
from dotenv import load_dotenv

ENGINE = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ENGINE / "tests"), str(ENGINE)]
import conftest  # noqa: E402
from persistence.deletion import PARTS, REMOVE_OLD  # noqa: E402

NAME = "sentinel_old_data_cost"
ADD = """
    INSERT INTO engine.audit_logs (app, event_id, payload, created_at)
    SELECT 'first', e, jsonb_build_object('event_id', e, 'actor', jsonb_build_object('user_id', {user}, 'session_id', 's' || i % 50),
        'network_context', jsonb_build_object('ip_address', '203.0.113.1'), 'action_context', jsonb_build_object('service', 's', 'details', repeat('x', 800)),
        'sentinel_analysis', jsonb_build_object('decision', '{decision}', 'risk_score', 0.5)), now() - interval '{age}'
    FROM (SELECT i, 'evt_' || gen_random_uuid() AS e FROM generate_series(1, {count}) AS i) AS x"""


def rounds(conn, title):
    """The rounds as the engine calls them, with its limit of 2 seconds."""
    conn.execute("SET statement_timeout = '2s'")
    for part in PARTS:
        took, place = [], 1
        while place:
            begun = time.monotonic()
            place = conn.execute(REMOVE_OLD, {"part": part, "place": place}).fetchone()[0]
            took.append(time.monotonic() - begun)
        print(f"{title}, {part}: {len(took)} rounds, the longest {max(took) * 1000:.0f} ms, together {sum(took):.1f} s", flush=True)
    conn.execute("SET statement_timeout = 0")


def long_queue(conn, count):
    """Half from one user, a quarter from 100 others, a quarter from users who came once. Added without statistics, as after a sudden flood."""
    for part, user in ((2, "'flood'"), (4, "'many' || i % 100"), (4, "'once' || i")):
        conn.execute(ADD.format(count=count // part, user=user, decision="CHALLENGE", age="1 hour"))
    print(f"{count:,} records wait", flush=True)
    rounds(conn, "A long queue")
    print("Left:", conn.execute("SELECT count(*), max(n) FROM (SELECT count(*) AS n FROM auditor.review_queue GROUP BY user_id) AS u").fetchone(),
          "cases:", conn.execute("SELECT count(*), sum(stands_for) FROM auditor.reviews WHERE stands_for IS NOT NULL").fetchone())


def queue_that_stays(conn, count):
    conn.execute(ADD.format(count=count, user=f"'user' || i % {count // 300}", decision="CHALLENGE", age="1 hour"))
    conn.execute(ADD.format(count=6000, user="'old' || i", decision="ALLOW", age="100 days"))
    rounds(conn, f"{count:,} records that stay, 6,000 older than 90 days")
    print("Left:", conn.execute("SELECT count(*) FROM auditor.review_queue").fetchone()[0])
    one, index = ADD.format(count=1, user="'writer'", decision="CHALLENGE", age="0 days"), conn.execute(
        "SELECT pg_get_indexdef('auditor.review_queue_event'::regclass), pg_size_pretty(pg_relation_size('auditor.review_queue_event'))").fetchone()
    took = {True: [], False: []}
    for turn in range(6):
        has_it = turn % 2 == 0
        conn.execute(index[0] if turn and has_it else "SELECT 1" if has_it else "DROP INDEX auditor.review_queue_event")
        conn.execute("CHECKPOINT")
        for _ in range(1000):
            begun = time.monotonic()
            conn.execute(one)
            took[has_it].append((time.monotonic() - begun) * 1000)
    for has_it, times in took.items():
        print(f"One record written, index {has_it}: median {statistics.median(times):.2f} ms, 95% below {statistics.quantiles(times, n=20)[-1]:.2f} ms ({len(times)} writes)")
    print("Size of the index:", index[1])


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
                if len(sys.argv) == 3:
                    {"--queue": long_queue, "--stays": queue_that_stays}[sys.argv[1]](conn, int(sys.argv[2]))
                else:
                    measure(conn)
        finally:
            server.execute(f"DROP DATABASE {NAME} WITH (FORCE)")
