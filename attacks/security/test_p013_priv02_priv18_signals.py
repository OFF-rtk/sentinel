"""P-013, PRIV-2, PRIV-18: a rule that blocks real people, and signals that never fire."""
import unittest
from common import *


class Signals(unittest.TestCase):
    def test_person_using_the_keyboard_is_not_blocked(self):
        """Enter on a focused button makes the browser report a click without any mouse movement."""
        u = new_id("u")
        s = own_session(u)
        stream("keyboard", s, u, typing(145, seed=77))
        first = evaluate(s, u).json()["decision"]
        stream("keyboard", s, u, typing(145, seed=78), batch=2)
        stream("mouse", s, u, clicks(2, 0))
        second = evaluate(s, u).json()["decision"]
        show("before, and after 2 clicks made with the Enter key", [first, second, ban(u)])
        self.assertEqual(first, "ALLOW", "setup")
        self.assertNotEqual(second, "BLOCK")

    def test_cursor_jump_across_the_screen_is_flagged(self):
        """1,900 px in 5 ms (380 px/ms), far above the rule's limit of 9 px/ms."""
        u = new_id("u")
        s = start_session(u)
        t, ev = time.time() * 1000 - 3000, []
        for i in range(12):
            ev.append({"x": 20 + i * 4, "y": 300 + i % 3, "event_type": "MOVE", "timestamp": t + i * 17 + i % 4})
        ev.append({"x": 1920, "y": 900, "event_type": "MOVE", "timestamp": ev[-1]["timestamp"] + 5})
        for i in range(1, 5):
            ev.append({"x": 1920 - i * 3, "y": 900 + i % 2, "event_type": "MOVE", "timestamp": ev[-1]["timestamp"] + 17 + i % 3})
        ev.append({"x": 1908, "y": 900, "event_type": "CLICK", "timestamp": ev[-1]["timestamp"] + 90})
        stream("mouse", s, u, ev)
        m = json.loads(redis("GET", f"MOUSE_STATE:{s}"))
        show("mouse score, strokes judged", [m["last_score"], [{k: round(v, 2) for k, v in x["features"].items()} for x in m["completed_strokes"]]])
        self.assertGreaterEqual(m["last_score"], 1.0)

    def test_last_location_is_saved_after_an_allow(self):
        """Impossible travel compares with the last place, so that must be stored somewhere it is read from."""
        u = new_id("u")
        s = own_session(u)
        stream("keyboard", s, u, typing(145, seed=79))
        d = evaluate(s, u, ip_address="81.2.69.142").json()["decision"]  # London in the location file that setup.sh adds
        saved = redis("GET", f"SESSION:{u}") or redis("GET", "LAST_PLACE:" + hashlib.sha256(json.dumps([u, "demo_laptop"]).encode()).hexdigest())
        show("decision, stored last visit of the user", [d, saved or None])
        self.assertEqual(d, "ALLOW", "setup")
        self.assertTrue(saved, "nothing to compare the next visit with")


if __name__ == "__main__":
    unittest.main(verbosity=2)
