"""The combined takeover (PRIV-20 + PRIV-35) on 10 new accounts, set up exactly as in the first run, with 10 different generated strangers."""
import unittest
from common import *
from test_priv20_priv35_takeover import EV, ask_as_stranger, owner_account
from test_trained_by_stranger_priv04_priv05 import style

ACCOUNTS = 10


def withdraw(user, make, seed, warm_up):
    s, steps = start_session(user, None if warm_up else "strangers_device"), []
    stream("mouse", s, user, clicks(1, 12))
    for _ in range(15 if warm_up else 0):
        steps.append(evaluate(s, user, device=None, action="view_page").json()["decision"])
        time.sleep(0.12)
    stream("keyboard", s, user, make(seed))
    r = ask_as_stranger(s, user)
    return r["decision"], round(r["risk"], 3), steps.count("ALLOW")


class TenAccounts(unittest.TestCase):
    def test_no_stranger_gets_in(self):
        rng, rows = random.Random(2026), []
        for i in range(ACCOUNTS):
            hold, gap = rng.uniform(60, 200), rng.uniform(60, 320)
            make = style(hold, hold * rng.uniform(0.1, 0.3), gap, gap * rng.uniform(0.2, 0.5))
            u = owner_account()
            s = start_session(u, "owners_device")
            stream("keyboard", s, u, EV[1200:])
            owner = evaluate(s, u, device="owners_device").json()["decision"]
            straight = withdraw(u, make, 100 + i, False)
            redis("DEL", f"blacklist:{u}")
            after = withdraw(u, make, 200 + i, True)
            known = "strangers_device" in redis("SMEMBERS", f"PROFILE:{u}:devices").split()
            rows.append((owner, straight[0], after[0]))
            print(f"    stranger holds keys {hold:.0f} ms, gaps {gap:.0f} ms | owner {owner} | straight away {straight[:2]} | {after[2]} of 15 pages allowed, then {after[:2]} | device saved: {known}")
        show("owner allowed", sum(r[0] == "ALLOW" for r in rows))
        show("stranger challenged straight away", sum(r[1] == "CHALLENGE" for r in rows))
        n = sum(r[2] == "ALLOW" for r in rows)
        show("stranger allowed after the 15 questions", n)
        self.assertEqual(n, 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
