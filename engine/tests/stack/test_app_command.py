"""The admin's command for apps, keys and limits (US1.1, D-085). It only calls database functions, and a key is shown once."""

import hashlib
import os
import re
import subprocess
import sys

import psycopg
import pytest

from conftest import REPO


@pytest.fixture
def command(database):
    def run(*words, text=None):
        return subprocess.run([sys.executable, REPO / "db" / "apps.py", *map(str, words)], input=text, capture_output=True, text=True, timeout=30,
                              env={**os.environ, "ADMIN_DATABASE_URL": database["owner"]})
    return run


@pytest.fixture
def owner(database):
    """The apps of this file are gone afterwards."""
    with psycopg.connect(database["owner"], autocommit=True) as conn:
        yield conn
        if conn.execute("SELECT to_regclass('engine.app_settings')").fetchone()[0]:
            conn.execute("DELETE FROM engine.app_settings")
        conn.execute("DELETE FROM engine.app_keys WHERE app <> 'first'")
        conn.execute("DELETE FROM engine.apps WHERE app <> 'first'")


def key_in(done):
    assert done.returncode == 0, done.stderr
    [key] = re.findall(r"\bsentinel_[\w-]{40,}", done.stdout)
    return key


def test_a_new_app_gets_a_key_that_is_shown_once(command, owner):
    key = key_in(command("add", "shop"))
    [(name, kept, from_settings, revoked)] = owner.execute("SELECT app, key_hash, from_settings, revoked_at FROM engine.app_keys WHERE app = 'shop'")
    assert (name, from_settings, revoked) == ("shop", False, None)
    assert kept == hashlib.sha256(key.encode()).digest()
    assert key not in str(owner.execute("SELECT to_jsonb(k)::text FROM engine.app_keys k").fetchall())
    listed = command("list")
    assert "shop" in listed.stdout and key not in listed.stdout and kept.hex() not in listed.stdout


def test_a_second_key_and_a_revoked_one(command, owner):
    first, second = key_in(command("add", "shop")), key_in(command("key", "shop"))
    assert first != second
    keys = owner.execute("SELECT id, created_at, revoked_at FROM engine.app_keys WHERE app = 'shop' ORDER BY id").fetchall()
    assert [k[2] for k in keys] == [None, None] and all(k[1] for k in keys)
    done = command("revoke", keys[0][0])
    assert done.returncode == 0 and "60 seconds" in done.stdout
    when = "SELECT revoked_at FROM engine.app_keys WHERE app = 'shop' ORDER BY id"
    [(revoked,), (other,)] = owner.execute(when).fetchall()
    assert revoked and other is None
    again = command("revoke", keys[0][0])
    assert again.returncode != 0
    assert owner.execute(when).fetchone() == (revoked,)  # the first time stays


def test_limits_change_one_by_one(command, owner):
    command("add", "shop")
    assert command("limits", "shop", "--questions", 7).returncode == 0
    read = "SELECT behaviour_per_second, questions_per_second, sessions_per_second, limits_set_at IS NOT NULL FROM engine.apps WHERE app = 'shop'"
    assert owner.execute(read).fetchone() == (300, 7, 20, True)
    assert command("limits", "shop", "--behaviour", 1, "--sessions", 2).returncode == 0
    assert owner.execute(read).fetchone() == (1, 7, 2, True)


@pytest.mark.parametrize("words, says", [
    (("add", "first"), "exists"), (("add", "Bad Name"), "name"), (("add", "a:b"), "name"), (("add", "x" * 41), "name"), (("key", "nobody"), "no app"),
    (("revoke", 999999), "no key"), (("limits", "nobody", "--sessions", 1), "no app"), (("limits", "first", "--sessions", 0), "limit"), (("limits", "first"), "limit"),
])
def test_a_mistake_is_explained_and_changes_nothing(command, owner, words, says):
    everything = lambda: owner.execute("SELECT to_jsonb(a)::text FROM engine.apps a UNION ALL SELECT to_jsonb(k)::text FROM engine.app_keys k ORDER BY 1").fetchall()
    before = everything()
    done = command(*words)
    assert done.returncode != 0 and says in done.stderr.lower() and "Traceback" not in done.stderr
    assert "sentinel_" not in done.stdout  # no key that doesn't work
    assert everything() == before


