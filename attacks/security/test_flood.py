"""A flood of failed logins, in the victim's name or in many others, to hide what the thief then does (review of PR 72). The thief has the password and a code.
Needs the code of issues 55 and 76. The hourly job is called here as the engine calls it. Empties the copy's review queue."""
import unittest
from common import *
from test_priv29_31_32_a2_auditor import review_queue
from test_two_apps import new_app
from test_v1_contract import Visit, load_settings


def job():
    place = "1"
    while (place := sql(f"SELECT coalesce(engine.remove_old_data('waiting', 500, {place}), 1)")) != "0":
        pass


def ready_app():
    app, key = new_app()
    load_settings(app)
    until = time.time() + 70  # settings count within 60 seconds
    while Visit(key, "u").ask("withdraw", "u") == "unknown_action" and time.time() < until:
        time.sleep(2)
    return app, key


def take_the_money(key, victim):
    """With a stolen code, by a program: clicks without movement."""
    thief = Visit(key, victim, device="thiefs")
    code = thief.report("proof_passed", victim, proof="code")
    at = time.time() * 1000
    thief.send([], [{"x": 100 + 90 * i, "y": 200 + 40 * i, "event_type": "CLICK", "timestamp": at + 900 * i} for i in range(4)])
    return code, thief.ask("withdraw", victim)


def a_minute_later():
    sql("UPDATE auditor.review_queue SET created_at = created_at - interval '61 seconds', not_before = not_before - interval '61 seconds'")
    for table in ("auditor.reviews", "auditor.agent_traces"):
        sql(f"UPDATE {table} SET created_at = created_at - interval '61 seconds' WHERE created_at > now() - interval '1 hour'")


def reviewed(app, event, user=None):
    """The place of this record's result among those of the app, or of one of its users. None: it has none."""
    order = sql(f"SELECT event_id FROM auditor.reviews WHERE app = '{app}'" + (f" AND user_id = '{user}'" if user else "") + " ORDER BY id").splitlines()
    return order.index(event) + 1 if event in order else None


def newest(app, user, records):
    """The user's last record, once all of them are there: the engine writes them just after its answer."""
    until, count = time.time() + 20, f"SELECT count(*) FROM engine.audit_logs WHERE app = '{app}' AND payload #>> '{{actor,user_id}}' = '{user}'"
    while int(sql(count)) < records and time.time() < until:
        time.sleep(0.2)
    return sql(f"SELECT event_id FROM engine.audit_logs WHERE app = '{app}' AND payload #>> '{{actor,user_id}}' = '{user}' ORDER BY id DESC LIMIT 1").strip()


