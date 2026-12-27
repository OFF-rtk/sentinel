"""P-012: invented events must not earn an ALLOW, and a new session ID must not clear a bad record."""
import unittest
from common import *


class ForgedTelemetry(unittest.TestCase):
    def test_events_made_by_a_script_do_not_get_a_withdrawal_allowed(self):
        got = []
        for i in range(10):
            s, u = new_id("script"), new_id("u")
            stream("keyboard", s, u, typing(145, seed=100 + i))
            stream("mouse", s, u, clicks(3, 12))
            got.append(evaluate(s, u).json()["decision"])
        show("10 withdrawals, no browser, invented events", {d: got.count(d) for d in sorted(set(got))})
        self.assertNotIn("ALLOW", got)

    def fourth_try(self, change_session):
        u, s, got = new_id("u"), new_id("s"), []
        for i in range(4):
            if i == 0 or (i == 3 and change_session):
                s = new_id("s")
                stream("mouse", s, u, clicks(1, 12))
            got.append(evaluate(s, u).json()["decision"])
        show("4 tries without typing, " + ("new session ID for the 4th" if change_session else "same session"), got)
        return got[3]

    def test_control_same_session_is_blocked_on_the_fourth_try(self):
        self.assertEqual(self.fourth_try(False), "BLOCK")

    def test_new_session_id_does_not_clear_strikes(self):
        self.assertEqual(self.fourth_try(True), "BLOCK")


if __name__ == "__main__":
    unittest.main(verbosity=2)
