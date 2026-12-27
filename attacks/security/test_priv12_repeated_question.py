"""PRIV-12, second part: an old question's ID must not return an answer to a different question."""
import unittest
from common import *


class RepeatedQuestion(unittest.TestCase):
    def ask_again(self, same_id):
        s, u, first = new_id("s"), new_id("u"), new_id("eval")
        stream("keyboard", s, u, typing(145, seed=5))
        a = evaluate(s, u, eval_id=first, action="view_balance").json()
        stream("mouse", s, u, clicks(3, 0))  # the engine blocks this when it looks
        b = evaluate(s, u, eval_id=first if same_id else new_id("eval"), action="withdraw").json()
        show("view_balance, then withdraw", [a["decision"], b["decision"], "same ID" if same_id else "new ID"])
        return a["decision"], b["decision"]

    def test_control_new_id_is_judged(self):
        self.assertEqual(self.ask_again(False), ("ALLOW", "BLOCK"))

    def test_same_id_for_another_action_is_judged_or_refused(self):
        first, second = self.ask_again(True)
        self.assertEqual(first, "ALLOW", "setup")
        self.assertNotEqual(second, "ALLOW", "a withdrawal got the stored answer for viewing the balance")


if __name__ == "__main__":
    unittest.main(verbosity=2)
