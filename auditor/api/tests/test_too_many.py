"""
Records that wait for a review have an end (P-107). No model is asked.

- Of one user at most 300 blocks, 300 challenges and 300 allowed actions wait. The rest gets no review: it becomes one case for a person, and nothing is cleared
- After 24 hours without a review a record goes to a person by itself, or many of one user as one case
"""

import psycopg
import pytest

from conftest import ADDRESS, query

FLOOD, MOST = "sentinel:no-account", 300


def job(most=500):
    place = 1
    while place := query("SELECT engine.remove_old_data('waiting', %s, %s)", (most, place))[0][0]:
        pass


def flood(count, user=FLOOD, app="first", decision="CHALLENGE", risk="0.5", signs='["unknown_device"]', action="login"):
    """Many records at once, as the trigger adds them."""
    query("""INSERT INTO engine.audit_logs (app, event_id, payload)
             SELECT %s, 'evt_' || gen_random_uuid(), jsonb_build_object('actor', jsonb_build_object('user_id', %s::text),
                 'action_context', jsonb_build_object('action_type', %s::text),
                 'sentinel_analysis', jsonb_build_object('decision', %s::text, 'risk_score', %s::jsonb, 'anomaly_vectors', %s::jsonb)) FROM generate_series(1, %s)""",
          (app, user, action, decision, risk, signs, count))


def a_day_later():
    query("UPDATE auditor.review_queue SET created_at = created_at - interval '25 hours'")


def waiting(user=FLOOD, app="first"):
    return query("SELECT count(*) FROM auditor.review_queue WHERE user_id = %s AND app = %s", (user, app))[0][0]


def results(user=FLOOD, app="first"):
    return dict(query("SELECT outcome, count(*) FROM auditor.reviews WHERE user_id = %s AND app = %s GROUP BY 1", (user, app)))


def case(user=FLOOD):
    return query("SELECT stands_for, reason FROM auditor.reviews WHERE stands_for IS NOT NULL AND user_id = %s ORDER BY id", (user,))


def test_a_flood_becomes_one_case_and_nothing_is_cleared():
    flood(3000)
    job()
    assert waiting() == MOST
    assert results() == {"WAITS_FOR_PERSON": 1, "NOT_REVIEWED": 2699}
    [(stands_for, reason)] = case()
    assert stands_for == 2700 and "2,700 records" in reason and "none was cleared" in reason
    [(event,)] = query("SELECT event_id FROM auditor.reviews WHERE stands_for IS NOT NULL")
    assert query("SELECT count(*) FROM auditor.reviews WHERE outcome = 'NOT_REVIEWED' AND reason LIKE %s", (f"%{event}%",)) == [(2699,)]
    assert query("SELECT count(*) FROM engine.audit_logs") == [(3000,)]  # every record stays


def test_an_attack_with_a_higher_risk_is_still_reviewed():
    """In the middle of a flood under the same name."""
    flood(400)
    flood(1, risk="0.93")
    flood(400)
    job()
    assert query("SELECT count(*) FROM auditor.review_queue WHERE payload #>> '{sentinel_analysis,risk_score}' = '0.93'") == [(1,)]


def test_a_flood_of_challenges_takes_no_block_along():
    flood(1000)
    flood(3, decision="BLOCK", risk="1.0")
    job()
    assert query("SELECT count(*) FROM auditor.review_queue WHERE priority = 1") == [(3,)]
    flood(500, decision="BLOCK", risk="1.0")
    job()
    assert sorted(n for n, _ in case()) == [203, 700]  # blocks are a case of their own


def test_a_flood_that_already_waited_at_the_update_becomes_one_case():
    """Until this version nothing took them out. The limit comes before the 24 hours, else each is a case of its own."""
    flood(3000)
    flood(2, user="maker")
    a_day_later()
    job()
    assert (waiting(), results()) == (0, {"WAITS_FOR_PERSON": 1, "NOT_REVIEWED": 2999})
    assert [n for n, _ in case()] == [3000]
    assert results("maker") == {"WAITS_FOR_PERSON": 2}  # a few are no flood


