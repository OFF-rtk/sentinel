"""P-013, PRIV-2, PRIV-18: a rule that blocks real people, and signals that never fire."""
import unittest
from common import *


def jump():
    """A little movement, then 1,900 px in 5 ms, and a click."""
    t, ev = time.time() * 1000 - 3000, []
    for i in range(12):
        ev.append({"x": 20 + i * 4, "y": 300 + i % 3, "event_type": "MOVE", "timestamp": t + i * 17 + i % 4})
    ev.append({"x": 1920, "y": 900, "event_type": "MOVE", "timestamp": ev[-1]["timestamp"] + 5})
    for i in range(1, 5):
        ev.append({"x": 1920 - i * 3, "y": 900 + i % 2, "event_type": "MOVE", "timestamp": ev[-1]["timestamp"] + 17 + i % 3})
    ev.append({"x": 1908, "y": 900, "event_type": "CLICK", "timestamp": ev[-1]["timestamp"] + 90})
    return ev


def edge():
    """600 px down the left edge of the screen, which holds the cursor: uneven steps, and one point a pixel away from it."""
    rng, y, t, ev = random.Random(42), 0, time.time() * 1000 - 5000, []
    for i in range(40):
        y, t = y + max(4, round(rng.gauss(15, 6))), t + rng.choice((15, 16, 17, 18, 24))
        ev.append({"x": int(i == 20), "y": y, "event_type": "MOVE", "timestamp": t})
    return [*ev, {**ev[-1], "event_type": "CLICK", "timestamp": t + 120}]


def corner():
    """Out of the corner of the screen in a bow and back into it. The corner holds the cursor, so it ends on the pixel it began on."""
    rng, t, ev = random.Random(42), time.time() * 1000 - 5000, []
    for x, y in ((0, 0), (12, 4), (30, 11), (55, 22), (84, 40), (118, 66), (150, 98), (171, 130), (180, 158), (172, 170), (150, 166), (120, 148),
                 (88, 121), (60, 92), (36, 63), (18, 38), (6, 16), (0, 0)):
        t += rng.choice((15, 16, 17, 18, 24))
        ev.append({"x": x, "y": y, "event_type": "MOVE", "timestamp": t})
    return [*ev, {**ev[-1], "event_type": "CLICK", "timestamp": t + 120}]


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

    def test_enter_and_one_jump_of_the_cursor_do_not_block_the_owner(self):
        """P-078: a page that hung makes the cursor jump, and Enter clicks without movement. The device is known from an earlier login."""
        u = new_id("u")
        own_session(u)
        s = start_session(u)
        stream("mouse", s, u, jump())
        stream("mouse", s, u, clicks(4, 0), batch=2)
        first = decision(evaluate(s, u))
        show("the owner, a jump and 4 clicks with Enter", [first, ban(u)])
        self.assertEqual(first, "CHALLENGE")
        prove(s, u)
        after = decision(evaluate(s, u))
        show("after one code", after)
        self.assertEqual(after, "ALLOW")

    def test_the_edge_of_the_screen_does_not_block_the_owner(self):
        """P-078, P-091: the edge makes the line straight, not a robot."""
        self.owner_moves("along the edge of the screen", edge())

    def test_a_corner_of_the_screen_does_not_block_the_owner(self):
        """P-091: the corner holds the cursor, so a loop ends on its first pixel."""
        self.owner_moves("out of a corner and back", corner())

    def owner_moves(self, name, events):
        u = new_id("u")
        own_session(u)
        s = start_session(u)
        stream("mouse", s, u, events)
        got = decision(evaluate(s, u))
        show(f"the owner, {name}", [got, ban(u)])
        self.assertEqual(got, "ALLOW")

    def test_a_stranger_gains_nothing_from_either(self):
        """Control: the same movements on a device that nobody proved."""
        u = new_id("u")
        own_session(u)
        for name, batches in (("jump and clicks", (jump(), clicks(4, 0))), ("edge", (edge(),)), ("corner", (corner(),))):
            s = start_session(u, "strangers_device")
            for n, events in enumerate(batches, 1):
                stream("mouse", s, u, events, batch=n)
            got = [decision(evaluate(s, u, device="strangers_device")) for _ in range(3)]
            show(f"a stranger, {name}", got)
            self.assertNotIn("ALLOW", got)

    def test_cursor_jump_across_the_screen_is_flagged(self):
        """1,900 px in 5 ms (380 px/ms), far above the rule's limit of 9 px/ms."""
        u = new_id("u")
        s = start_session(u)
        stream("mouse", s, u, jump())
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