class Flood(unittest.TestCase):
    def test_a_thief_hides_the_withdrawal_behind_small_actions_of_their_own(self):
        """Review of PR 80: 6 allowed actions a minute with a higher risk kept the withdrawal waiting without end."""
        app, key = ready_app()
        sql("DELETE FROM auditor.review_queue")
        victim = new_id("victim")
        code, withdrawal = take_the_money(key, victim)
        withdrawal_event = newest(app, victim, 1)
        waiting = "UPDATE auditor.review_queue SET not_before = now() + interval '{} minutes' WHERE event_id = '" + withdrawal_event + "'"
        sql(waiting.format(10))  # as if a small one had been reviewed before the withdrawal came

        def small():
            """Two clicks with movement and one without: allowed, with a sign and a risk of about 0.3."""
            visit, person = Visit(key, victim, device="thiefs"), clicks(2, 12)
            jump = {"x": 1500, "y": 900, "event_type": "CLICK", "timestamp": person[-1]["timestamp"] + 900}
            return visit.send([], [*person, jump]).ask("change language", victim)
        actions = [small()]
        newest(app, victim, 2)
        review_queue(victim, [["", "ALLOW"]])
        sql(waiting.format(0))
        for _ in range(3):  # minutes
            actions += [small() for _ in range(6)]
            newest(app, victim, 1 + len(actions))
            review_queue(victim, [["", "ALLOW"]])
            if reviewed(app, withdrawal_event):
                break
            a_minute_later()
        risks = sql(f"SELECT DISTINCT round((payload #>> '{{sentinel_analysis,risk_score}}')::numeric, 1) FROM engine.audit_logs WHERE app = '{app}' "
                    "AND payload #>> '{action_context,action_type}' = 'change language'").splitlines()
        show("the withdrawal, the small actions, their risk", [withdrawal, len(actions), sorted(set(actions)), risks])
        show("the withdrawal was this user's review number", reviewed(app, withdrawal_event, victim))
        self.assertEqual((withdrawal, set(actions)), ("allow", {"allow"}), "setup")
        self.assertNotIn("0.0", risks, "setup")
        self.assertEqual(reviewed(app, withdrawal_event, victim), 2)

    def test_who_waits_longest_is_not_hidden_by_names_that_come_back(self):
        """Review of PR 80: 215 reviews came before the oldest record. Here with failed logins, which are challenged: 15 names that had a review, and 30 new ones."""
        app, key = ready_app()
        sql("DELETE FROM auditor.review_queue")

        def fail(user):
            """A session gets only 10 questions at once, so each name has its own."""
            time.sleep(1)  # and an app 20 new sessions at once
            self.assertEqual(Visit(key, device="strange-" + user).ask("login", user), "challenge", "setup")
        others, victim = [new_id(f"name{n}") for n in range(15)], new_id("victim")
        for user in [*others, victim]:
            fail(user)
        newest(app, victim, 1)
        a_code_is_too_late = "UPDATE auditor.review_queue SET created_at = created_at - interval '11 minutes', not_before = not_before - interval '11 minutes'"
        sql(a_code_is_too_late)
        review_queue(victim, [["", "ALLOW"]])
        a_minute_later()
        before = int(sql(f"SELECT count(*) FROM auditor.reviews WHERE app = '{app}'"))
        fail(victim)
        oldest = newest(app, victim, 2)
        last = new_id("last")
        for user in [*others, *(new_id(f"new{n}") for n in range(30)), last]:
            fail(user)
        newest(app, last, 1)
        sql(a_code_is_too_late)
        review_queue(victim, [["", "ALLOW"]])
        place = reviewed(app, oldest)
        show("reviews before the flood, and before the oldest record after it", [before, None if place is None else place - 1 - before])
        self.assertEqual((before, place), (16, 17))

    def test_a_withdrawal_behind_failed_logins_of_40_other_names(self):
        """Before issue 76 the AI reviewed 200 of them first, and more when that took longer than a minute."""
        app, key = ready_app()
        sql("DELETE FROM auditor.review_queue")
        logins = []
        for name in range(40):
            stranger = Visit(key, device=f"strange-{name}")
            somebody = new_id(f"name{name}")
            for _ in range(10):
                logins.append(stranger.ask("login", somebody))
                time.sleep(0.03)
        victim = new_id("victim")
        code, withdrawal = take_the_money(key, victim)
        self.assertEqual((set(logins), len(logins), withdrawal), ({"challenge"}, 400, "allow"), "setup")
        # 11 minutes later: the auditor no longer waits whether somebody types a code for these logins
        sql("UPDATE auditor.review_queue SET created_at = created_at - interval '11 minutes', not_before = not_before - interval '11 minutes'")
        r = review_queue(victim, [["", "ALLOW"]])
        turn = next((i for i, step in enumerate(r["steps"]) if step[2]), None)
        show("the flood, the code, the withdrawal", [len(logins), sorted(set(logins)), code, withdrawal])
        show("reviews by the AI up to and with the withdrawal's", None if turn is None else r["steps"][turn][1])
        show("reviews by the AI in this first minute", r["calls"])
        self.assertIsNotNone(turn, "the withdrawal had no review")
        self.assertLessEqual(r["steps"][turn][1], 3)
        self.assertLessEqual(r["calls"], 20, "the upper end per app")

    def test_a_withdrawal_behind_failed_logins(self):
        app, key = ready_app()
        victim = new_id("victim")
        logins, stranger = [], None
        for i in range(330):
            if i % 8 == 0:
                stranger = Visit(key, device=f"strange-{i}")
            logins.append(stranger.ask("login", victim))
            time.sleep(0.05)
        code, withdrawal = take_the_money(key, victim)
        show("the flood, the code, the withdrawal", [len(logins), sorted(set(logins)), code, withdrawal])
        self.assertEqual((set(logins), withdrawal), ({"challenge"}, "allow"), "setup")

        job()
        where = f"app = '{app}' AND payload #>> '{{actor,user_id}}' = '{victim}'"
        still = sql(f"SELECT payload #>> '{{sentinel_analysis,decision}}', count(*) FROM auditor.review_queue WHERE {where} GROUP BY 1 ORDER BY 1").splitlines()
        case = sql(f"SELECT stands_for, reason FROM auditor.reviews WHERE app = '{app}' AND user_id = '{victim}' AND stands_for IS NOT NULL")
        signs = sql(f"SELECT payload #>> '{{sentinel_analysis,anomaly_vectors}}' FROM engine.audit_logs WHERE {where} AND payload #>> '{{sentinel_analysis,decision}}' = 'ALLOW'")
        show("what waits for the auditor", still)
        show("the case for the rest", case)
        show("the signs of the withdrawal", signs)
        self.assertEqual(still, ["ALLOW|1", "CHALLENGE|300"], "the withdrawal keeps its place")
        self.assertTrue(case.startswith("30|"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
