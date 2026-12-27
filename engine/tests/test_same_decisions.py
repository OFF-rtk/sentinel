"""
Fixed sessions give the same decisions and scores on v2.1 and on this version, except the ones listed below.

The sessions are in replay/sessions.py. They go through the real API with a fixed clock:

| Run | Engine | Storage | Location file |
|---|---|---|---|
| old | tag v2.1 | in memory | yes |
| new | this version | in memory | yes |
| postgres | this version | Postgres from the local stack | yes |
| old_down | tag v2.1 | every database call fails | no |
| new_down | this version | every database call fails | no |

Compared exactly: every answer (status, decision, full score, mode), every audit record as the engine built it and
as the storage holds it, the learned models (windows, version, checksum of the model itself) and the stored devices
and places. "limits" adds decisions in small steps on both sides of every limit.

A change that is meant to alter decisions writes them into CHANGED_DECISIONS, with the reason. In these sessions only the
decisions may differ from v2.1, exactly as listed; every other session has to be the same in every part.

Changed by issue 19 (P-037): typing goes on from one batch to the next, so sessions with several batches give more windows.
- Bots with new accounts ("typing-*") and "travel-*": every question now finds new typing, so the cold start no longer
  asks for more after every second question, and its strikes no longer add up to a block.
- "person-*" and "owner", a real recording: the model has 50 windows sooner and then judges its own user too strictly
  (P-039). v2.1 does the same as soon as it has 50 windows.
- "takeover-bot": what the bot types is learned faster too, so it looks like the owner sooner. Issue 23 stops that.
- "other-typist-*": the owner's model learned other windows before. One BLOCK becomes a CHALLENGE, the rest stays.

Changed by issue 21: the app starts each session, so run_engine.py does that for this version.
- "nothing-streamed": the session is known from its start, so it is judged like any other. The answer is still CHALLENGE, with
  another risk and mode.
- "too-fast": a banned user is limited too. On v2.1 all 12 questions within a second are answered, now the last 2 are refused.
"""

import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from itertools import zip_longest
from pathlib import Path

import psycopg
import pytest

from tests.replay.sessions import all_sessions

ENGINE = Path(__file__).resolve().parents[1]
MAXMIND_TEST_FILE = ENGINE / "tests" / "assets" / "location" / "GeoLite2-City-Test.mmdb"

# Session: (decisions on v2.1, decisions now), one letter per question: Allow, Challenge, Block.
CHANGED_DECISIONS = {
    "person-0": ("AAAAAAAAAAAA", "AAAAAABBBBBB"),
    "person-1": ("CCCBBBBBBBBB", "BBBBBBBBBBBB"),
    "person-2": ("BBBBBBBBBBBB", "BBBABBBBBBBB"),
    "owner": ("AAAAAAAABBBB", "AACBBBBBBBBB"),
    "other-typist-steady": ("CBBBB", "CBBBB"),
    "other-typist-close": ("CBBBB", "CBBBB"),
    "other-typist-slow": ("BBBBB", "CBBBB"),
    "takeover-bot": ("AAAAACCCC", "AAAAAAAAA"),
    **{f"travel-{place}": ("CACA", "CAAA") for place in ("london", "milton", "london-again")},
    **{f"typing-{n}": ("CACACACB", "CAAAAAAA") for n in range(8)},
    "nothing-streamed": ("CC", "CC"),
}
# Their sessions now end calmly, so the device is saved as known. No other account gets or loses one.
SAVED_DEVICE_NOW = {f"typist_{n}" for n in range(8)}
# Without a database no model is stored, so only the sessions that wait for new typing differ.
CHANGED_WHEN_DOWN = {
    "owner": ("CACACACBBBBB", "CAAAAAAAAAAA"),
    **{name: change for name, change in CHANGED_DECISIONS.items() if name.startswith(("travel-", "typing-", "nothing-"))},
}
LIMITED_NOW = "too-fast"


def old_engine(folder):
    """The engine as it was at tag v2.1, unpacked from git."""
    packed = subprocess.run(["git", "archive", "v2.1", "."], cwd=ENGINE, capture_output=True)
    assert packed.returncode == 0, "tag v2.1 is missing: git fetch origin tag v2.1"
    tarfile.open(fileobj=io.BytesIO(packed.stdout)).extractall(folder, filter="data")
    return folder


