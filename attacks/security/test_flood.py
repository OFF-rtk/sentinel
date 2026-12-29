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


class Flood(unittest.TestCase):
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
