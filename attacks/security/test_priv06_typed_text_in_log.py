"""PRIV-6: what a person types must never be written to the log."""
import re, unittest
from common import *

TYPED = "correct horse battery"  # invented


class TypedTextInLog(unittest.TestCase):
    def test_typed_text_cannot_be_read_from_the_log(self):
        t, events = time.time() * 1000, []
        for c in TYPED:
            events += [{"key": c, "event_type": "DOWN", "timestamp": t}, {"key": c, "event_type": "UP", "timestamp": t + 90}]
            t += 200
        since = str(int(time.time()) - 1)
        stream("keyboard", new_id("s"), new_id("u"), events)
        time.sleep(1.5)
        log = subprocess.run(["docker", "logs", "--since", since, f"{PROJECT}-engine-1"], capture_output=True, text=True)
        found = "".join(re.findall(r"Keystroke #\d+: (.) DOWN", log.stdout + log.stderr))
        show("typed", TYPED)
        show("read back from the engine's log", found[-len(TYPED):])
        self.assertNotIn(TYPED, found[-len(TYPED):])


if __name__ == "__main__":
    unittest.main(verbosity=2)
