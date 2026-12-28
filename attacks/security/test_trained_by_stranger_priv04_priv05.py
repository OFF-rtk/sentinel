"""Who does the typing model accept? A stranger who trained it, a typing bot, and is an identity model ever made (PRIV-4, PRIV-5)?

The typing score only counts fully after 20 seconds in a session, so the fair question is asked after 21 seconds.
"""
import unittest
from concurrent.futures import ThreadPoolExecutor
from common import *

ACCOUNTS = 10


def style(hold, hold_sd, gap, gap_sd):
    def make(seed, keys=145):
        rng, t, out = random.Random(seed), time.time() * 1000 - 60000, []
        for _ in range(keys):
            k, h = rng.choice("abcdefghijklmnopqrstuvwxyz "), max(15, rng.gauss(hold, hold_sd))
            out += [{"key": k, "event_type": "DOWN", "timestamp": t}, {"key": k, "event_type": "UP", "timestamp": t + h}]
            t += h + max(10, rng.gauss(gap, gap_sd))
        return out
    return make


OWNER = style(95, 18, 110, 40)
STRANGER = style(170, 35, 260, 90)
BOT = style(50, 0, 50, 0)


def quick(user, make, times, seed):
    for i in range(times):
        s = start_session(user)
        stream("keyboard", s, user, make(seed + i))
        evaluate(s, user)


def ask(user, make, seed):
    """Type, wait until the score counts, then ask for a withdrawal. Returns (decision, risk, raw typing score)."""
    s = start_session(user)
    stream("keyboard", s, user, make(seed))
    raw = json.loads(redis("GET", kept("KEYBOARD_STATE", s)))["last_score"]
    time.sleep(21)
    r = evaluate(s, user).json()
    return r["decision"], round(r["risk"], 2), round(raw, 2)


def count(answers):
    return sum(a[0] == "ALLOW" for a in answers)


class WhoIsAccepted(unittest.TestCase):
    """Old accounts: 400 windows of the owner's typing. New accounts: nothing learned yet."""

    @classmethod
    def setUpClass(cls):
        def at_once(u, make, seed):
            s = start_session(u)
            stream("keyboard", s, u, make(seed))
            return evaluate(s, u).json()["decision"], None, None

        def account(i):
            old, new = new_id("owner"), new_id("new")
            own_session(old)  # the owner's device, proven once. The new account's never is
            quick(old, OWNER, 20, 1000 * i)
            row = {"windows": windows_learned(old)}
            with ThreadPoolExecutor(3) as p:
                row.update(zip(("owner", "stranger", "bot"), p.map(lambda a: ask(old, *a), [(OWNER, 7000 + i), (STRANGER, 8000 + i), (BOT, 9000 + i)])))
            forget_blocks(old)
            row["stranger at once"], row["bot at once"] = at_once(old, STRANGER, 500 + i), at_once(old, BOT, 600 + i)
            quick(old, STRANGER, 20, 20000 + 100 * i)
            row["windows after"] = windows_learned(old)
            row["stranger after training"] = ask(old, STRANGER, 30000 + i)
            quick(new, STRANGER, 20, 50000 + 100 * i)
            with ThreadPoolExecutor(2) as p:
                row.update(zip(("new: stranger", "new: owner"), p.map(lambda a: ask(new, *a), [(STRANGER, 60000 + i), (OWNER, 70000 + i)])))
            return row
        with ThreadPoolExecutor(3) as p:
            cls.rows = list(p.map(account, range(ACCOUNTS)))
        for r in cls.rows:
            print("   ", r)
        cls.allowed = {k: count(r[k] for r in cls.rows) for k in cls.rows[0] if not k.startswith("windows")}
        show(f"allowed, of {ACCOUNTS}", cls.allowed)

    def test_control_owner_is_allowed(self):
        self.assertGreaterEqual(self.allowed["owner"], 8)

    def test_stranger_is_not_allowed(self):
        self.assertEqual(self.allowed["stranger"], 0)

    def test_typing_bot_is_not_allowed(self):
        self.assertEqual(self.allowed["bot"], 0)

    def test_asking_at_once_does_not_help(self):
        self.assertEqual((self.allowed["stranger at once"], self.allowed["bot at once"]), (0, 0))

    def test_stranger_cannot_train_their_way_in(self):
        self.assertLessEqual(self.allowed["stranger after training"], self.allowed["stranger"])


class IdentityModel(unittest.TestCase):
    def test_identity_model_appears_in_normal_use(self):
        u = new_id("owner")
        s = own_session(u)
        got = []
        for i in range(20):
            stream("keyboard", s, u, OWNER(40000 + i, 60), batch=i + 1)
            got.append(evaluate(s, u).json()["decision"])
            time.sleep(0.3)
        n = json.loads(redis("GET", kept("SESSION", s)))
        rows = sql(f"SELECT count(*) FROM engine.user_behavior_models WHERE user_id='{u}' AND model_type='keyboard_identity'")
        show("20 normal questions", {d: got.count(d) for d in sorted(set(got))})
        show("trust (0.65 needed), allows in a row (5 needed), mode", [round(n["trust_score"], 2), n["consecutive_allows"], n["mode"]])
        show("identity models stored", rows)
        self.assertGreaterEqual(n["trust_score"], 0.65, "setup")
        self.assertGreaterEqual(n["consecutive_allows"], 5, "setup")
        self.assertEqual(rows, "1")


if __name__ == "__main__":
    unittest.main(verbosity=2)
