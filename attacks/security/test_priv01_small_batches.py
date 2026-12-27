"""PRIV-1 follow-up: does a client that sends 3 keystrokes at a time land on exactly 50 windows by itself?"""
import unittest
from concurrent.futures import ThreadPoolExecutor
from common import *


def use(i):
    u = new_id("user")
    s = start_session(u)
    events, counts, errors = typing(51 * 60, seed=900 + i), [], []
    for b in range(0, len(events) // 6):
        code = stream("keyboard", s, u, events[b * 6:b * 6 + 6], batch=b + 1).status_code
        if code != 204:
            errors.append((b * 3 + 3, code))
        if (b + 1) % 17 == 0:  # about every 50 keystrokes
            evaluate(s, u)
            counts.append(windows_learned(u))
        time.sleep(0.06)  # the engine takes 20 batches per second
    return counts, errors


class SmallBatches(unittest.TestCase):
    def test_3060_keystrokes_without_a_server_error(self):
        with ThreadPoolExecutor(5) as p:
            rows = list(p.map(use, range(5)))
        for counts, errors in rows:
            show("steps between learned counts, highest count, first error (keystroke, HTTP), errors",
                 [sorted({b - a for a, b in zip(counts, counts[1:])}), max(counts), errors[:1], len(errors)])
        self.assertEqual([len(e) for _, e in rows], [0] * 5)


if __name__ == "__main__":
    unittest.main(verbosity=2)
