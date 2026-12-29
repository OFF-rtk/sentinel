"""Rows older than their time are gone after the job, in every table and for every app, and nothing else is (FR-014, US4.2, SC-005, D-036, D-089)."""

import secrets
import threading

import psycopg
import pytest
from psycopg.types.json import Jsonb

from persistence.deletion import REMOVE_OLD, Cleaner
from tests.v1.test_deletion import GONE, NOBODY, WITHOUT_THE_USER, tables, work

DAY = 86400


@pytest.fixture
def owner(database):
    with psycopg.connect(database["owner"], autocommit=True) as conn:
        yield conn


def fill(owner, app, days, user=None):
    """One row in each table, this many days old, with a block and a person's verdict. Gives the record."""
    user, event = user or f"u-{secrets.token_hex(4)}", f"evt_{secrets.token_hex(8)}"
    ago = f"now() - interval '{days} days'"
    owner.execute(f"INSERT INTO engine.user_context (app, user_id, proven_devices, last_ip, last_geo_data, known_devices, created_at, updated_at) "
                  f"VALUES (%s, %s, '{{laptop}}', '203.0.113.1', '{{\"city\": \"x\"}}', '{{old}}', {ago}, {ago}) ON CONFLICT DO NOTHING", (app, user))
    for table in ("user_behavior_models", "user_behavior_models_before_proof"):
        owner.execute(f"INSERT INTO engine.{table} (app, user_id, model_type, model_blob, feature_window_count, model_version, last_trained_at, created_at, updated_at) "
                      f"VALUES (%s, %s, 'keyboard_hst', 'x', 1, 1, {ago}, {ago}, {ago}) ON CONFLICT DO NOTHING", (app, user))
    owner.execute(f"INSERT INTO engine.audit_logs (app, event_id, payload, created_at) VALUES (%s, %s, %s, {ago})", (app, event, Jsonb({"actor": {"user_id": user}})))
    owner.execute(f"UPDATE auditor.review_queue SET created_at = {ago} WHERE event_id = %s", (event,))
    owner.execute(f"INSERT INTO engine.blocks (app, event_id, session_id, user_id, reason, created_at, ends_at) "
                  f"VALUES (%s, %s, 's', %s, 'strikes', {ago}, {ago} + interval '1 hour')", (app, event, user))
    owner.execute(f"INSERT INTO engine.outcomes (app, report, fingerprint, outcome, user_id, created_at) VALUES (%s, %s, '', 'x', %s, {ago})", (app, event, user))
    owner.execute(f"INSERT INTO auditor.reviews (app, event_id, user_id, outcome, created_at) VALUES (%s, %s, %s, 'CLEARED', {ago})", (app, event, user))
    owner.execute(f"INSERT INTO auditor.agent_traces (app, event_id, agent_role, status, created_at) VALUES (%s, %s, 'JUDGE', 'COMPLETED', {ago})", (app, event))
    owner.execute(f"INSERT INTO dashboard.verdicts VALUES (%s, %s, 'ALLOW', 'x', 'a@example.com', {ago})", (event, app))
    owner.execute(f"INSERT INTO dashboard.lifts VALUES (%s, %s, 'x', 'a@example.com', {ago})", (event, app))
    owner.execute(f"INSERT INTO dashboard.looks (event_id, app, analyst, looked_at) VALUES (%s, %s, 'a@example.com', {ago})", (event, app))
    return event, user


@pytest.fixture
def app(owner):
    names = [f"old-{secrets.token_hex(4)}" for _ in range(2)]
    yield names
    for table in ("engine.blocks", *((WITHOUT_THE_USER | GONE | {"dashboard.looks"}) - {"engine.blocks"})):
        owner.execute(f"DELETE FROM {table} WHERE app = ANY(%s)", (names,))


def left(owner, app):
    """In how many tables the app still has rows, and how many."""
    return {t: n for t in WITHOUT_THE_USER | GONE | {"dashboard.looks"}
            if (n := owner.execute(f"SELECT count(*) FROM {t} WHERE app = %s", (app,)).fetchone()[0])}


