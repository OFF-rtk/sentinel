"""
An app deletes a user (issue 55, FR-014, SC-005, D-089). What was learned, the devices and the live data are gone at once; records stay
without the person; a block stays until it ends. Everything goes through the real API, Redis and Postgres.
"""

import hashlib
import ipaddress
import os
import re
import secrets
import socket
import subprocess
import sys
import time

import httpx
import psycopg
import pytest

from main import state
from persistence.apps import App, serving
from persistence.connection import KINDS, name_of
from persistence.deletion import PARTS
from tests.v1.helpers import BROWSER, SETTINGS, Shop, Visit, action, at, word
from tests.v1.test_sentence import challenged, keys_for, passes, submit

pytestmark = [pytest.mark.usefixtures("local_stack"), pytest.mark.integration]

# Every table is in one of these lists. A new one fails the test below until somebody has thought about who is in it
WITHOUT_THE_USER = {  # what is left of a deleted user there has another name (db/migrations/0020_data_has_an_end.sql)
    "engine.audit_logs", "engine.blocks", "engine.outcomes", "engine.deletions", "auditor.review_queue", "auditor.reviews", "auditor.agent_traces",
    "dashboard.verdicts", "dashboard.lifts"}
GONE = {"engine.user_context", "engine.user_behavior_models", "engine.user_behavior_models_before_proof"}
NOBODY = {  # no user of an app is in them
    "engine.apps", "engine.app_keys", "engine.app_settings", "auditor.documents", "public.schema_migrations", "dashboard.looks",
    "dashboard.users", "dashboard.sessions", "dashboard.accounts", "dashboard.verifications", "dashboard.app_analysts", "dashboard.invitations",
    "dashboard.app_changes"}  # these six are about analysts and admins


def tables(owner):
    return {t for (t,) in owner.execute("SELECT schemaname || '.' || tablename FROM pg_tables WHERE schemaname NOT IN ('pg_catalog', 'information_schema')")}


def work(owner):
    """The hourly job, until nothing is left to do. The engine's own may just run: then this waits for it."""
    owner.execute("UPDATE engine.deletions SET next_look = '-infinity'")  # the last look at them was an hour ago
    for part in PARTS:
        place = 1
        for _ in range(5000):
            next_place = owner.execute("SELECT engine.remove_old_data(%s, 500, %s)", (part, place)).fetchone()[0]
            if next_place == 0:
                break
            if next_place is None:
                time.sleep(0.05)
            place = next_place or place
        else:
            raise AssertionError(f"{part} never ends")


def later(owner, shop, minutes=2):
    """Time passes for this app's deletions, its blocks and their records, and not for its other rows: call work() first for what belongs to the deletion."""
    ago = (minutes, shop.name)
    with owner.transaction():  # at once, because the job may be running
        owner.execute("UPDATE engine.deletions SET deleted_at = deleted_at - %s * interval '1 minute' WHERE app = %s", ago)
        owner.execute("UPDATE engine.audit_logs SET created_at = created_at - %s * interval '1 minute' WHERE event_id IN (SELECT event_id FROM engine.blocks WHERE app = %s)", ago)
        owner.execute("UPDATE engine.blocks SET created_at = created_at - %s * interval '1 minute', ends_at = ends_at - %s * interval '1 minute' WHERE app = %s",
                      (minutes, *ago))


def in_postgres(owner, *words):
    """Every table with a row that has one of these words anywhere."""
    return {t for t in tables(owner) for w in words if owner.execute(f"SELECT EXISTS (SELECT FROM {t} t WHERE strpos(to_jsonb(t)::text, %s) > 0)", (w,)).fetchone()[0]}


def in_redis(*words):
    client, found = state.repo.client, set()
    for key in client.scan_iter(count=1000):
        kind = client.type(key)
        value = {"string": client.get, "set": client.smembers, "hash": client.hgetall,
                 "zset": lambda k: client.zrange(k, 0, -1)}[kind](key) if kind != "none" else ""
        if any(w in f"{key} {value}" for w in words):
            found.add(key)
    return found


def delete(shop, user, **more):
    return shop.http.delete(f"/v1/users/{user}", headers={"Authorization": f"Bearer {more.get('key', shop.key)}"})


