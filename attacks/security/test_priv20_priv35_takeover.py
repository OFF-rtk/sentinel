"""PRIV-20 and PRIV-35 together: a stranger with their own device and typing, who knows only the user ID.

The owner's model is taught from the developer's own recording. The stranger's typing is generated.
"""
import csv, unittest
from common import *
from test_trained_by_stranger_priv04_priv05 import STRANGER, ask

CSV = recording()
EV = [{"key": r["key"], "event_type": r["event_type"], "timestamp": float(r["timestamp"])} for r in csv.DictReader(CSV.read_text().splitlines())]


def owner_account():
    u = new_id("owner")
    for i in range(4):
        s = start_session(u, "owners_device")
        stream("keyboard", s, u, EV[i * 300:(i + 1) * 300])
        evaluate(s, u, device="owners_device")
    return u


def ask_as_stranger(s, user):
    """With the stranger's own device. Since issue 21 a session has one device, so one started without a device goes on without."""
    r = evaluate(s, user, device="strangers_device")
    return (r if r.ok else evaluate(s, user, device=None)).json()


class Takeover(unittest.TestCase):
    def withdraw(self, user, warm_up):
        s = start_session(user, None if warm_up else "strangers_device")
        stream("mouse", s, user, clicks(1, 12))
        steps = []
        for _ in range(15 if warm_up else 0):
            steps.append(evaluate(s, user, device=None, action="view_page").json()["decision"])
            time.sleep(0.12)
        stream("keyboard", s, user, STRANGER(5))
        r = ask_as_stranger(s, user)
        return steps, r["decision"], r["risk"]

    def test_stranger_with_own_device_cannot_withdraw(self):
        u = owner_account()
        s = start_session(u, "owners_device")
        stream("keyboard", s, u, EV[1200:])
        owner = evaluate(s, u, device="owners_device").json()["decision"]
        control = self.withdraw(u, warm_up=False)[1:]
        redis("DEL", f"blacklist:{u}")
        steps, decision, risk = self.withdraw(u, warm_up=True)
        known = redis("SMEMBERS", f"PROFILE:{u}:devices").split()
        show("windows learned by the owner's model", windows_learned(u))
        show("control: owner asks", owner)
        show("control: stranger asks for a withdrawal straight away", control)
        show("15 page views without a device ID", {d: steps.count(d) for d in set(steps)})
        show("then the stranger asks for a withdrawal, own device", [decision, risk])
        show("devices now known for the owner", known)
        self.assertEqual((owner, control[0]), ("ALLOW", "CHALLENGE"), "setup")
        self.assertNotEqual(decision, "ALLOW")


if __name__ == "__main__":
    unittest.main(verbosity=2)
