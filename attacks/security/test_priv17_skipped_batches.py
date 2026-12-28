"""PRIV-17: skipping batch numbers must cost the session half a strike, as the code intends."""
import unittest
from common import *


class SkippedBatches(unittest.TestCase):
    def state(self, s):
        k, n = json.loads(redis("GET", kept("KEYBOARD_STATE", s)) or "{}"), json.loads(redis("GET", kept("SESSION", s)) or "{}")
        return {"strikes": n.get("strikes"), "keystrokes counted": k.get("processor", {}).get("keystroke_count"), "score": k.get("last_score")}

    def test_gap_adds_a_strike(self):
        u = new_id("u")
        s = start_session(u)
        stream("keyboard", s, u, typing(20), batch=1)
        before = self.state(s)
        code = stream("keyboard", s, u, typing(3), batch=15).status_code
        after = self.state(s)
        show("after batch 1", before)
        show(f"after batch 15 (HTTP {code})", after)
        self.assertGreaterEqual(after["strikes"], 0.5, "the gap wiped the collected typing and cost nothing")


if __name__ == "__main__":
    unittest.main(verbosity=2)