class Person:
    """A user about whom everything is known that Sentinel can know."""

    def __init__(self, shop, owner, name=None, blocked=True):
        tag = secrets.token_hex(4)
        self.shop, self.owner, self.name, self.device = shop, owner, name or f"u-{tag}", f"laptop-{tag}"
        self.iban, self.address = f"iban-{tag}", str(ipaddress.ip_address(f"2001:db8::{tag[:4]}:{tag[4:]}"))
        shop.known(self.name, self.device)
        self.visit = Visit(shop, self.name, self.device).like_a_person()
        client = {"device": self.device, "address": self.address, "browser": f"{BROWSER} {tag}"}
        for _ in range(2):
            answer = self.visit.answer(user=self.name, client=client, details={"to": self.iban, "note": f"for {self.name}"})
            assert answer["decision"] == "allow"
            self.visit.like_a_person(seed=2)
        self.event = answer["reference"]
        assert self.visit.report("fraud_confirmed", self.name, reference=self.event).status_code == 204
        self.visit.prove(self.name)
        self.robot = Visit(shop, self.name, self.device).like_a_robot() if blocked else None
        if blocked:
            assert self.robot.answer(user=self.name, client=client)["decision"] == "block"
        with serving(App(shop.name)):  # the test address has no place in the location file
            state.orchestrator.context_processor.repo.save_last_place(self.name, self.device, (52.37, 4.9))
        self.words = (self.name, self.device, self.iban, self.address, tag, hashlib.sha256(self.name.encode()).hexdigest())
        text, app = f"Called {self.name}, it was them", shop.name
        owner.execute("INSERT INTO engine.user_behavior_models_before_proof (app, user_id, model_type, model_blob, feature_window_count, model_version) "
                      "VALUES (%s, %s, 'keyboard_hst', 'old', 1, 1)", (app, self.name))
        owner.execute("INSERT INTO auditor.reviews (app, event_id, user_id, outcome, recommendation, reason) VALUES (%s, %s, %s, 'RECOMMENDED', 'ALLOW', %s)",
                      (app, self.event, self.name, text))
        owner.execute("INSERT INTO auditor.agent_traces (app, event_id, agent_role, status, output) VALUES (%s, %s, 'JUDGE', 'COMPLETED', "
                      "jsonb_build_object('verdict', 'ALLOW', 'reason', %s::text, 'for_the_model', %s::text))", (app, self.event, text, self.iban))
        for table in ("verdicts (verdict, event_id, app, reason, analyst) VALUES ('ALLOW',", "lifts (event_id, app, reason, analyst) VALUES ("):
            owner.execute(f"INSERT INTO dashboard.{table} %s, %s, %s, 'ana@example.com')", (self.event, app, text))
        owner.execute("INSERT INTO dashboard.looks (event_id, app, analyst) VALUES (%s, %s, 'ana@example.com')", (self.event, app))


@pytest.fixture
def person(shop, owner):
    return Person(shop, owner)


# --- Nothing is left ------------------------------------------------------------------------

def test_after_a_deletion_a_search_finds_no_trace(shop, owner, person):
    before = len(shop.records())
    assert GONE | WITHOUT_THE_USER - {"engine.deletions"} <= in_postgres(owner, *person.words)  # else the test proves nothing
    assert in_redis(*person.words, person.visit.id)
    reply = delete(shop, person.name)
    assert (reply.status_code, reply.content) == (204, b"")

    assert not GONE & in_postgres(owner, *person.words)  # at once
    assert not {k for k in in_redis(*person.words, person.visit.id, person.robot.id) if state.repo.client.ttl(k) > 10}
    work(owner)
    assert in_postgres(owner, *person.words) == {"engine.blocks", "engine.deletions"}  # the block goes on, and what follows from it
    later(owner, shop, 62)
    work(owner)
    assert in_postgres(owner, *person.words) == set()
    assert len(shop.records()) == before  # no record is gone