def test_what_is_older_than_90_days_is_gone_and_nothing_else(owner, app):
    everything = WITHOUT_THE_USER | GONE | {"dashboard.looks"}
    for name in app:
        fill(owner, name, 91)
        fill(owner, name, 89)
    assert left(owner, app[0]) == dict.fromkeys(everything - {"engine.deletions"}, 2)  # so no table is forgotten in fill()
    work(owner)
    for name in app:
        # A record that waits for its review has an end of its own (P-107), so this one has gone too
        assert left(owner, name) == dict.fromkeys(everything - {"engine.deletions", "auditor.review_queue"}, 1)
        assert owner.execute("SELECT now() - created_at < interval '90 days' FROM engine.audit_logs WHERE app = %s", (name,)).fetchall() == [(True,)]
    assert everything | NOBODY >= tables(owner)


def test_a_profile_stays_as_long_as_its_user_comes(owner, app):
    """90 days after the last visit (D-036). A visit without typing teaches no model, so the newest record is what counts."""
    [name, other], (_, user) = app, fill(owner, app[0], 200)
    owner.execute("UPDATE engine.audit_logs SET created_at = now() - interval '5 days' WHERE app = %s", (name,))
    fill(owner, other, 200, user)  # the same name in another app says nothing
    work(owner)
    assert left(owner, name).keys() & GONE == {"engine.user_context", "engine.user_behavior_models"}  # the one set aside judges nobody
    assert not left(owner, other).keys() & GONE
    # An address that is older than 90 days goes, also when its user still comes
    assert owner.execute("SELECT known_devices, last_ip, last_geo_data, proven_devices FROM engine.user_context WHERE app = %s", (name,)).fetchone() \
        == ([], None, {}, ["laptop"])


def test_more_than_one_round_of_old_records(owner, app):
    for _ in range(3):
        fill(owner, app[0], 100, "u-many")
    rounds = 0
    while owner.execute("SELECT engine.remove_old_data('expired', 1, 1)").fetchone()[0]:
        rounds += 1
        assert rounds < 100
    assert rounds >= 3 and left(owner, app[0]) == {}


def test_a_record_whose_case_is_missing_a_part_goes_too(owner, app):
    event, _ = fill(owner, app[0], 100)
    owner.execute("DELETE FROM engine.blocks WHERE event_id = %s", (event,))
    owner.execute("DELETE FROM engine.audit_logs WHERE event_id = %s", (event,))  # what is left has no record any more
    work(owner)
    assert left(owner, app[0]) == {}


def test_a_link_goes_90_days_after_its_end(owner):
    """An invitation that nobody used (issue 59). The person stays in the list, and the admin can make a new link."""
    tag = secrets.token_hex(4)
    people = {name: f"{name}-{tag}@example.com" for name in ("open", "ended", "old")}
    for name, ends in (("open", "+ 1"), ("ended", "- 89"), ("old", "- 91")):
        owner.execute("INSERT INTO dashboard.users (email, role) VALUES (%s, 'analyst')", (people[name],))
        owner.execute(f"INSERT INTO dashboard.invitations SELECT id, sha256(email::bytea), now() {ends} * interval '1 day' FROM dashboard.users WHERE email = %s", (people[name],))
    try:
        work(owner)
        found = dict(owner.execute("SELECT u.email, i.user_id IS NOT NULL FROM dashboard.users u LEFT JOIN dashboard.invitations i ON i.user_id = u.id WHERE u.email = ANY(%s)",
                                   (list(people.values()),)).fetchall())
        assert found == {people["open"]: True, people["ended"]: True, people["old"]: False}
    finally:
        owner.execute("DELETE FROM dashboard.users WHERE email = ANY(%s)", (list(people.values()),))


# --- Who runs it ---------------------------------------------------------------------------------

def test_only_one_runs_at_a_time(database, owner, app):
    fill(owner, app[0], 100)
    with psycopg.connect(database["owner"]) as first:
        assert first.execute("SELECT engine.remove_old_data('expired', 1, 1)").fetchone()[0] > 0
        assert owner.execute("SELECT engine.remove_old_data('expired', 1, 1)").fetchone() == (None,)  # not 0: that would mean that nothing is left
        first.rollback()
    work(owner)
    assert left(owner, app[0]) == {}


