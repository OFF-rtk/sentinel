"""PRIV-6: what a person types must never be written to the log."""
import re, unittest
from common import *

TYPED = "correct horse battery"  # invented
RARE = "žťčýůňœßøæ"  # invented; a log has no other reason to hold these, so one of them in any form is a find


class TypedTextInLog(unittest.TestCase):
    def test_typed_text_cannot_be_read_from_the_log(self):
        t, events = time.time() * 1000, []
        for c in TYPED + RARE:
            events += [{"key": c, "event_type": "DOWN", "timestamp": t}, {"key": c, "event_type": "UP", "timestamp": t + 90}]
            t += 200
        since = str(int(time.time()) - 1)
        u = new_id("u")
        self.assertEqual(stream("keyboard", start_session(u), u, events).status_code, 204, "setup")
        time.sleep(1.5)
        log = subprocess.run(["docker", "logs", "--since", since, f"{PROJECT}-engine-1"], capture_output=True, text=True)
        text = log.stdout + log.stderr
        found = "".join(re.findall(r"Keystroke #\d+: (.) DOWN", text))
        rare = [c for c in RARE if c in text or json.dumps(c)[1:-1] in text]
        show("typed", TYPED)
        show("read back from the engine's log", found[-len(TYPED + RARE):])
        show("rare letters found anywhere in the log", rare)
        self.assertNotIn(TYPED, found)
        self.assertEqual(rare, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