def test_a_record_stays_without_the_person(shop, owner, person):
    row = "SELECT payload, created_at, settings_number FROM engine.audit_logs WHERE event_id = %s"
    before, *beside = owner.execute(row, (person.event,)).fetchone()
    delete(shop, person.name)
    work(owner)
    after, *still_beside = owner.execute(row, (person.event,)).fetchone()
    assert beside == still_beside
    new = after["actor"]["user_id"]
    assert re.fullmatch(r"deleted_[0-9a-f]{32}", new)
    assert after == {**{k: before[k] for k in ("event_id", "timestamp", "environment", "sentinel_analysis", "security_enforcement")},
                     "actor": {**before["actor"], "user_id": new},
                     "action_context": {k: before["action_context"][k] for k in ("service", "action_type")}}
    assert len({r["actor"]["user_id"] for r in shop.records()}) == 1  # their records still belong together
    # The reviews and what people decided stay too, without a text that could name them
    assert owner.execute("SELECT user_id, outcome, recommendation FROM auditor.reviews WHERE event_id = %s", (person.event,)).fetchone() == (new, "RECOMMENDED", "ALLOW")
    assert owner.execute("SELECT output ->> 'verdict' FROM auditor.agent_traces WHERE event_id = %s", (person.event,)).fetchone() == ("ALLOW",)
    assert owner.execute("SELECT verdict, analyst FROM dashboard.verdicts WHERE event_id = %s", (person.event,)).fetchone() == ("ALLOW", "ana@example.com")
    assert owner.execute("SELECT outcome FROM engine.outcomes WHERE user_id = %s AND reference = %s", (new, person.event)).fetchone() == ("fraud_confirmed",)


def test_a_typed_sentence_ends_with_its_user(shop, owner):
    """The open sentence and its tries are in the session. A record says only that one was typed, and that names nobody."""
    harmless = {**action("relaxed", "go_on", ("code", "email")), "sentence": True}
    shop.use({"actions": {**SETTINGS["actions"], "language": harmless}})
    user = f"u-{secrets.token_hex(4)}"
    visit, sentence = challenged(shop, user=user)
    passes(visit, sentence, user)
    event = visit.answer("language", user=user)["reference"]
    assert in_redis(sentence, user, visit.id)
    assert delete(shop, user).status_code == 204
    work(owner)
    assert not {k for k in in_redis(sentence, user, visit.id) if state.repo.client.ttl(k) > 10} and in_postgres(owner, user) == {"engine.deletions"}
    assert word(submit(visit, keys_for(sentence), user)) == (404, "no_session")
    assert owner.execute("SELECT typed_sentence FROM engine.audit_logs WHERE event_id = %s", (event,)).fetchall() == [(True,)]


def test_the_name_of_a_deleted_user_is_random(shop, owner):
    names = set()
    for _ in range(2):  # the same user, deleted twice
        Person(shop, owner, name="u-again", blocked=False)
        delete(shop, "u-again")
        later(owner, shop)
        work(owner)
        names |= {r["actor"]["user_id"] for r in shop.records()}
    assert len(names) == 2 and not any(hashlib.sha256(b"u-again").hexdigest()[:8] in name for name in names)


def test_the_same_name_in_another_app_is_another_person(http, shop, owner):
    other = Shop(http, owner)
    mine, theirs = Person(shop, owner, "u-same"), Person(other, owner, "u-same")
    row_of = lambda: {t: owner.execute(f"SELECT to_jsonb(t)::text FROM {t} t WHERE app = %s ORDER BY 1", (other.name,)).fetchall()
                      for t in GONE | WITHOUT_THE_USER}
    keys = lambda: {k for k in state.repo.client.scan_iter(f"{other.name}:*") if state.repo.client.ttl(k) > 10}
    before = row_of(), keys()
    delete(shop, mine.name)
    later(owner, shop, 62)
    work(owner)
    assert (row_of(), keys()) == before
    assert not in_postgres(owner, mine.device) and theirs.device in str(before)
    assert theirs.visit.like_a_person(seed=3).decision(user=theirs.name) == "allow"


# --- Nobody forgets a new place --------------------------------------------------------------

def test_every_table_was_thought_about(owner):
    """A table that comes later fails here: does it hold a user? Then 0020's functions have to know it, and Person has to fill it."""
    assert not tables(owner) - WITHOUT_THE_USER - GONE - NOBODY
    assert WITHOUT_THE_USER | GONE <= tables(owner)


def test_every_name_in_redis_is_known():
    """A name that comes later: name_of() refuses it until it is in KINDS, and the test below tries every one of those."""
    with serving(App("shop")), pytest.raises(KeyError):
        name_of("SOMETHING_NEW", "u-1")


