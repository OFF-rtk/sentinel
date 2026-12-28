"""
Fixed sessions give the same decisions and scores on v2.1 and on this version, except the ones listed below.

The sessions are in replay/sessions.py. They go through the real API with a fixed clock:

| Run | Engine | Storage | Location file |
|---|---|---|---|
| old | tag v2.1 | in memory | yes |
| new | this version | in memory | yes |
| postgres | this version | Postgres from the local stack | yes |
| down | this version | every database call fails | no |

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
- "too-fast": a blocked session is limited too. On v2.1 all 12 questions within a second are answered, now the last 2 are refused.

Changed by issue 22: a block stops a session, one sign never blocks, and missing proof adds no strike.
- "mouse-only", a real recording: 16 of 20 answers were BLOCK, only because the person didn't type. Now all are CHALLENGE.
- "person-*" and "owner": strange typing on a known device is a CHALLENGE. The typing model still judges its own user too strictly.
- "other-typist-*" and "takeover-bot": the same rule for someone else on the owner's device, which the engine can't tell from the above.
  They are asked for more proof, no longer blocked. The bot is challenged from its fourth question on.
- "mouse-jump": clicks without movement alone are a CHALLENGE.
- "mouse-line": still blocked, now for an hour. Its tries get one answer per 10 seconds.
- "too-fast": no typing, so 10 times CHALLENGE instead of a ban after the third.
- "same-eval": the same answer as before, with one record instead of two.
- Without a database there is no answer (503): it could not be recorded. v2.1 answered, without a record.

Changed by issue 23: a device is known only after a proof, typing is strange only after a long run, and only proven sessions teach. The
laptops of the honest people were proven on an earlier day (HONEST in replay/sessions.py). No session here gets a proof of its own.
- "typing-*", "empty-device", "no-device", "mouse-speed", "new-device": no known device, so never an ALLOW. Nothing is learned or saved.
- "person-*": the recorded person is allowed. The 3 CHALLENGEs of "person-1" come from the mouse: the replay cuts that recording in
  pieces, so clicks lose the movement before them.
- "owner": 5 of 12 are a CHALLENGE. The start of the recording has many corrections, and here it looks strange for 20 windows in a row.
- "takeover-bot", "other-typist-*", at the owner's own desk: challenged once 20 windows were strange. "close" types like people in
  general and is allowed: nothing here tells it from the owner. Before, both were challenged, the owner too.
- "travel-milton": London to Milton (Washington) in two minutes. The last place is saved now, so it is noticed.
- "limits-*" above the upper limit: no risk alone blocks any more, so these made-up mouse scores (no mouse rule gives 0.95) are a CHALLENGE.
- "mouse-only", "script", "old-batch": who doesn't type needs no extra proof on a known device.
Changed by issue 25: no decision. Without a database a keyboard batch gets 503 instead of 204, because its typing can't be judged.

Changed by issue 42, in five sessions that were added for it (before it: "CBB-" for "jump-and-clicks", "BB--" for the others). No older session changes.
- "edge": the cursor pushed along the edge of the screen, x always 0, on a known device. No robot, so allowed.
- "edge-stranger": the same on a device nobody proved. Never blocked, never allowed.
- "jump-and-clicks": one jump of the cursor and clicks without movement in one login. Asked for proof, no longer blocked.
- "corner", "corner-stranger": out of the corner of the screen and back into it, so the loop ends on its first pixel. That was taken for a straight line.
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

from tests.replay.sessions import HONEST, all_sessions

ENGINE = Path(__file__).resolve().parents[1]
MAXMIND_TEST_FILE = ENGINE / "tests" / "assets" / "location" / "GeoLite2-City-Test.mmdb"

# Session: (decisions on v2.1, decisions now), one letter per question: Allow, Challenge, Block, - for refused (429).
CHANGED_DECISIONS = {
    "person-0": ("AAAAAAAAAAAA", "AAAAAAAAAAAA"),
    "person-1": ("CCCBBBBBBBBB", "CCCAAAAAAAAA"),
    "person-2": ("BBBBBBBBBBBB", "AAAAAAAAAAAA"),
    "owner": ("AAAAAAAABBBB", "AAAAACCCCCAA"),
    "other-typist-steady": ("CBBBB", "AACCC"),
    "other-typist-slow": ("BBBBB", "AACCC"),
    "other-typist-close": ("CBBBB", "AAAAA"),
    "mouse-only": ("CCCCBBBBBBBBBBBBBBBB", "AAAAAAAAAAAAAAAAAAAA"),
    "takeover-bot": ("AAAAACCCC", "AACCCCCCC"),
    "new-device": ("C", "C"),
    "travel-london": ("CACA", "AAAA"),
    "travel-milton": ("CACA", "CCCC"),
    "travel-london-again": ("CACA", "AAAA"),
    **{f"typing-{n}": ("CACACACB", "CCCCCCCC") for n in range(8)},
    "mouse-jump": ("CBBBBB", "CCCCCC"),
    "mouse-line": ("BBBBBB", "BB--B-"),
    "mouse-speed": ("CCCCCC", "CCCCCC"),
    "nothing-streamed": ("CC", "CC"),
    "no-device": ("C", "C"),
    "empty-device": ("AC", "CC"),
    "script": ("C", "A"),
    "same-eval": ("AA", "AA"),
    "old-batch": ("C", "A"),
    "too-fast": ("CCCBBBBBBBBB", "CCCCCCCCCC--"),
    "edge": ("BBBB", "AAAA"),
    "edge-stranger": ("BBBB", "CCCC"),
    "jump-and-clicks": ("CBBB", "CCCC"),
    "corner": ("BBBB", "AAAA"),
    "corner-stranger": ("BBBB", "CCCC"),
}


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
        conn.execute("TRUNCATE engine.user_context, engine.user_behavior_models, engine.audit_logs, engine.blocks")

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
            ("down", ENGINE, "down", False)]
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


def above_the_upper_limit(runs):
    """The sessions that decide_around_the_limits made and v2.1 blocked for their risk alone."""
    return {f"limits-{name}-{hundredths}" for name, hundredths, answer in runs["old"]["limits"] if answer["decision"] == "BLOCK"}


def unchanged(part, entries, changed):
    """The entries of a part that have nothing to do with the changed sessions."""
    names = {s: steps[0]["body"] for s, steps in all_sessions().items() if s in changed}
    if part == "limits":
        return [e for e in entries if f"limits-{e[0]}-{e[1]}" not in changed]
    users = {body.get("user_id") or body["request_context"]["user_id"] for body in names.values()}
    session_of = {"answers": lambda e: e[0], "logs": lambda e: e["actor"]["session_id"],
                  "stored_logs": lambda e: e[1]["actor"]["session_id"]}
    if part in session_of:
        return [e for e in entries if session_of[part](e) not in changed]
    return [e for e in entries if e[0] not in users]


PARTS = ["answers", "limits", "logs", "stored_logs", "models"]


@pytest.mark.parametrize("before, after, changed, part", [
    *[("old", "new", CHANGED_DECISIONS, part) for part in PARTS],
    *[("new", "postgres", {}, part) for part in (*PARTS, "contexts")]], ids=lambda v: v if isinstance(v, str) else "")
def test_identical(runs, before, after, changed, part):
    if before == "old":
        changed = {*changed, *above_the_upper_limit(runs)}
    old, new = (unchanged(part, runs[run][part], changed) for run in (before, after))
    if (before, part) == ("old", "models"):
        new = [m for m in new if m[1] != "keyboard_identity"]  # v2.1 never made this model in normal use (PRIV-4)
    different = [(o, n) for o, n in zip_longest(old, new) if o != n]
    evaluations = sum(path == "/evaluate" for _, path, *_ in runs[before]["answers"])
    print(f"\n{before} -> {after}: {len(old)} {part}, {len(different)} different"
          + (f" ({evaluations} of them decisions)" if part == "answers" else ""))
    assert len(old) == len(new)
    assert old or not runs[before][part], "nothing is left to compare"
    assert not different, different[:3]


def test_no_risk_alone_blocks_any_more(runs):
    was, now = ([a for *_, a in runs[run]["limits"]] for run in ("old", "new"))
    assert Counter(a["decision"] for a in was)["BLOCK"] == len(above_the_upper_limit(runs)) > 0
    assert "BLOCK" not in {a["decision"] for a in now}
    for old, new in zip(was, now, strict=True):
        if old["decision"] == "BLOCK":
            assert (new["decision"], new["risk"]) == ("CHALLENGE", old["risk"])


def answers_of(runs, run, name):
    return [a for a in runs[run]["answers"] if a[0] == name]


def test_only_the_listed_decisions_change(runs):
    def decisions(run, name):
        return "".join("-" if status == 429 else body["decision"][0] for _, path, status, body in answers_of(runs, run, name)
                       if path == "/evaluate")

    def batches(run, name):
        return [(path, status) for _, path, status, _ in answers_of(runs, run, name) if path != "/evaluate"]

    assert {name: (decisions("old", name), decisions("new", name)) for name in CHANGED_DECISIONS} == CHANGED_DECISIONS
    for name in CHANGED_DECISIONS:
        assert batches("old", name) == batches("new", name), name


def test_the_same_question_has_one_answer_and_now_one_record(runs):
    assert answers_of(runs, "old", "same-eval") == answers_of(runs, "new", "same-eval")
    old, new = ([log for _, log in runs[run]["stored_logs"] if log["actor"]["session_id"] == "same-eval"] for run in ("old", "new"))
    assert old == new * 2


def test_without_a_database_nobody_gets_an_answer(runs):
    statuses = Counter((path, status) for _, path, status, _ in runs["down"]["answers"])
    assert {status for path, status in statuses if path == "/evaluate"} == {429, 503}
    assert {status for path, status in statuses if path == "/stream/keyboard"} == {503}  # since issue 25
    mouse = [[a[:3] for a in runs[run]["answers"] if a[1] == "/stream/mouse"] for run in ("down", "new")]
    assert mouse[0] == mouse[1]
    assert not runs["down"]["contexts"] and not runs["down"]["models"]


def test_only_proven_devices_are_known(runs):
    """v2.1 also remembered the bots' own devices."""
    assert {user for user, _ in runs["old"]["contexts"]} - HONEST
    assert dict(runs["new"]["contexts"]) == {user: ["laptop"] for user in HONEST}


def test_a_bot_at_the_owners_desk_teaches_nothing(runs):
    def learned(run, user):
        return {m[1]: m[2] for m in runs[run]["models"] if m[0] == user}

    assert len(set(learned("new", "person").values())) == 1  # both models learn the same windows
    assert not [m for m in runs["new"]["models"] if m[0] not in HONEST]
