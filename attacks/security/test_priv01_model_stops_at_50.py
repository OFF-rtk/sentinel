"""PRIV-1: typing must keep working, whatever number of windows the model has learned."""
import unittest
from common import *

# Keystrokes in one batch -> windows learned (one per 5 keys after the first 50; the engine keeps the last 20)
KEYS_FOR = {20: 145, 10: 95}


class StopsAtFifty(unittest.TestCase):
    def teach(self, *windows):
        user = new_id("user")
        for i, n in enumerate(windows):
            s = start_session(user) if i else own_session(user)
            stream("keyboard", s, user, typing(KEYS_FOR[n], seed=10 + i))
            evaluate(s, user)
        return user

    def after(self, *windows):
        user, codes = self.teach(*windows), []
        learned = windows_learned(user)
        for i in range(3):
            s = start_session(user)
            codes.append(stream("keyboard", s, user, typing(145, seed=50 + i)).status_code)
            evaluate(s, user)
        show("windows learned, next 3 typing batches, windows learned then", [learned, codes, windows_learned(user)])
        return learned, codes, windows_learned(user)

    def test_control_model_with_60_windows_keeps_working(self):
        learned, codes, _ = self.after(20, 20, 20)
        self.assertEqual((learned, codes), (60, [204] * 3))

    def test_model_with_50_windows_keeps_working(self):
        learned, codes, later = self.after(20, 20, 10)
        self.assertEqual(learned, 50, "setup")
        self.assertEqual(codes, [204] * 3, "typing is refused with a server error")
        self.assertGreater(later, learned, "the model has stopped learning")


if __name__ == "__main__":
    unittest.main(verbosity=2)