@pytest.mark.parametrize("kind", sorted(KINDS))
def test_no_name_in_redis_keeps_a_deleted_user(shop, kind):
    user, session = f"u:{secrets.token_hex(4)}", f"ses_{secrets.token_hex(8)}"
    hashed = hashlib.sha256(user.encode()).hexdigest()
    client, about = state.repo.client, KINDS[kind]
    with serving(App(shop.name)):
        client.sadd(name_of("USER_SESSIONS", user), session)
        if about.of == "user":  # made by the real code, whose names end by themselves
            if kind != "USER_SESSIONS":
                state.repo._count(kind, user)
        else:
            client.set(name_of(kind, *{"session": [f"v1:{session}:7"] if kind == "EVAL_DEDUP" else [session, "keyboard"], "hashed user": [hashed, "0" * 64],
                                       "app": ["1"]}[about.of]), "x", ex=about.seconds)
    assert delete(shop, user).status_code == 204
    left = {k: client.ttl(k) for k in client.scan_iter(f"{shop.name}:*") if any(w in k for w in (user, session, hashed))}
    assert all(0 <= seconds <= about.seconds <= 10 for seconds in left.values()), left


# --- What crosses ----------------------------------------------------------------------------

def test_a_logged_in_user_is_deleted_and_the_app_starts_a_new_session(shop, owner):
    person = Person(shop, owner, blocked=False)
    assert delete(shop, person.name).status_code == 204
    assert word(person.visit.send()) == (404, "no_session")
    assert word(person.visit.ask(user=person.name)) == (404, "no_session")
    again = Visit(shop, person.name, person.device).like_a_person()
    answer = again.answer(user=person.name)
    assert (answer["decision"], answer["reasons"]) == ("challenge", ["unknown_device"])  # nothing is known any more


def test_who_comes_back_later_keeps_what_is_new(shop, owner):
    person = Person(shop, owner, blocked=False)
    delete(shop, person.name)
    later(owner, shop)
    again = Visit(shop, person.name, "phone").prove(person.name).like_a_person()
    again.answer(user=person.name)
    work(owner)
    assert (person.name,) in owner.execute("SELECT user_id FROM engine.user_context WHERE app = %s", (shop.name,)).fetchall()
    assert [r["actor"]["user_id"] == person.name for r in shop.records()] == [False, False, True]


def test_a_question_on_its_way_brings_nothing_back(shop, owner, monkeypatch):
    """The deletion comes after the answer was judged and before it is learned."""
    person = Person(shop, owner, blocked=False)
    real = type(state.orchestrator)._learn

    def learn_after_the_deletion(self, *args, **kwargs):
        assert delete(shop, person.name).status_code == 204
        real(self, *args, **kwargs)
    person.visit.prove(person.name).like_a_person(seed=4)
    monkeypatch.setattr(type(state.orchestrator), "_learn", learn_after_the_deletion)
    person.visit.answer(user=person.name)
    monkeypatch.undo()
    assert "engine.user_behavior_models" in in_postgres(owner, person.name)  # this is why the job looks again
    work(owner)
    later(owner, shop)
    work(owner)
    assert in_postgres(owner, *person.words) == set()


def test_a_review_on_its_way_brings_nothing_back(shop, owner, database, person):
    """The auditor holds the record while it asks a model, and writes its result with the old name."""
    with psycopg.connect(database["auditor"]) as auditor, psycopg.connect(database["auditor"], autocommit=True) as second:
        event, = auditor.execute("SELECT event_id FROM auditor.review_queue WHERE app = %s AND event_id <> %s ORDER BY id LIMIT 1 FOR UPDATE",
                                 (shop.name, person.event)).fetchone()
        delete(shop, person.name)
        work(owner)
        assert "auditor.review_queue" in in_postgres(owner, person.name)
        second.execute("INSERT INTO auditor.reviews (app, event_id, user_id, outcome, reason) VALUES (%s, %s, %s, 'WAITS_FOR_PERSON', %s)",
                       (shop.name, event, person.name, f"Ask {person.name}"))
        second.execute("INSERT INTO auditor.agent_traces (app, event_id, agent_role, status, output) VALUES (%s, %s, 'JUDGE', 'COMPLETED', "
                       "jsonb_build_object('reason', %s::text))", (shop.name, event, person.name))
        auditor.execute("DELETE FROM auditor.review_queue WHERE event_id = %s", (event,))
    work(owner)
    later(owner, shop, 62)
    work(owner)
    assert in_postgres(owner, *person.words) == set()
    assert owner.execute("SELECT outcome FROM auditor.reviews WHERE event_id = %s", (event,)).fetchone() == ("WAITS_FOR_PERSON",)


# --- A deletion ends no block (US4.4) ---------------------------------------------------------