def test_the_engine_may_call_it_and_nobody_else(database):
    for call in ("engine.remove_old_data('expired', 1, 1)", "engine.forget_user('first', 'x')"):
        for service in ("auditor", "dashboard"):
            with psycopg.connect(database[service]) as conn, pytest.raises(psycopg.errors.InsufficientPrivilege):
                conn.execute(f"SELECT {call}")
    with psycopg.connect(database["engine"], autocommit=True) as conn:
        conn.execute("SELECT engine.remove_old_data('expired', 1, 1)")
        for wrong in ("SELECT * FROM engine.deletions", "DELETE FROM engine.audit_logs", "SELECT engine.forget_user('first', 'x')"):  # it serves no app
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                conn.execute(wrong)


@pytest.fixture
def cleaner(local_stack, monkeypatch):
    made = Cleaner()
    yield made
    made.stop()


def test_the_engine_does_it_by_itself_and_again_every_hour(owner, app, cleaner, monkeypatch):
    monkeypatch.setattr(Cleaner, "FIRST_AFTER", 0.05)
    monkeypatch.setattr(Cleaner, "EVERY", 0.1)
    cleaner.start()
    for _ in range(2):
        with owner.transaction():  # at once, because the job is running
            fill(owner, app[0], 100)
        for _ in range(100):
            if not left(owner, app[0]):
                break
            threading.Event().wait(0.05)
        assert left(owner, app[0]) == {}


def test_every_hour_means_every_hour():
    assert Cleaner.EVERY == 3600 and 0 < Cleaner.FIRST_AFTER <= 3600


def test_a_job_that_fails_is_tried_again(owner, app, cleaner, monkeypatch, caplog):
    real, failed = type(cleaner.db).execute_for_no_app, []

    def fails_once(self, sql, params):
        if not failed:
            failed.append(1)
            raise psycopg.OperationalError("away")
        return real(self, sql, params)
    monkeypatch.setattr(type(cleaner.db), "execute_for_no_app", fails_once)
    monkeypatch.setattr(Cleaner, "FIRST_AFTER", 0.05)
    monkeypatch.setattr(Cleaner, "EVERY", 0.1)
    fill(owner, app[0], 100)
    cleaner.start()
    for _ in range(100):
        if not left(owner, app[0]):
            break
        threading.Event().wait(0.05)
    assert left(owner, app[0]) == {} and "Old data could not be removed" in caplog.text


def test_a_queue_that_is_too_slow_stops_neither_deletions_nor_old_data(owner, app, cleaner, monkeypatch, caplog):
    """The review of PR 72: strangers who only try to log in could keep a deleted user's name in the records."""
    event, _ = fill(owner, app[0], 100)
    _, user = fill(owner, app[1], 1)
    owner.execute("INSERT INTO engine.deletions (app, user_id, new_name, deleted_at) VALUES (%s, %s, 'deleted_1', now() - interval '3 hours')", (app[1], user))
    real = type(cleaner.db).execute_for_no_app

    def slow_queue(self, sql, params):
        if params["part"] == "waiting":
            raise psycopg.errors.QueryCanceled("canceling statement due to statement timeout")
        return real(self, sql, params)
    monkeypatch.setattr(type(cleaner.db), "execute_for_no_app", slow_queue)
    cleaner.remove_old_data()
    assert not owner.execute("SELECT FROM engine.audit_logs WHERE event_id = %s", (event,)).fetchall()
    assert not owner.execute("SELECT FROM engine.audit_logs WHERE payload #>> '{actor,user_id}' = %s", (user,)).fetchall()
    assert "Old data could not be removed (waiting)" in caplog.text


