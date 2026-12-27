"""PRIV-8: getting blocked while using someone's user ID must not lock that person out."""
import unittest
from common import *


class LockOut(unittest.TestCase):
    def run_case(self, attack):
        victim = new_id("victim")
        home, away = start_session(victim), start_session(victim, "other_device")
        # The owner, at their own computer: normal typing and mouse use.
        stream("keyboard", home, victim, typing(300, seed=3))
        stream("mouse", home, victim, clicks(3, 12))
        before = evaluate(home, victim).json()
        # Someone else, in another session on another device, who only knows the user ID.
        stream("mouse", away, victim, attack)
        other = evaluate(away, victim, device="other_device").json()
        # The owner again. Nothing about them changed.
        stream("keyboard", home, victim, typing(60, seed=4), batch=2)
        after = evaluate(home, victim).json()
        show("owner before", [before["decision"], before["mode"]])
        show("other session", [other["decision"], other["mode"]])
        show("owner after", [after["decision"], after["mode"], after["ban_expires_in_seconds"]])
        show("ban of the user, or a block of one of their sessions", ban(victim))
        return before, other, after

    def test_control_other_session_with_normal_mouse_does_not_ban(self):
        _, other, after = self.run_case(clicks(3, 12))
        self.assertNotEqual(other["decision"], "BLOCK")
        self.assertNotEqual(after["mode"], "BANNED")

    def test_owner_keeps_access_after_someone_else_is_blocked(self):
        before, other, after = self.run_case(robot_line())
        self.assertEqual(before["decision"], "ALLOW", "setup: the owner must start with access")
        self.assertEqual(other["decision"], "BLOCK", "setup: the other session must be blocked")
        self.assertEqual([after["decision"], after["mode"]], ["ALLOW", "NORMAL"], "the owner is locked out by someone else's block")

    def test_owner_keeps_access_after_the_clicks_of_the_video(self):
        """Clicks without mouse movement, as in the video. Since issue 22 they alone are no block any more, only a CHALLENGE."""
        before, other, after = self.run_case(clicks(3, 0))
        self.assertEqual(before["decision"], "ALLOW", "setup: the owner must start with access")
        self.assertNotEqual(other["decision"], "ALLOW", "setup: the other session must be stopped")
        self.assertEqual([after["decision"], after["mode"]], ["ALLOW", "NORMAL"], "the owner is locked out by someone else's session")


if __name__ == "__main__":
    unittest.main(verbosity=2)
