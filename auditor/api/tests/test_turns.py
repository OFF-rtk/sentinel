"""Whose record is reviewed next, and how many the AI gets (issue 76). The real review runs; only the AI's answer is fixed."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import query, verdict

API = Path(__file__).resolve().parents[1]
MANY = 1000


@pytest.fixture
def main(fake_embeddings, provider, monkeypatch):
    import main
    provider.answers = [verdict("ALLOW")]
    monkeypatch.setattr(main, "MOST_PER_APP", MANY, raising=False)  # the tests of that limit set their own
    return main


def review_all(main, most=2000):
    for _ in range(most):
        if not main.review_next_record():
            return
    pytest.fail("the queue never got empty")


def asked():
    """The records that the AI got, in that order."""
    return [e for (e,) in query("SELECT event_id FROM auditor.agent_traces WHERE agent_role = 'JUDGE' AND status = 'THINKING' ORDER BY id")]


def results():
    return dict(query("SELECT event_id, outcome FROM auditor.reviews"))


def later(seconds=61):
    for table, columns in (("auditor.reviews", ["created_at"]), ("auditor.agent_traces", ["created_at"]), ("auditor.review_queue", ["created_at", "not_before"])):
        query(f"UPDATE {table} SET " + ", ".join(f"{c} = {c} - {seconds} * interval '1 second'" for c in columns))


# --- Turns

def test_a_withdrawal_behind_failed_logins_of_40_names_is_among_the_first(main, evaluate):
    """The scene of the review of PR 72. There 200 reviews by the AI came before the withdrawal."""
    for name in range(40):
        for _ in range(10):
            evaluate(user=f"name_{name}", risk=0.5, decision="CHALLENGE")
    withdrawal = evaluate(user="victim", risk=0.0, decision="ALLOW")
    while withdrawal not in asked():
        assert main.review_next_record()
    print(f"\nthe withdrawal was review {len(asked())}")
    assert len(asked()) <= 2


def test_blocks_challenges_and_allowed_actions_take_turns(main, evaluate):
    kinds = ("BLOCK", "CHALLENGE", "ALLOW")
    of = {evaluate(user=f"{kind}_{n}", decision=kind): kind for kind in reversed(kinds) for n in range(4)}
    review_all(main)
    assert [of[e] for e in asked()] == [*kinds] * 4


@pytest.mark.parametrize("flood", ["BLOCK", "CHALLENGE", "ALLOW"])
def test_no_kind_can_keep_the_others_out(main, evaluate, flood):
    """Must not: a refused question is never reviewed. New records of the flood come before each turn."""
    others = {evaluate(user="other", decision=kind) for kind in {"BLOCK", "CHALLENGE", "ALLOW"} - {flood}}
    for n in range(6):
        evaluate(user=f"new_{n}", decision=flood)
        assert main.review_next_record()
    assert others <= set(asked()[:3])


@pytest.mark.parametrize("kind", ["BLOCK", "CHALLENGE", "ALLOW"])
def test_one_users_flood_does_not_delay_another_user(main, evaluate, kind):
    for _ in range(30):
        evaluate(user="flood", decision=kind)
    other = evaluate(user="other", decision=kind)
    review_all(main)
    assert asked().index(other) <= 1


def test_new_names_do_not_keep_a_user_out_who_had_a_turn(main, evaluate):
    """Whoever had a review waits behind those who were there by then, and not behind all who come later."""
    first, second = evaluate(user="a"), evaluate(user="a")
    behind = evaluate(user="b")
    assert main.review_next_record()
    for n in range(10):
        evaluate(user=f"new_{n}")
    review_all(main)
    assert asked()[:3] == [first, behind, second]


def test_one_apps_flood_does_not_delay_another_app(main, evaluate):
    for n in range(30):
        evaluate(user=f"u{n}", decision="BLOCK", app="shop")
    other = [evaluate(user=f"u{n}", decision="ALLOW", app="bank") for n in range(3)]
    review_all(main)
    assert {asked().index(e) // 2 for e in other} == {0, 1, 2}  # one in each pair


def test_ordinary_requests_go_on_during_a_flood_and_do_not_stop_it(main, evaluate):
    """They need no AI, so many of them are one turn. One for each review would let them pile up; all of them at once would hold up the others."""
    quiet = [evaluate(user=f"q{n}", risk=0.0, decision="ALLOW", signs=()) for n in range(60)]
    for n in range(10):
        evaluate(user=f"u{n}", decision="CHALLENGE")
    before = []
    while main.review_next_record():
        before.append((len(asked()), len(results().keys() & set(quiet))))
    cleared = {reviews: done for reviews, done in before}  # after so many reviews by the AI: so many cleared
    assert cleared[1] == 20 and cleared[2] == 40 and cleared[3] == 60


def test_looking_whether_a_code_was_typed_does_not_hold_up_the_others(main, evaluate):
    """Each look takes time, the AI isn't asked, and nothing is written about it (D-074)."""
    login = {"action_context": {"action_type": "Login"}}
    for n in range(50):
        evaluate(user=f"u{n}", risk=0.5, decision="CHALLENGE", signs=("unknown_device",), says=login)
    withdrawal = evaluate(user="victim", risk=0.0, decision="ALLOW")
    looks = 0
    while withdrawal not in results():
        assert main.review_next_record()
        looks += 1
    assert looks <= 21