@pytest.fixture(scope="module")
def runs(tmp_path_factory, database):
    base = tmp_path_factory.mktemp("replay")
    old = old_engine(base / "v2.1")
    with psycopg.connect(database["owner"], autocommit=True) as conn:  # other tests use this database too
        conn.execute("TRUNCATE engine.user_context, engine.user_behavior_models, engine.audit_logs")

    def run(name, engine, storage, location):
        work = base / name
        (work / "assets").mkdir(parents=True)
        if location:
            shutil.copy(MAXMIND_TEST_FILE, work / "assets" / "GeoLite2-City.mmdb")
        done = subprocess.run(
            [sys.executable, ENGINE / "tests" / "replay" / "run_engine.py",
             "--engine", engine, "--storage", storage, "--out", work / "out.json"],
            cwd=work, capture_output=True, text=True, timeout=300,
            env={**os.environ, "PYTHONHASHSEED": "0", "DATABASE_URL": database["engine"],
                 "OWNER_DATABASE_URL": database["owner"]},
        )
        assert done.returncode == 0, done.stderr[-3000:]
        return name, json.loads((work / "out.json").read_text())

    plan = [("old", old, "fake", True), ("new", ENGINE, "fake", True), ("postgres", ENGINE, "postgres", True),
            ("old_down", old, "down", False), ("new_down", ENGINE, "down", False)]
    with ThreadPoolExecutor(3) as pool:  # each run needs about 250 MB of memory
        return dict(pool.map(lambda p: run(*p), plan))


def test_the_sessions_cover_what_matters(runs):
    """A comparison of nothing would pass too: check that every decision and both models are in it."""
    old = runs["old"]
    seen = Counter((status, (body or {}).get("decision")) for _, _, status, body in old["answers"])
    assert {(200, "ALLOW"), (200, "CHALLENGE"), (200, "BLOCK"), (204, None), (400, None), (429, None)} <= set(seen)
    modes = {(body or {}).get("mode") for *_, body in old["answers"]}
    assert {"NORMAL", "CHALLENGE", "BANNED"} <= modes
    assert {m[1] for m in old["models"]} == {"keyboard_hst", "keyboard_identity"}
    assert max(m[2] for m in old["models"]) > 50
    assert len(old["stored_logs"]) == len(old["logs"]) > 0
    for limits in ("normal", "challenge", "trusted"):
        assert {"ALLOW", "CHALLENGE", "BLOCK"} == {a["decision"] for name, _, a in old["limits"] if name == limits}
    assert {"GB", "US"} <= {log["network_context"]["geo_location"]["country"] for log in old["logs"]}


def unchanged(part, entries, changed):
    """The entries of a part that have nothing to do with the changed sessions."""
    if changed:  # a comparison with v2.1
        changed = {*changed, LIMITED_NOW}
    names = {s: steps[0]["body"] for s, steps in all_sessions().items() if s in changed}
    users = {body.get("user_id") or body["request_context"]["user_id"] for body in names.values()}
    session_of = {"answers": lambda e: e[0], "logs": lambda e: e["actor"]["session_id"],
                  "stored_logs": lambda e: e[1]["actor"]["session_id"]}
    if part in session_of:
        return [e for e in entries if session_of[part](e) not in changed]
    return [e for e in entries if part == "limits" or e[0] not in users]


@pytest.mark.parametrize("before, after, changed", [
    ("old", "new", CHANGED_DECISIONS), ("new", "postgres", {}), ("old_down", "new_down", CHANGED_WHEN_DOWN)],
    ids=["old-new", "new-postgres", "old_down-new_down"])
@pytest.mark.parametrize("part", ["answers", "limits", "logs", "stored_logs", "models", "contexts"])
def test_identical(runs, before, after, changed, part):
    old, new = (unchanged(part, runs[run][part], changed) for run in (before, after))
    different = [(o, n) for o, n in zip_longest(old, new) if o != n]
    evaluations = sum(path == "/evaluate" for _, path, *_ in runs[before]["answers"])
    print(f"\n{before} -> {after}: {len(old)} {part}, {len(different)} different"
          + (f" ({evaluations} of them decisions)" if part == "answers" else ""))
    assert len(old) == len(new)
    assert old or not runs[before][part], "nothing is left to compare"
    assert not different, different[:3]


@pytest.mark.parametrize("before, after, changed", [
    ("old", "new", CHANGED_DECISIONS), ("old_down", "new_down", CHANGED_WHEN_DOWN)], ids=["old-new", "old_down-new_down"])
def test_only_the_listed_decisions_change(runs, before, after, changed):
    def decisions(run):
        found = {name: "" for name in changed}
        for name, path, status, body in runs[run]["answers"]:
            if name in changed:
                assert status == (200 if path == "/evaluate" else 204), (name, path, status)
                found[name] += body["decision"][0] if path == "/evaluate" else ""
        return found

    old, new = decisions(before), decisions(after)
    assert {name: (old[name], new[name]) for name in changed} == changed


@pytest.mark.parametrize("before, after", [("old", "new"), ("old_down", "new_down")])
def test_a_banned_user_is_limited_and_nothing_else_changes_for_them(runs, before, after):
    old, new = ([a for a in runs[run]["answers"] if a[0] == LIMITED_NOW] for run in (before, after))
    assert new[:-2] == old[:-2]
    assert [a[3]["mode"] for a in old[-2:]] == ["BANNED"] * 2 and [a[2] for a in new[-2:]] == [429] * 2


def test_only_the_listed_accounts_get_a_known_device(runs):
    old, new = ({user: (devices, *rest) for user, devices, *rest in runs[run]["contexts"]} for run in ("old", "new"))
    assert {user for user in old.keys() | new.keys() if old.get(user) != new.get(user)} == SAVED_DEVICE_NOW
