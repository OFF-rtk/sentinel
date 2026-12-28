"""Is a real person allowed on their own account? One case from the developer's own recording, not a rate."""
import csv, unittest
from common import *
from test_trained_by_stranger_priv04_priv05 import BOT, STRANGER, ask, quick

CSV = recording()


class RealRecording(unittest.TestCase):
    def test_owner_is_allowed_on_their_own_account(self):
        ev = [{"key": r["key"], "event_type": r["event_type"], "timestamp": float(r["timestamp"])} for r in csv.DictReader(CSV.read_text().splitlines())]
        u = new_id("real")
        for i in range(4):
            s = start_session(u) if i else own_session(u)
            stream("keyboard", s, u, ev[i * 300:(i + 1) * 300])
            evaluate(s, u)
        learned = windows_learned(u)
        self.assertNotIn(learned, (0, 50), "setup")
        owner = ask(u, lambda seed: ev[1200:], 0)
        stranger, bot = ask(u, STRANGER, 1), ask(u, BOT, 2)
        show("windows learned", learned)
        show("after 21 s: owner, stranger, bot (decision, risk, raw score)", [owner, stranger, bot])
        forget_blocks(u)
        quick(u, STRANGER, 10, 300)
        show("stranger after adding typing; windows then", [ask(u, STRANGER, 3), windows_learned(u)])
        self.assertEqual(owner[0], "ALLOW")


if __name__ == "__main__":
    unittest.main(verbosity=2)
