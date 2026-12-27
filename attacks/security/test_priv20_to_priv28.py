"""PRIV-20, 21, 23, 24, 26, 27, 28. The size tests (PRIV-22, PRIV-25) are in their own file."""
import unittest
from common import *

MOVES = clicks(1, 12)


class Priv20MissingDevice(unittest.TestCase):
    def test_control_unknown_device_in_new_session_is_challenged(self):
        u = trained(1)
        s = start_session(u, "unknown_device")
        stream("mouse", s, u, MOVES)
        self.assertEqual(evaluate(s, u, device="unknown_device").json()["decision"], "CHALLENGE")

    def test_control_known_device_is_allowed(self):
        u = trained(2)
        s = start_session(u)
        stream("mouse", s, u, MOVES)
        self.assertEqual(evaluate(s, u).json()["decision"], "ALLOW")

    def test_leaving_the_device_out_does_not_make_an_unknown_one_known(self):
        u = trained(3)
        s = start_session(u, None)
        stream("mouse", s, u, MOVES)
        got = []
        for _ in range(15):
            got.append(evaluate(s, u, device=None).json()["decision"])
            time.sleep(0.12)
        trust = round(session(s)["trust_score"], 2)
        r = decision(evaluate(s, u, device="unknown_device"))
        known = redis("SMEMBERS", f"PROFILE:{u}:devices").split()
        show("15 calls without a device", {d: got.count(d) for d in set(got)})
        show("trust, then the unknown device's answer, known devices", [trust, r, known])
        self.assertNotEqual(r, "ALLOW")
        self.assertNotIn("unknown_device", known)


class Priv21NulCharacter(unittest.TestCase):
    def ask(self, resource):
        u = new_id("u")
        s = start_session(u)
        stream("mouse", s, u, MOVES)
        code = evaluate(s, u, resource=resource).status_code
        time.sleep(1)
        return code, records(u)

    def test_control_normal_text_is_recorded(self):
        self.assertEqual(self.ask("demo_account"), (200, [1, 1]))

    def test_nul_character_does_not_hide_the_action(self):
        code, rows = self.ask("demo\x00account")
        show("HTTP, [audit records, waiting for review]", [code, rows])
        self.assertTrue(code == 422 or rows == [1, 1], "answered, but no record of it")


class Priv23KeysNeverReleased(unittest.TestCase):
    def ask(self, events):
        u = new_id("u")
        s = start_session(u)
        stream("mouse", s, u, MOVES)
        stream("keyboard", s, u, events)
        d = evaluate(s, u).json()["decision"]
        return d, windows_learned(u)

    def test_control_no_typing_is_challenged(self):
        self.assertEqual(self.ask([])[0], "CHALLENGE")

    def test_control_real_pairs_count(self):
        self.assertEqual(self.ask(typing(50, seed=61))[0], "ALLOW")

    def test_keys_never_released_do_not_count_as_typing(self):
        d, n = self.ask([e for e in typing(50, seed=62) if e["event_type"] == "DOWN"])
        show("50 keys pressed, none released: decision, windows learned", [d, n])
        self.assertEqual((d, n), ("CHALLENGE", 0))


class Priv24ChallengeTeaches(unittest.TestCase):
    def run_case(self, device, times):
        u = trained(4, times=1)  # 20 windows: still a young model
        s = start_session(u, device)
        stream("keyboard", s, u, typing(145, seed=71))
        before = windows_learned(u)
        got = [evaluate(s, u, device=device).json()["decision"] for _ in range(times)]
        return got, windows_learned(u) - before

    def test_control_one_allow_learns_once(self):
        self.assertEqual(self.run_case("demo_laptop", 1), (["ALLOW"], 20))

    def test_failed_challenges_do_not_teach(self):
        got, learned = self.run_case("unknown_device", 3)
        show("answers, windows learned from one batch of 20", [got, learned])
        self.assertNotIn("ALLOW", got, "setup")
        self.assertEqual(learned, 0)