def test_a_deletion_ends_no_block(shop, owner, person, monkeypatch):
    delete(shop, person.name)
    work(owner)
    at(20, monkeypatch)
    robot = person.robot
    answer = robot.answer(user=person.name)
    assert (answer["decision"], answer["reasons"]) == ("block", ["blocked_before"])
    assert word(robot.report("proof_passed", person.name, proof="code")) == (409, "blocked")
    monkeypatch.undo()
    # Tries during the block name the user again, so the job takes that out when the block has ended
    assert person.name in {r["actor"]["user_id"] for r in shop.records()}
    later(owner, shop, 62)
    work(owner)
    assert in_postgres(owner, *person.words) == set()
    assert shop.rows("blocks", "device_id, reason") == [(None, "robot_mouse")]


@pytest.mark.parametrize("ahead", [90, -90])
def test_the_engines_clock_may_differ_from_that_of_postgres(shop, owner, person, monkeypatch, ahead):
    """A block's times come from the engine, everything else's from Postgres (review of PR 72)."""
    at(ahead, monkeypatch)
    robot = Visit(shop, person.name, person.device).like_a_robot()
    assert robot.answer(user=person.name)["decision"] == "block"
    delete(shop, person.name)
    work(owner)
    later(owner, shop, 59)
    work(owner)
    assert "engine.blocks" in in_postgres(owner, person.name)  # for the engine whose clock is behind it still runs
    later(owner, shop, 3)
    work(owner)
    assert in_postgres(owner, *person.words) == set()


def test_the_warning_about_a_flood_stays_without_the_name(shop, owner):
    """Else a thief who floods and then lets the account be deleted takes the warning away (review of PR 72)."""
    owner.execute("""INSERT INTO engine.audit_logs (app, event_id, payload) SELECT %s, 'evt_' || gen_random_uuid(), jsonb_build_object('actor',
        jsonb_build_object('user_id', 'u-flood'), 'sentinel_analysis', jsonb_build_object('decision', 'CHALLENGE', 'risk_score', 0.5)) FROM generate_series(1, 310)""", (shop.name,))
    work(owner)
    texts = "SELECT event_id, reason, stands_for FROM auditor.reviews WHERE app = %s ORDER BY event_id"
    before = owner.execute(texts, (shop.name,)).fetchall()
    assert len(before) == 10 and delete(shop, "u-flood").status_code == 204
    work(owner)
    assert owner.execute(texts, (shop.name,)).fetchall() == before
    assert not in_postgres(owner, "u-flood") - {"engine.deletions"}


def test_many_deletions_that_cannot_end_yet_stop_no_other(shop, owner):
    """Each run looks at every one of them, and a round only at some."""
    owner.execute("INSERT INTO engine.deletions (app, user_id, new_name) SELECT %s, 'gone' || i, 'deleted_x' || i FROM generate_series(1, 450) AS i", (shop.name,))
    owner.execute("INSERT INTO engine.audit_logs (app, event_id, payload, created_at) VALUES (%s, %s, '{\"actor\": {\"user_id\": \"gone450\"}}', now() - interval '1 day')",
                  (shop.name, f"evt_{secrets.token_hex(8)}"))
    work(owner)
    assert in_postgres(owner, '"gone450"') == {"engine.deletions"}
    assert shop.rows("deletions", "count(*)") == [(450,)]
    later(owner, shop)
    work(owner)
    assert shop.rows("deletions", "count(*)") == [(0,)]


# --- The address ------------------------------------------------------------------------------

def test_deleting_somebody_nobody_knows_is_no_error(shop, owner):
    """The app hears the same, whether Sentinel knew them or not, and may send it again."""
    assert [delete(shop, "u-nobody").status_code for _ in range(2)] == [204, 204]
    later(owner, shop)
    work(owner)
    assert shop.rows("deletions") == []


@pytest.mark.parametrize("user, sent", [("anna@example.com", "anna%40example.com"), ("a/b", "a%2Fb"), ("a/", "a%2F"), ("ü ?#", "%C3%BC%20%3F%23"), ("a:b", "a:b")])
def test_any_name_can_be_deleted(shop, user, sent):
    shop.known(user)
    shop.known("somebody else")
    assert delete(shop, sent).status_code == 204
    assert shop.rows("user_context", "user_id") == [("somebody else",)]


