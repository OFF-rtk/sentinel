"""Send the fixed sessions through one engine and write down everything it decided.

Runs in its own process, because two versions of the same modules can't be loaded together:

    python run_engine.py --engine <folder> --storage fake|down|postgres --out result.json

The current folder is where the engine looks for `assets/GeoLite2-City.mmdb`.
"""

import argparse
import contextlib
import contextvars
import hashlib
import json
import logging
import os
import sys
import time
from pathlib import Path

import psycopg

HERE = Path(__file__).resolve().parent
START = 1_770_400_000.0  # the fixed clock starts here
APP_KEY = "only-for-replays-and-in-no-real-setting"
KEY = {"Authorization": f"Bearer {APP_KEY}"}  # v2.1 doesn't look at it


class Clock:
    now = START


def install_fakes(storage, tables):
    """Replace the clock, Redis and (for fakes) the database, before the engine is imported."""
    import fakeredis
    import redis

    memory = fakeredis.FakeServer()
    redis.Redis = lambda connection_pool: fakeredis.FakeRedis(server=memory, decode_responses=True)
    os.environ["REDIS_URL"] = "redis://fake"
    os.environ["SENTINEL_APP_KEY"] = APP_KEY
    time.time = lambda: Clock.now

    if storage != "postgres":
        os.environ.update(
            SUPABASE_URL="http://fake", SUPABASE_KEY="fake",
            DATABASE_URL="postgresql://fake@127.0.0.1:1/fake",
        )
        from fakes import fake_supabase
        sys.modules["supabase"] = fake_supabase(tables, down=storage == "down")


def use_fake_database(storage, tables):
    """This version only: v2.1 has no persistence.database, its fake is the library itself."""
    try:
        from persistence import database
    except ImportError:
        return
    from persistence import apps
    apps._serving = contextvars.ContextVar("app", default=apps.App("first"))  # for what is prepared outside of a request
    sys.modules.pop("supabase", None)
    if storage != "postgres":
        from fakes import FakeDatabase
        fake = FakeDatabase(tables, down=storage == "down")
        database.Database.execute = lambda self, sql, params: fake.execute(sql, params)
        # Also with the database "down": it knew the key less than a minute ago. Without that every answer would be a 503
        database.Database.execute_for_no_app = lambda self, sql: [{"key_hash": hashlib.sha256(APP_KEY.encode()).digest(), **vars(apps.App("first"))}]
    else:
        with psycopg.connect(os.environ["OWNER_DATABASE_URL"]) as conn:
            conn.execute("DELETE FROM engine.app_keys WHERE key_hash = %s", (hashlib.sha256(APP_KEY.encode()).digest(),))
            conn.execute("SELECT engine.add_key('first', %s)", (hashlib.sha256(APP_KEY.encode()).digest(),))


def read_postgres(tables):
    """What Postgres really holds. Read with the owner's login: the engine's can't read the audit log."""
    from psycopg.rows import dict_row

    with psycopg.connect(os.environ["OWNER_DATABASE_URL"], row_factory=dict_row) as conn:
        for table, order in (("user_context", "user_id"), ("user_behavior_models", "user_id"), ("audit_logs", "id")):
            tables[table] = conn.execute(f"SELECT * FROM engine.{table} ORDER BY {order}").fetchall()


def start_session(repo, steps):
    """
    This version only: v2.1 makes a session from the first batch. The name stays, so that records can be compared.
    
    The laptop of an honest person was proven on an earlier day. No session here gets a proof, because that would answer everything
    in its first 5 minutes.
    """
    if not hasattr(repo, "start_session"):
        return
    from persistence import repository
    from sessions import HONEST
    
    body = steps[0]["body"]
    user = body.get("user_id") or body["request_context"]["user_id"]
    if user in HONEST and hasattr(repository, "SAVE_DEVICE"):
        with contextlib.suppress(psycopg.Error):  # in the run without a database nothing is kept
            repository.SentinelStateRepository().save_known_device(user, "laptop")
    devices = [(s["body"].get("client_fingerprint") or {}).get("device_id") for s in steps if s["path"] == "/evaluate"]
    repo.start_session(body["session_id"], user, (devices or [None])[0])


def train_account(orchestrator):
    """Give one account both of its models, saved and loaded through the engine's own storage."""
    from core.models import KeyboardAnomalyModel
    from core.processors import KeyboardProcessor
    from core.schemas.inputs import KeyboardEvent
    from persistence.model_store import ModelType
    from sessions import TRAINED_USER, keyboard_recording

    processor = KeyboardProcessor()
    windows = [w for e in keyboard_recording() if (w := processor.process_event(KeyboardEvent(**e)))]

    for model_type in ModelType:
        for part in (windows[:60], windows[60:120], windows[120:]):
            def learn(model, part=part):
                for window in part:
                    model.learn_one(window)

            orchestrator.model_store.learn_with_retry(
                TRAINED_USER, model_type, learn, KeyboardAnomalyModel, len(part)
            )