def test_many_late_records_of_one_user_are_one_case_also_below_the_limit():
    flood(200)
    a_day_later()
    job()
    assert results() == {"WAITS_FOR_PERSON": 1, "NOT_REVIEWED": 199} and case()[0][0] == 200


def test_what_was_let_in_is_never_pushed_out_by_what_was_refused():
    """The review of PR 72: failed logins in the victim's name, then a thief with a code takes the money. Its risk is lower than that of the logins."""
    flood(330, user="victim")
    flood(1, user="victim", decision="ALLOW", risk="0.0", signs='["mouse_teleportation_1.00"]', action="withdraw")
    flood(330, user="victim")
    job()
    assert query("SELECT payload #>> '{action_context,action_type}' FROM auditor.review_queue WHERE payload #>> '{sentinel_analysis,decision}' = 'ALLOW'") == [("withdraw",)]
    assert results("victim") == {"WAITS_FOR_PERSON": 1, "NOT_REVIEWED": 359}


def test_what_was_let_in_does_not_wait_for_the_reviews_of_what_was_refused(monkeypatch):
    """A flood that goes on uses up its 5 reviews every minute. Else the withdrawal would wait until its day is over. Since issue 76 it doesn't wait for those 5 either."""
    import main
    asked = []
    monkeypatch.setattr(main, "review", lambda record: asked.append(record["engine_decision"]) or main.save_result(record, "RECOMMENDED", "x", "ALLOW") or True)
    flood(20, user="victim")
    flood(1, user="victim", decision="ALLOW", risk="0.0", signs='["mouse_teleportation_1.00"]', action="withdraw")
    while main.review_next_record():
        pass
    assert asked == ["CHALLENGE", "ALLOW"] + ["CHALLENGE"] * 4


def test_too_many_allowed_actions_are_a_case_that_says_so():
    """First those without a sign go, and of them logins first."""
    flood(1, user="u", decision="ALLOW", risk="0.0", signs='["mouse_teleportation_1.00"]', action="withdraw")
    flood(1, user="u", decision="ALLOW", risk="0.0", signs="[]", action="change payout account")
    flood(400, user="u", decision="ALLOW", risk="0.3", signs="[]")
    job()
    kept = dict(query("SELECT payload #>> '{action_context,action_type}', count(*) FROM auditor.review_queue GROUP BY 1"))
    assert kept == {"withdraw": 1, "change payout account": 1, "login": 298}
    [(n, reason)] = case("u")
    assert n == 102 and "102 records" in reason and "engine allowed all of them" in reason
    assert query("SELECT DISTINCT engine_decision FROM auditor.reviews") == [("ALLOW",)]


def test_a_flood_behind_many_others_is_found():
    """The job looks at a part of the queue at a time."""
    query("""INSERT INTO engine.audit_logs (app, event_id, payload) SELECT 'first', 'evt_' || gen_random_uuid(),
             jsonb_build_object('actor', jsonb_build_object('user_id', 'u' || i)) FROM generate_series(1, 300) AS i""")
    flood(310)
    job(20)  # looks at 40 records in a round
    assert waiting() == MOST and case()[0][0] == 10
    assert query("SELECT count(*) FROM auditor.review_queue") == [(600,)]


def test_one_round_stays_small_when_many_users_have_many_late_records():
    """A statement of the engine is stopped after 2 seconds, and then nothing of it counts."""
    for i in range(5):
        flood(300, user=f"many{i}")
    a_day_later()
    left = "SELECT count(*) FROM auditor.review_queue"
    query("SELECT engine.remove_old_data('waiting', 500, 1)")
    assert query(left) == [(900,)]  # two users of 300, then it has done its 500
    job()
    assert query(left) == [(0,)]
    for i in range(5):
        assert [n for n, _ in case(f"many{i}")] == [300]


def test_other_users_and_apps_are_not_touched():
    flood(1000)
    flood(300, user="maker")
    flood(300, app="shop")
    job()
    assert (waiting("maker"), waiting(app="shop"), results("maker"), results(app="shop")) == (300, 300, {}, {})


