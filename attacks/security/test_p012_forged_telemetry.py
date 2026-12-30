"""P-012: invented events must not earn an ALLOW, and a new session ID must not clear a bad record."""
import unittest
from common import *


class ForgedTelemetry(unittest.TestCase):
    def test_events_made_by_a_script_do_not_get_a_withdrawal_allowed(self):
        got = []
        for i in range(10):
            u = new_id("u")
            s = start_session(u)
            stream("keyboard", s, u, typing(145, seed=100 + i))
            stream("mouse", s, u, clicks(3, 12))
            got.append(evaluate(s, u).json()["decision"])
        show("10 withdrawals, no browser, invented events", {d: got.count(d) for d in sorted(set(got))})
        self.assertNotIn("ALLOW", got)

    def test_a_caller_cannot_name_its_own_session(self):
        own = new_id("own_name")
        got = [stream("keyboard", own, "u", typing(5)).status_code, evaluate(own, "u").status_code]
        show("events and a question in a session nobody started", got)
        self.assertEqual(got, [404, 404])

    def test_a_session_serves_no_other_user_or_device(self):
        u, other = new_id("u"), new_id("other")
        s = start_session(u)
        got = [stream("keyboard", s, other, typing(5)).status_code, evaluate(s, other).status_code, evaluate(s, u, device="other_device").status_code]
        control = evaluate(s, u).status_code
        show("another user's events, another user's question, another device's; then the owner", [*got, control])
        self.assertEqual((got, control), ([403] * 3, 200))

    def after_a_block(self, change_session):
        """The old ban on the user is removed first: it ended after 5 minutes. What is left is what the engine remembers."""
        u = new_id("u")
        s = block(u)
        redis("DEL", f"blacklist:{u}")
        if change_session:
            s = start_session(u)
        stream("keyboard", s, u, typing(145, seed=90), batch=2)
        got = decision(evaluate(s, u))
        show("typing well after a block, " + ("new session on the same device" if change_session else "same session"), got)
        return got

    def test_control_same_session_stays_blocked(self):
        self.assertEqual(self.after_a_block(False), "BLOCK")

    def test_new_session_id_does_not_clear_a_block(self):
        self.assertNotEqual(self.after_a_block(True), "ALLOW")

    def test_asking_without_typing_is_no_block(self):
        """Until issue 22 the fourth try was a BLOCK. Missing proof is no attack (FR-006): it stays a CHALLENGE."""
        u = new_id("u")
        s = start_session(u)
        stream("mouse", s, u, clicks(1, 12))
        got = [evaluate(s, u).json()["decision"] for _ in range(6)]
        show("6 tries without typing", got)
        self.assertEqual(got, ["CHALLENGE"] * 6)


if __name__ == "__main__":
    unittest.main(verbosity=2)