@pytest.mark.parametrize("sent", ["", "%00", "x" * 1000, "sentinel:no-account"])
def test_a_wrong_name_is_refused(shop, sent):
    assert word(delete(shop, sent))[0] in (404, 422)


def test_only_the_apps_server_deletes(shop, person, owner):
    before = in_postgres(owner, person.name)
    assert word(delete(shop, person.name, key="wrong")) == (401, "key_needed")
    assert delete(shop, person.name, key=shop.test_key).status_code == 204  # a test key reaches nothing
    assert in_postgres(owner, person.name) == before


@pytest.mark.parametrize("away", ["postgres", "redis"])
def test_with_a_part_away_the_app_sends_it_again(shop, owner, person, monkeypatch, away):
    from redis.exceptions import ConnectionError
    with monkeypatch.context() as broken:
        if away == "postgres":
            broken.setattr(type(state.cleaner.db), "execute", lambda *_: (_ for _ in ()).throw(psycopg.OperationalError("away")))
        else:
            broken.setattr(state.repo.client, "scan_iter", lambda *_, **__: (_ for _ in ()).throw(ConnectionError("away")))
        assert word(delete(shop, person.name)) == (503, "not_kept")
    assert delete(shop, person.name).status_code == 204
    assert not GONE & in_postgres(owner, person.name)


# --- The log ------------------------------------------------------------------------------------

def test_the_log_of_a_real_engine_names_nobody(shop, owner):
    """Everything the process writes, uvicorn's own lines too. With what goes wrong on the way: a damaged model, a bad body, a wrong address."""
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    engine = subprocess.Popen([sys.executable, "-m", "uvicorn", "main:app", "--port", str(port)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                              cwd=os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
    inside = shop.http
    try:
        with httpx.Client(base_url=f"http://127.0.0.1:{port}") as real:
            for _ in range(200):
                try:
                    real.get("/health")
                    break
                except httpx.TransportError:
                    time.sleep(0.1)
            shop.http = real
            person = Person(shop, owner)
            owner.execute("UPDATE engine.user_behavior_models SET model_blob = 'changed' WHERE app = %s", (shop.name,))
            damaged = Visit(shop, person.name, person.device)
            assert damaged.send(keys=[{"press": 1, "kind": "letter", "down": 1, "up": 2}]).status_code == 503
            damaged.prove(person.name)
            damaged.send(user={"name": person.name})
            real.get(f"/v1/user/{person.name}?who={person.name}")
            real.post(f"/sessions/{person.name}/proof", json={"user_id": person.name}, headers={"Authorization": f"Bearer {shop.key}"})
            assert delete(shop, person.name).status_code == 204
            time.sleep(0.5)
    finally:
        shop.http = inside
        engine.terminate()
        log = engine.communicate(timeout=20)[0]
    assert "/v1/decisions" in log and "DamagedModel" in log and '"DELETE /v1/users/' in log
    assert not [line for line in log.splitlines() if any(w in line for w in person.words)]
    assert person.visit.id not in log


def test_an_error_of_postgres_is_logged_without_its_values(shop, monkeypatch, caplog):
    def refuse(*_):
        raise psycopg.errors.CheckViolation("new row violates a check\nDETAIL:  Failing row contains (shop, u-secret).")
    monkeypatch.setattr(type(state.reports.db), "execute", refuse)
    visit = Visit(shop, "u-secret")
    assert word(visit.report("login_failed", "u-secret")) == (503, "not_kept")
    assert word(visit.ask(user="u-secret")) == (503, "not_kept")
    assert "CheckViolation" in caplog.text and "u-secret" not in caplog.text


def test_a_mistake_in_sentinel_is_logged_without_what_was_sent(shop, monkeypatch, caplog):
    name = "u-" + "secret"  # the log shows the line of code that failed, and that line is here

    def fail(*_, **__):
        raise ValueError(f"{name} can't be read")
    monkeypatch.setattr(state.orchestrator, "evaluate", fail)
    assert word(Visit(shop, name).ask(user=name)) == (500, "internal")
    assert "ValueError" in caplog.text and "test_deletion.py" in caplog.text  # and where it was
    assert name not in caplog.text


def test_settings_with_other_actions_change_nothing(shop, owner):
    """Deleting needs no settings: an app may leave before it had any."""
    bare = Shop(shop.http, owner, settings=None)
    assert delete(bare, "u-1").status_code == 204
    shop.use({"actions": {"other": action()}})
    assert delete(shop, "u-1").status_code == 204