def test_a_deletion_does_not_wait_an_hour_because_another_engine_works(owner, app, local_stack, monkeypatch):
    """Two engines (review of PR 72): one is past the deleted users and busy with a long queue when the other is told to delete a user."""
    [name, other], (_, user) = app, fill(owner, app[0], 1)
    owner.execute("""INSERT INTO engine.audit_logs (app, event_id, payload) SELECT %s, 'evt_' || gen_random_uuid(), jsonb_build_object('actor',
        jsonb_build_object('user_id', 'u-flood'), 'sentinel_analysis', jsonb_build_object('decision', 'CHALLENGE', 'risk_score', 0.5)) FROM generate_series(1, 6000)""", (other,))
    first, second, busy = Cleaner(), Cleaner(), threading.Event()
    real = type(first.db).execute_for_no_app

    def tells(self, sql, params):
        if self is first.db and params["part"] == "waiting":
            busy.set()
        return real(self, sql, params)
    monkeypatch.setattr(type(first.db), "execute_for_no_app", tells)
    works = threading.Thread(target=first.remove_old_data)
    works.start()
    assert busy.wait(30)
    owner.execute("INSERT INTO engine.deletions (app, user_id, new_name) VALUES (%s, %s, 'deleted_1')", (name, user))
    second.remove_old_data()
    works.join(60)
    for table, of_user in (("engine.audit_logs", "payload #>> '{actor,user_id}'"), ("auditor.reviews", "user_id"), ("engine.outcomes", "user_id")):
        assert not owner.execute(f"SELECT FROM {table} WHERE app = %s AND {of_user} = %s", (name, user)).fetchall(), table
    # And what the first had begun was finished by one of them
    assert owner.execute("SELECT count(*) FROM auditor.review_queue WHERE app = %s", (other,)).fetchone() == (300,)


def test_no_part_is_left_undone_because_another_engine_had_its_turn(database, owner, app, cleaner):
    event, _ = fill(owner, app[0], 100)
    with psycopg.connect(database["owner"]) as other:
        other.execute("SELECT engine.remove_old_data('expired', 1, 1)")
        works = threading.Thread(target=cleaner.remove_old_data)
        works.start()
        works.join(0.5)
        assert works.is_alive()
        other.rollback()
    works.join(30)
    assert not owner.execute("SELECT FROM engine.audit_logs WHERE event_id = %s", (event,)).fetchall()


def test_an_engine_that_freezes_in_a_round_stops_no_other(owner, app, local_stack):
    """As `docker pause` does (review of PR 72). Its round is open and nobody ends it, so Postgres has to."""
    event, _ = fill(owner, app[0], 100)
    _, user = fill(owner, app[1], 1)
    owner.execute("INSERT INTO engine.deletions (app, user_id, new_name) VALUES (%s, %s, 'deleted_1')", (app[1], user))
    frozen, other = Cleaner(), Cleaner()
    held = frozen.db._take("")
    try:
        held.execute(REMOVE_OLD, {"part": "waiting", "place": 1})  # and no COMMIT
        works = threading.Thread(target=other.remove_old_data, daemon=True)
        works.start()
        works.join(15)
        assert not works.is_alive()
        assert not owner.execute("SELECT FROM engine.audit_logs WHERE event_id = %s OR payload #>> '{actor,user_id}' = %s", (event, user)).fetchall()
    finally:
        other._stopped = True
        held.close()


def test_waiting_for_another_engine_is_said_once(database, cleaner, caplog):
    caplog.set_level("INFO")
    with psycopg.connect(database["owner"]) as other:
        other.execute("SELECT engine.remove_old_data('expired', 1, 1)")
        works = threading.Thread(target=cleaner.remove_old_data)
        works.start()
        works.join(3)  # the deletions give up after 2 seconds, the next part asks again and again
        other.rollback()
    works.join(30)
    assert caplog.text.count("Old data (waiting): another engine has its turn") == 1


def test_what_goes_with_its_record_is_found_by_an_index(owner):
    """Else a long queue is read whole for every 500 old records, and the 90 days wait for it (review of PR 72)."""
    first_columns = {t for t, in owner.execute("""SELECT i.indrelid::regclass::text FROM pg_index i JOIN pg_attribute a ON a.attrelid = i.indrelid AND a.attnum = i.indkey[0]
        WHERE a.attname = 'event_id' AND i.indpred IS NULL""")}
    assert first_columns >= {"dashboard.looks", "dashboard.verdicts", "dashboard.lifts", "auditor.agent_traces", "auditor.reviews", "auditor.review_queue",
                             "engine.blocks", "engine.audit_logs"}


def test_the_examples_are_young_enough_to_stay(database, owner):
    """db/seed.sql: with a fixed date the job would take the examples away an hour after the start."""
    from conftest import load_migrate
    load_migrate().migrate(database["owner"], {}, seed=True)
    oldest = "SELECT max(now() - created_at) < interval '2 days', count(*) FROM engine.audit_logs WHERE payload ->> 'environment' = 'demo'"
    work(owner)
    assert owner.execute(oldest).fetchone() == (True, 3)
