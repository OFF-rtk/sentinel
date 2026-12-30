"""PRIV-22, what was left of it (issue 70): a stranger fills Redis with sessions that never log in. Needs the code of issue 52; before issue 70 it fails.

About a minute each, with 16 MB for the copy's Redis, so that a flood is felt soon. The real 96 MB take about 3 minutes: flood_before_login.py, results/after-issue-70/.
"""
import unittest
from flood_before_login import run
from common import *

FINE = {str((204, "allow")), str((204, "challenge"))}  # kept, and an answer. A challenge: the proof of a session is asked again after 5 minutes


class Flood(unittest.TestCase):
    def others_go_on(self, kind, limit=16):
        got = run(kind, seconds=40, limit=limit)
        for who in ("a user of this app", "a user of another app"):
            self.assertLessEqual(set(got[who]), FINE, who)
        self.assertIsNone(got["full after seconds"])
        self.assertGreater(got["attacker started"], 300)  # the control: there was a flood
        return got

    def test_much_behaviour(self):
        got = self.others_go_on("typing")
        self.assertGreaterEqual(got["honest"]["logged in"], 0.8 * sum(got["honest"].values()))  # the others met the limit of 20 new sessions a second

    def test_sessions_that_get_blocked(self):
        """They end first when room is needed (issue 78). Before, they never did, and kept new visitors out."""
        got = self.others_go_on("robot", limit=4)
        self.assertGreaterEqual(got["honest"].get("logged in", 0), 0.8 * sum(got["honest"].values()))


if __name__ == "__main__":
    unittest.main(verbosity=2)