def test_a_flood_that_goes_on_adds_to_its_case_until_a_person_judged_it():
    flood(400)
    job()
    flood(50)
    job()
    assert [n for n, _ in case()] == [150] and "150 records" in case()[0][1]
    query("INSERT INTO dashboard.verdicts (event_id, app, verdict, reason, analyst) SELECT event_id, app, 'BLOCK', 'x', 'a@example.com' FROM auditor.reviews "
          "WHERE stands_for IS NOT NULL")
    flood(20)
    job()
    assert [n for n, _ in case()] == [150, 20]  # what came later was not in the verdict
    query("TRUNCATE dashboard.verdicts")


def test_it_is_a_new_case_every_hour():
    flood(400)
    job()
    query("UPDATE auditor.reviews SET created_at = created_at - interval '2 hours'")
    flood(10)
    job()
    assert [n for n, _ in case()] == [100, 10]


def test_after_24_hours_a_record_goes_to_a_person():
    """The auditor was stopped, say. A few records of a user are no flood, so each is a case."""
    flood(3, user="maker")
    flood(2, user="tester")
    query("UPDATE auditor.review_queue SET created_at = now() - interval '25 hours' WHERE user_id = 'maker'")
    job()
    assert (waiting("maker"), results("maker"), waiting("tester"), case("maker")) == (0, {"WAITS_FOR_PERSON": 3}, 2, [])
    assert "24 hours" in query("SELECT reason FROM auditor.reviews LIMIT 1")[0][0]


def test_after_a_day_without_the_auditor_no_ordinary_request_becomes_a_case():
    """Every request waits in the queue. Those that the engine allowed without any sign would bury the others."""
    query("""INSERT INTO engine.audit_logs (app, event_id, payload)
             SELECT 'first', 'evt_' || i, jsonb_build_object('actor', jsonb_build_object('user_id', 'u' || i), 'sentinel_analysis',
                 jsonb_build_object('decision', d, 'risk_score', 0.1, 'anomaly_vectors', signs::jsonb))
             FROM (VALUES (1, 'ALLOW', '[]'), (2, 'ALLOW', '["mouse_jump"]'), (3, 'ALLOW', NULL), (4, 'CHALLENGE', '[]'), (5, 'BLOCK', '[]')) AS of (i, d, signs)""")
    query("UPDATE auditor.review_queue SET created_at = now() - interval '25 hours'")
    job()
    assert query("SELECT event_id FROM auditor.reviews WHERE outcome = 'WAITS_FOR_PERSON' ORDER BY 1") == [("evt_2",), ("evt_3",), ("evt_4",), ("evt_5",)]
    assert query("SELECT event_id, outcome FROM auditor.reviews WHERE outcome <> 'WAITS_FOR_PERSON'") == [("evt_1", "NOT_REVIEWED")]
    assert query("SELECT count(*) FROM auditor.review_queue") == [(0,)]


def test_a_record_under_review_is_left_alone():
    flood(301)
    with psycopg.connect(ADDRESS["auditor"]) as auditor:
        held, = auditor.execute("SELECT id FROM auditor.review_queue ORDER BY id DESC LIMIT 1 FOR UPDATE").fetchone()
        job()
        assert query("SELECT count(*) FROM auditor.review_queue WHERE id = %s", (held,)) == [(1,)]
        assert waiting() == MOST


@pytest.mark.parametrize("risk", ['"high"', "null", "1e400", "-5", "{}"])
def test_a_strange_risk_stops_nothing(risk):
    """The engine writes a number. A record it should never have written must not stop the job, and stays for the review."""
    flood(350)
    flood(1, risk=risk)
    job()
    assert waiting() == MOST


def test_what_the_job_ended_does_not_use_up_the_users_reviews(monkeypatch):
    """5 reviews a minute: those are for the AI's own."""
    import main
    asked = []
    monkeypatch.setattr(main, "review", lambda record: asked.append(1) or main.save_result(record, "RECOMMENDED", "x", "ALLOW") or True)
    flood(1000)
    job()
    while main.review_next_record():
        pass
    assert len(asked) == 4  # the case for a person counts as one