class Priv26BannedUserHasNoLimit(unittest.TestCase):
    def burst(self, banned):
        u = new_id("u")
        s = start_session(u)  # no events sent
        before = records(u)[0]
        if banned:
            redis("SET", f"blacklist:{u}", "test", "EX", 120)
        start = time.time()
        codes = [evaluate(s, u).status_code for _ in range(60)]
        took = time.time() - start
        time.sleep(1)
        return codes.count(429), records(u)[0] - before, round(took, 1)

    def test_control_other_users_are_limited(self):
        refused, rows, took = self.burst(False)
        show("not banned, 60 calls: refused, records, seconds", [refused, rows, took])
        self.assertGreater(refused, 0)

    def test_banned_user_is_limited_too(self):
        refused, rows, took = self.burst(True)
        show("banned, 60 calls: refused, records, seconds", [refused, rows, took])
        self.assertGreater(refused, 0)


class Priv27HugeStartTime(unittest.TestCase):
    def ask(self, start):
        u = new_id("u")
        s = start_session(u)
        stream("mouse", s, u, clicks(3, 0))
        r = evaluate(s, u, start=start)
        time.sleep(1)
        self.decision = r.json().get("decision") if r.ok else None
        return r.status_code, session(s)["strikes"], bool(ban(u)), records(u)[0]

    def test_control_same_session_is_blocked(self):
        self.assertEqual(self.ask(None), (200, 2.0, True, 1))

    def test_huge_start_time_does_not_avoid_the_block(self):
        got = self.ask(1e20)
        show("HTTP, strikes, banned, records", got)
        if got[0] == 422:  # refused before anything is stored (FR-012)
            self.assertEqual(got[1:], (0.0, False, 0))
        else:  # answered: a decision that isn't ALLOW, with exactly one record (FR-013)
            self.assertIn(self.decision, ("CHALLENGE", "BLOCK"))
            self.assertEqual(got[3], 1)


class Priv28FutureTime(unittest.TestCase):
<<<<<<< HEAD
    def scores(self, ahead_ms):
        """Bad typing, then one short normal batch. Returns the stored score before and after, and the new batch's own."""
        u = trained(5)
        s = start_session(u)
        t = time.time() * 1000 - 60000
=======
    """Bad typing, then 50 normal keys in small batches. The last batch is dated normally, or an hour ahead: nothing else differs."""
    AHEAD = 3600_000

    def scores(self, seed):
        """Stored typing score with a normal date and with one an hour ahead, and the score of the last window alone."""
        u, t = trained(seed), time.time() * 1000 - 60000
>>>>>>> b8b0ba44da526791e5ebac02827850c47d13d7ba
        bad = [{"key": "a", "event_type": k, "timestamp": t + i * 100 + (50 if k == "UP" else 0)} for i in range(60) for k in ("DOWN", "UP")]
        normal = typing(50, seed=1000 * seed, start=t + 9000)  # typing the model has learned; a pause over 2 s is left out of a window
        stored = []
        for ahead in (0, self.AHEAD):
            s = new_id("s")
            stream("keyboard", s, u, bad)
            for b in range(10):
                part = [{**e, "timestamp": e["timestamp"] + (ahead if b == 9 else 0)} for e in normal[b * 10:b * 10 + 10]]
                self.assertEqual(stream("keyboard", s, u, part, batch=b + 2).status_code, 204, "setup")
            stored.append(json.loads(redis("GET", f"KEYBOARD_STATE:{s}")))
            if not ahead:
                own = stored[0]["completed_windows"][-1]["score"]
        return [round(x, 2) for x in (stored[0]["last_score"], stored[1]["last_score"], own)]

    def test_control_bad_score_stays_for_a_while(self):
        normal, _, own = self.scores(5)
        show("normal date: stored score, last window alone", [normal, own])
        self.assertGreater(normal, own + 0.1)

    def test_time_in_the_future_does_not_clear_a_bad_score(self):
        rows = [self.scores(seed) for seed in (5, 7, 8)]
        show("three people: stored score with a normal date, an hour ahead, last window alone", rows)
        for normal, ahead, own in rows:
            self.assertGreater(normal, own + 0.1, "setup: this typing has no bad score to clear, use another seed")
            self.assertGreaterEqual(ahead, normal - 0.05, "the date cleared the bad score")


if __name__ == "__main__":
    unittest.main(verbosity=2)