def test_the_command_only_calls_functions():
    """So that a screen can do the same later, without copying anything (D-085)."""
    text = (REPO / "db" / "apps.py").read_text()
    assert not re.search(r"\b(INSERT|UPDATE|DELETE)\b", text)


# --- Test keys and settings (issue 52, FR-005, FR-010) --------------------------------------

LOGIN = '"login": {"strictness": "normal", "without_answer": "hold", "proofs": ["code"]}'


def test_a_test_key_looks_like_one(command, owner):
    command("add", "shop")
    done = command("key", "shop", "--test")
    [key] = re.findall(r"\bsentinel_test_[\w-]{40,}", done.stdout)
    assert owner.execute("SELECT test FROM engine.app_keys WHERE key_hash = %s", (hashlib.sha256(key.encode()).digest(),)).fetchone() == (True,)
    assert owner.execute("SELECT count(*) FROM engine.app_keys WHERE app = 'shop' AND test").fetchone() == (1,)
    assert "for tests" in command("list").stdout


def test_settings_get_a_number_and_the_old_ones_stay(command, owner):
    command("add", "shop")
    for number in (1, 2):
        done = command("settings", "shop", text="{\"actions\": {%s}}" % LOGIN)
        assert done.returncode == 0 and f"number {number}" in done.stdout, done.stderr
    assert owner.execute("SELECT number, settings #>> '{actions,login,proofs,0}' FROM engine.app_settings WHERE app = 'shop' ORDER BY 1").fetchall() == [(1, "code"), (2, "code")]
    assert "settings 2" in command("list").stdout


ACTION = LOGIN.split(": ", 1)[1]


@pytest.mark.parametrize("text, says", [
    ("nothing", "json"), ("[]", "actions"), ("{}", "actions"), ('{"actions": {}}', "actions"), ('{"actions": {%s}, "more": 1}' % LOGIN, "actions"),
    ('{"actions": {"log in": %s}}' % ACTION, "login"), ('{"actions": {"Login": %s}}' % ACTION, "login"),
    ('{"actions": {"a_b": %s, "A b": %s}}' % (ACTION, ACTION), "alike"), ('{"actions": {"a@b": %s}}' % ACTION, "name"),
    ('{"actions": {"%s": %s}}' % ("a" * 61, ACTION), "name"), ('{"actions": {"pay": "strict"}}', "pay"),
    ('{"actions": {"pay": %s}}' % ACTION.replace("normal", "hard"), "strictness"), ('{"actions": {"pay": %s}}' % ACTION.replace("hold", "allow"), "without_answer"),
    ('{"actions": {"pay": %s}}' % ACTION.replace("code", "password"), "proofs"), ('{"actions": {"pay": %s}}' % ACTION.replace('["code"]', "[]"), "proofs"),
    ('{"actions": {"pay": %s}}' % ACTION.replace('["code"]', '"code"'), "proofs"), ('{"actions": {"pay": %s}}' % ACTION.replace("strictness", "strictnes"), "pay"),
    ('{"actions": {"pay": %s}}' % ACTION.replace("}", ', "x": 1}'), "pay"),
])
def test_wrong_settings_are_explained_and_not_kept(command, owner, text, says):
    command("add", "shop")
    done = command("settings", "shop", text=text)
    assert done.returncode != 0 and says in done.stderr.lower() and "Traceback" not in done.stderr, done.stderr
    assert owner.execute("SELECT count(*) FROM engine.app_settings").fetchone() == (0,)


def test_settings_for_an_app_that_is_not_there(command):
    done = command("settings", "nobody", text="{\"actions\": {%s}}" % LOGIN)
    assert done.returncode != 0 and "no app" in done.stderr


def test_a_change_by_the_command_is_written_down_without_a_name(command, owner):
    """The screens show it as made by the command: nobody logged in for it (issue 58)."""
    owner.execute("DELETE FROM dashboard.app_changes")
    command("add", "shop")
    command("limits", "shop", "--questions", 7)
    command("settings", "shop", text="{\"actions\": {%s}}" % LOGIN)
    changes = owner.execute("SELECT what, details - 'key', analyst, changed_at > now() - interval '1 minute' FROM dashboard.app_changes WHERE app = 'shop' ORDER BY id").fetchall()
    assert changes == [("app_added", {}, None, True), ("key_added", {"test": False}, None, True), ("limits", {"questions": [50, 7]}, None, True),
                       ("settings", {"number": 1}, None, True)]
