"""PRIV-8: getting blocked while using someone's user ID must not lock that person out."""
import threading, unittest
from common import *


class LockOut(unittest.TestCase):
    def run_case(self, attack):
        victim = new_id("victim")
        home, away = own_session(victim), start_session(victim, "other_device")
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

    def next_logins(self, others):
        """The owner is allowed, `others` happens in sessions that name the owner's device, then the owner logs in 3 times."""
        victim, got = new_id("victim"), []
        for login in range(4):
            home = own_session(victim) if login == 0 else start_session(victim)
            stream("keyboard", home, victim, typing(300, seed=10 + login))
            stream("mouse", home, victim, clicks(3, 12))
            got.append(decision(evaluate(home, victim)))
            if login == 0:
                others(victim)
        show("owner before, then the next 3 logins", got)
        self.assertEqual(got[0], "ALLOW", "setup: the owner must start with access")
        self.assertNotIn("BLOCK", got, "what happened in another session blocks the owner")

    def test_two_blocked_sessions_that_name_the_owners_device(self):
        def others(victim):
            for _ in range(2):
                s = start_session(victim)
                stream("mouse", s, victim, robot_line())
                self.assertEqual(decision(evaluate(s, victim)), "BLOCK", "setup: the other session must be blocked")
        self.next_logins(others)

    def test_a_session_that_only_skips_batch_numbers_on_the_owners_device(self):
        def others(victim):
            s = start_session(victim)
            for n in range(1, 21):
                stream("mouse", s, victim, clicks(1, 12), batch=15 * n)
                time.sleep(0.1)
        self.next_logins(others)

    def test_a_flood_in_other_sessions_gives_the_owner_no_strikes(self):
        """Strangers use up the limit per user. The owner's app counts each batch, also a refused one."""
        victim, done = new_id("victim"), threading.Event()
        home = own_session(victim)
        stream("keyboard", home, victim, typing(300, seed=3))
        stream("mouse", home, victim, clicks(3, 12))
        self.assertEqual(decision(evaluate(home, victim)), "ALLOW", "setup: the owner must start with access")

        def flood(s):
            batch = 0
            while not done.is_set():
                batch += 1
                stream("mouse", s, victim, clicks(1, 1), batch=batch)
        threads = [threading.Thread(target=flood, args=(start_session(victim, f"other_{n}"),)) for n in range(8)]
        for t in threads:
            t.start()
        refused, most, number = 0, 0, 1
        for number in range(2, 202):
            for kind, events in (("keyboard", typing(3, seed=number)), ("mouse", clicks(1, 12))):
                refused += stream(kind, home, victim, events, batch=number).status_code == 429
            most = max(most, session(home)["strikes"])
            time.sleep(0.1)
        done.set()
        for t in threads:
            t.join()
        show("the owner's batches refused, of 400; most strikes of the owner", [refused, most])
        self.assertGreater(refused, 0, "setup: the flood must use up the limit")
        self.assertEqual(most, 0, "batches the engine refused were taken for skipped ones")


if __name__ == "__main__":
    unittest.main(verbosity=2)