def test_every_record_gets_exactly_one_review(main, evaluate):
    """Must not: one is never reviewed, or twice."""
    events = [evaluate(user=f"u{n % 7}", decision=("BLOCK", "CHALLENGE", "ALLOW")[n % 3], app=("shop", "bank")[n % 2]) for n in range(84)]
    main.MOST_PER_APP = 9  # put back by the fixture
    for _ in range(30):
        review_all(main)
        later()
    assert sorted(asked()) == sorted(events) == sorted(results())
    assert query("SELECT count(*) FROM auditor.review_queue") == [(0,)]


def test_a_long_flood_does_not_stop_the_choosing(main, evaluate):
    """1,100 users had a review in the last hour and one of them floods: Postgres must not read the flood once for each, also when its
    statistics are from a moment when the flood was all there was. That took 7 seconds, and the auditor gives up after 5 (P-155)."""
    query("""INSERT INTO auditor.reviews (app, event_id, user_id, engine_decision, outcome, created_at)
             SELECT 'first', 'old_' || i, 'n' || i, 'CHALLENGE', 'WAITS_FOR_PERSON', now() - i * interval '3 seconds' FROM generate_series(1, 1100) AS i""")
    query("""INSERT INTO auditor.review_queue (app, event_id, payload) SELECT 'first', 'flood_' || i, jsonb_build_object('actor', jsonb_build_object('user_id', 'n1'),
             'sentinel_analysis', jsonb_build_object('decision', 'CHALLENGE', 'risk_score', 0.5, 'anomaly_vectors', '["x"]'::jsonb)) FROM generate_series(1, 40000) AS i""")
    query("ANALYZE auditor.review_queue")
    with main.connect() as conn:
        conn.execute("SET statement_timeout = '1s'")
        assert conn.execute(main.CLAIM, {"app": "first", "kind": 2, "quiet": False}).fetchone()


# --- The upper end per app

def test_an_app_has_an_upper_end_of_reviews_in_a_minute(main, evaluate):
    main.MOST_PER_APP = 7
    for n in range(20):
        evaluate(user=f"u{n}", app="shop")
    review_all(main)
    assert len(asked()) == 7
    others = {evaluate(user=f"u{n}", app="bank") for n in range(3)}
    review_all(main)
    assert others <= set(asked()) and len(asked()) == 10  # its flood takes nothing from another app
    assert query("SELECT count(*), max(tries) FROM auditor.review_queue") == [(13, 0)]  # they wait, and nothing went wrong
    later()
    review_all(main)
    assert len(asked()) == 17


def test_a_review_that_fails_counts_too(main, evaluate, provider):
    """The provider may have been paid for it."""
    main.MOST_PER_APP = 4
    provider.answers = [RuntimeError("the service is away")]
    for n in range(10):
        evaluate(user=f"u{n}")
    review_all(main)
    assert len(asked()) == 4


def test_what_needs_no_ai_goes_on_at_the_upper_end(main, evaluate):
    main.MOST_PER_APP = 2
    for n in range(5):
        evaluate(user=f"u{n}")
    staff = evaluate(user="staff", risk=0.0, decision="ALLOW", signs=(), says={"actor": {"user_id": "staff", "role": "admin", "session_age_seconds": 60}})
    quiet = [evaluate(user=f"q{n}", risk=0.0, decision="ALLOW", signs=()) for n in range(50)]
    review_all(main)
    assert len(asked()) == 2
    assert all(results().get(e) == "CLEARED" for e in quiet)
    if staff not in results():
        assert query("SELECT tries FROM auditor.review_queue WHERE event_id = %s", (staff,)) == [(0,)]
    for _ in range(4):
        later()
        review_all(main)
    assert results()[staff] == "RECOMMENDED"


def setting(value):
    return subprocess.run([sys.executable, "-c", "from agents.reviews import MOST_PER_APP; print(MOST_PER_APP)"], cwd=API, capture_output=True, text=True,
                          env={**os.environ, "AUDITOR_REVIEWS_PER_MINUTE": value})


@pytest.mark.parametrize("value, most", [("", "20"), ("3", "3")])
def test_the_upper_end_is_a_setting_with_a_default(value, most):
    assert setting(value).stdout.split()[-1] == most


@pytest.mark.parametrize("value", ["0", "-1", "many", "1.5"])
def test_a_wrong_setting_stops_the_start_and_says_why(value):
    """0 would mean that nothing is ever reviewed."""
    got = setting(value)
    assert got.returncode != 0 and "AUDITOR_REVIEWS_PER_MINUTE" in got.stderr
