"""0022 is applied while the auditor of the version before still works and the engine still writes (review of PR 80)."""

import importlib.util
import os
import shutil
import threading
import time

import psycopg
import pytest

from conftest import OWNER, REPO, SERVICES, with_database

NAME = f"sentinel_auditor_update_{os.getpid()}"
ADD = """INSERT INTO engine.audit_logs (app, event_id, payload)
         VALUES ('first', 'evt_' || gen_random_uuid(), '{"actor": {"user_id": "u"}, "sentinel_analysis": {"decision": "BLOCK"}}')"""


@pytest.fixture(params=[(), ("0023_invitations_end.sql",)], ids=["in order", "0023 ran already"])
def before(tmp_path, request):
    """A database without 0022, with a few records; in the second case somebody ran the joined branch before 0022 was in it (issue 74). Gives its address and what applies the rest."""
    spec = importlib.util.spec_from_file_location("migrate", REPO / "db" / "migrate.py")
    migrate = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migrate)
    for file in (REPO / "db" / "migrations").glob("*.sql"):
        if file.name < "0022" or file.name in request.param:
            shutil.copy(file, tmp_path)
    address, passwords = with_database(OWNER, NAME), {s: os.environ[f"{s.upper()}_DB_PASSWORD"] for s in SERVICES}
    with psycopg.connect(OWNER, autocommit=True) as conn:
        conn.execute(f"CREATE DATABASE {NAME}")
    try:
        migrate.migrate(address, {}, folder=tmp_path)
        with psycopg.connect(address, autocommit=True) as conn:
            for _ in range(5):
                conn.execute(ADD)

        later = sorted(file for file in (REPO / "db" / "migrations").glob("*.sql") if file.name >= "0022")

        def update(change=lambda text: text):
            for file in later:
                (tmp_path / file.name).write_text(change(file.read_text()))
            return migrate.migrate(address, passwords, folder=tmp_path)
        yield address, update, [file.name for file in later if file.name not in request.param]
    finally:
        with psycopg.connect(OWNER, autocommit=True) as conn:
            conn.execute(f"DROP DATABASE {NAME} WITH (FORCE)")


def test_the_update_waits_for_a_running_review_and_the_engine_goes_on(before):
    address, update, missing = before
    applied, errors = [], []

    def run():
        try:
            applied.extend(update())
        except Exception as e:
            errors.append(e)

    slowest = 0.0
    with psycopg.connect(address) as review, psycopg.connect(address, autocommit=True, options="-c statement_timeout=2s") as engine:
        review.execute("SELECT * FROM auditor.review_queue WHERE id = 1 FOR UPDATE")
        thread = threading.Thread(target=run)
        thread.start()
        end = time.monotonic() + 4
        while time.monotonic() < end:
            began = time.monotonic()
            engine.execute(ADD)
            slowest = max(slowest, time.monotonic() - began)
            time.sleep(0.05)
        assert not applied  # it can't, and it doesn't stand in the way
        review.execute("DELETE FROM auditor.review_queue WHERE id = 1")
        review.commit()
        thread.join(30)
    assert (errors, applied) == ([], missing)
    assert slowest < 1.5


def test_when_the_review_never_ends_the_update_says_what_to_do(before):
    address, update, missing = before
    with psycopg.connect(address) as review:
        review.execute("SELECT * FROM auditor.review_queue WHERE id = 1 FOR UPDATE")
        with pytest.raises(psycopg.Error, match="stop auditor"):
            update(lambda text: text.replace("interval '3 minutes'", "interval '2 seconds'"))
    assert update() == missing