def decide_around_the_limits(orchestrator, client, at):
    """
    Real /evaluate calls with a chosen mouse score, in steps of 0.01 around each of the six limits, so that a limit
    moved by 0.01 or more changes an answer. The sessions alone leave gaps between their scores.
    """
    from dataclasses import asdict, replace

    from persistence.session_repository import MouseState, SessionState
    from sessions import TRAINED_USER, Session

    answers = []
    for limits, mode, trust, middles in (
        ("normal", "NORMAL", 0.0, (56, 94)),  # the mouse counts for 0.9 here: 0.50 and 0.85
        ("challenge", "CHALLENGE", 0.0, (40, 75)),
        ("trusted", "CHALLENGE", 0.9, (60, 92)),
    ):
        for hundredths in [m + step for m in middles for step in range(-3, 4)]:
            at += 90_000 if hasattr(orchestrator.repo, "start_session") else 301  # a ban or block from the case before no longer counts
            Clock.now = START + at
            name = f"limits-{limits}-{hundredths}"
            repo = orchestrator.repo
            step = Session(name, TRAINED_USER, at).evaluate().steps[0]
            start_session(repo, [step])
            started = repo.get_session(name) or SessionState()
            repo._save_session(name, replace(started, mode=mode, trust_score=trust, last_strike_decay_ts=Clock.now * 1000))
            repo.client.set(repo._mouse_key(name), json.dumps(asdict(MouseState(last_score=hundredths / 100, total_clicks=1))))
            answers.append([limits, hundredths, client.post(step["path"], json=step["body"]).json()])
    return answers


def comparable_log(entry):
    """An audit record without what differs on every run: random IDs and the real time."""
    entry = json.loads(json.dumps(entry))
    del entry["event_id"], entry["timestamp"], entry["actor"]["session_age_seconds"]
    if "eval" not in entry["correlation_id"]:
        del entry["correlation_id"]
    return entry


def main():
    args = argparse.ArgumentParser()
    args.add_argument("--engine", required=True)
    args.add_argument("--storage", choices=["fake", "down", "postgres"], required=True)
    args.add_argument("--out", required=True)
    args = args.parse_args()

    sys.path[:0] = [args.engine, str(HERE)]
    tables = {}
    install_fakes(args.storage, tables)
    use_fake_database(args.storage, tables)

    import main as engine
    from fastapi.testclient import TestClient
    from persistence.audit_logger import AuditLogger
    from sessions import all_sessions

    logging.disable(logging.CRITICAL)

    logs = []
    build = AuditLogger._build_entry

    def build_and_keep(self, payload, result):
        entry = build(self, payload, result)
        logs.append(comparable_log(entry))
        return entry

    AuditLogger._build_entry = build_and_keep

    answers = []
    with TestClient(engine.app, raise_server_exceptions=False, headers=KEY) as client:
        with contextlib.suppress(psycopg.Error):  # in the run without a database nothing is kept
            train_account(engine.state.orchestrator)
        for name, steps in all_sessions().items():
            Clock.now = START + steps[0]["at"]
            start_session(engine.state.repo, steps)
            for step in steps:
                Clock.now = START + step["at"]
                reply = client.post(step["path"], json=step["body"])
                body = reply.json() if reply.content else None
                answers.append([name, step["path"], reply.status_code, body])
        limits = decide_around_the_limits(engine.state.orchestrator, client, step["at"])

    if args.storage == "postgres":
        read_postgres(tables)
    models = sorted(
        [r["user_id"], r["model_type"], r["feature_window_count"], r["model_version"], r["checksum"]]
        for r in tables.get("user_behavior_models", [])
    )
    contexts = sorted(
        [r["user_id"], r["proven_devices"] if "proven_devices" in r else r["known_devices"]]
        for r in tables.get("user_context", [])
    )
    stored_logs = [
        [r["event_id"] == r["payload"]["event_id"], comparable_log(r["payload"])]
        for r in tables.get("audit_logs", [])
    ]
    Path(args.out).write_text(json.dumps({
        "answers": answers, "limits": limits, "logs": logs, "stored_logs": stored_logs,
        "models": models, "contexts": contexts,
    }))


if __name__ == "__main__":
    main()
