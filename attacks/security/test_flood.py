"""A flood of failed logins in the victim's name, to hide what the thief then does (review of PR 72). The thief has the password and a code. Needs the
code of issue 55. The hourly job is called here as the engine calls it."""
import unittest
from common import *
from test_two_apps import new_app
from test_v1_contract import Visit, load_settings


def job():
    place = "1"
    while (place := sql(f"SELECT coalesce(engine.remove_old_data('waiting', 500, {place}), 1)")) != "0":
        pass


class Flood(unittest.TestCase):
    def test_a_withdrawal_behind_failed_logins(self):
        app, key = new_app()
        load_settings(app)
        victim = new_id("victim")
        until = time.time() + 70  # settings count within 60 seconds
        while Visit(key, "u").ask("withdraw", "u") == "unknown_action" and time.time() < until:
            time.sleep(2)

        logins, stranger = [], None
        for i in range(330):
            if i % 8 == 0:
                stranger = Visit(key, device=f"strange-{i}")
            logins.append(stranger.ask("login", victim))
            time.sleep(0.05)
        thief = Visit(key, victim, device="thiefs")
        code = thief.report("proof_passed", victim, proof="code")
        at = time.time() * 1000
        thief.send([], [{"x": 100 + 90 * i, "y": 200 + 40 * i, "event_type": "CLICK", "timestamp": at + 900 * i} for i in range(4)])
        withdrawal = thief.ask("withdraw", victim)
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
