"""Attacks on the contract for apps, /v1 (issue 52). The attacker is a user or a page of the app; the app does what docs/api/README.md says. Needs the
code of issue 52."""
import threading, unittest
from common import *
from test_two_apps import admin, new_app

BROWSER = "Mozilla/5.0 (X11; Linux x86_64) Firefox/140.0"
STRONG = {"strictness": "normal", "without_answer": "hold", "proofs": ["code", "passkey"]}
SETTINGS = {"actions": {"login": STRONG, "withdraw": STRONG, "change language": {"strictness": "relaxed", "without_answer": "go_on", "proofs": ["email", "code", "passkey"]}}}


def load_settings(app):
    subprocess.run(["docker", "compose", "-p", PROJECT, "run", "--rm", "--no-deps", "-T", "migrate", "python", "/db/apps.py", "settings", app],
                   cwd=STACK, input=json.dumps(SETTINGS), capture_output=True, text=True, timeout=120, check=True)


class Visit:
    def __init__(self, key, user=None, device="d-1"):
        self.key, self.user, self.device, self.number = key, user, device, 0
        self.id = post("/v1/sessions", {"device": device} | ({"user": user} if user else {}), key).json()["session"]

    def person(self, seed=1):
        """Typing and a mouse that look like a person's."""
        presses, open_ones = [], {}
        for e in typing(150, seed=seed):
            if e["event_type"] == "DOWN":
                open_ones[e["key"]] = {"press": len(presses) + 1 + self.number * 1000, "kind": "letter", "down": e["timestamp"]}
                presses.append(open_ones[e["key"]])
            elif e["key"] in open_ones:
                open_ones.pop(e["key"])["up"] = e["timestamp"]
        return self.send(presses, clicks(2, 12))

    def send(self, keys, pointer, user=None):
        self.number += 1
        body = {"number": self.number, "keys": keys, "pointer": [{"kind": e["event_type"].lower(), "x": e["x"], "y": e["y"], "at": e["timestamp"]} for e in pointer]}
        r = post(f"/v1/sessions/{self.id}/behaviour", body | ({"user": user or self.user} if user or self.user else {}), self.key)
        assert r.status_code == 204, r.text
        return self

    def ask(self, action, user, **more):
        return said(post("/v1/decisions", {"session": self.id, "question": uuid.uuid4().hex, "action": action, "user": user, "role": "customer",
                                           "client": {"device": self.device, "address": "192.168.1.100", "browser": BROWSER}} | more, self.key))

    def report(self, outcome, user, **more):
        return said(post("/v1/outcomes", {"report": uuid.uuid4().hex, "outcome": outcome, "session": self.id, "user": user} | more, self.key))


def said(r):
    """The decision, the word of the error, or the status."""
    body = r.json() if r.content else {}
    return body.get("decision") or body.get("error", {}).get("word") or r.status_code


class Contract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app, cls.key = new_app()
        load_settings(cls.app)
        cls.test_key = re.search(r"\bsentinel_test_[\w-]{40,}", admin("key", cls.app, "--test"))[0]
        until = time.time() + 70  # settings count within 60 seconds
        while Visit(cls.key, "u").ask("withdraw", "u") == "unknown_action" and time.time() < until:
            time.sleep(2)

    def test_a_thief_logs_in_as_themselves_and_asks_as_the_victim(self):
        thief, victim = new_id("thief"), new_id("victim")
        v = Visit(self.key).person()
        got = {"code": v.report("proof_passed", thief, proof="code"), "login": v.ask("login", thief), "logged in": v.report("login_worked", thief)}
        v.user = thief
        got |= {"withdraw as the victim": v.ask("withdraw", victim), "log in as the victim too": v.report("login_worked", victim),
                "control, withdraw as themselves": v.person(2).ask("withdraw", thief)}
        show("one session, two users", got)
        self.assertEqual(list(got.values()), [204, "allow", 204, "other_user", "other_user", "allow"])

    def test_a_withdrawal_called_a_login(self):
        """D-074: a login is cleared of its review by a code. The app is confused, or takes the action from the page."""
        user = new_id("u")
        v = Visit(self.key, user).person()
        got = {name: v.ask(name, user) for name in ("login", "Login", "log-in", "withdraw ", "unknown")}
        show("other names for a withdrawal after the login", got)
        show("control, its own name", v.ask("withdraw", user))
        self.assertEqual(list(got.values()), ["after_login"] + ["unknown_action"] * 4)
        self.assertEqual(records(user)[0], 1, "only the question with its own name has a record")

    def test_a_thief_with_the_mailbox(self):
        """The password and the mailbox are stolen. An email code is enough for the language, never for money, now or on the next visit."""
        user = new_id("victim")
        v = Visit(self.key, user, device="thiefs").person()
        got = {"email": v.report("proof_passed", user, proof="email"), "language": v.ask("change language", user), "withdraw": v.ask("withdraw", user)}
        got["withdraw, next visit"] = Visit(self.key, user, device="thiefs").person(2).ask("withdraw", user)
        show("after an email code", got)
        self.assertEqual(list(got.values()), [204, "allow", "challenge", "challenge"])
        self.assertEqual(known_devices(user), [])

    def test_an_email_code_cleans_nothing_on_the_owners_device(self):
        """The thief has a copy of the owner's device number, and the mailbox. Their cursor jumps. Is that forgotten after a small action?"""
        user = new_id("owner")
        Visit(self.key, user, device="laptop").report("proof_passed", user, proof="code")
        t = time.time() * 1000
        jump = [{"x": 100 + 9 * i, "y": 300 + i % 3, "event_type": "MOVE", "timestamp": t + 17 * i} for i in range(12)]
        jump += [{"x": 1900 - 3 * i, "y": 900 + i % 2, "event_type": "MOVE", "timestamp": t + 192 + 18 * i} for i in range(5)]
        got = {"control, the owner": Visit(self.key, user, device="laptop").person().ask("withdraw", user)}
        v = Visit(self.key, user, device="laptop").person(2).send([], jump + [jump[-1] | {"event_type": "CLICK", "timestamp": t + 400}])
        got |= {"withdraw": v.ask("withdraw", user), "email": v.report("proof_passed", user, proof="email"), "language": v.ask("change language", user),
                "withdraw after it": v.ask("withdraw", user)}
        show("a jump, then an email code", got)
        self.assertEqual(list(got.values()), ["allow", "challenge", 204, "allow", "challenge"])

    def test_a_blocked_robot_tries_other_names(self):
        first, second = new_id("u"), new_id("u")
        v = Visit(self.key).send([], robot_line())
        got = {"first name": v.ask("login", first), "second name": v.ask("login", second), "a code": v.report("proof_passed", second, proof="code")}
        show("a robot before the login", got)
        self.assertEqual(list(got.values()), ["block", "block", "blocked"])

    def test_which_accounts_exist(self):
        """The app asks for an unknown name too (user: null). Do the answers differ?"""
        differs = lambda r: {k: v for k, v in r.json().items() if k not in ("reference", "counts_until")}
        answers = []
        for user in (new_id("known"), None):
            v = Visit(self.key).person()
            answers.append(differs(post("/v1/decisions", {"session": v.id, "question": "1", "action": "login", "user": user, "role": "customer",
                                                          "client": {"device": v.device, "address": "192.168.1.100", "browser": BROWSER}}, self.key)))
        show("login of a known and an unknown name", answers)
        self.assertEqual(*answers)

    def test_a_flood_with_a_test_key(self):
        """A test key leaks more easily. What can it reach, and does it slow the real app?"""
        user = new_id("victim")
        v = Visit(self.key, user).person()
        v.report("proof_passed", user, proof="code")
        rows = lambda: sql("SELECT (SELECT count(*) FROM engine.audit_logs) + (SELECT count(*) FROM engine.outcomes) + (SELECT count(*) FROM engine.user_context)")
        before, stop, count = rows(), threading.Event(), []

        def flood():
            while not stop.is_set():
                body = {"session": "ses_test_x", "question": "1", "action": "withdraw", "user": user, "role": "customer", "test_answer": "allow",
                        "client": {"address": "192.168.1.100", "browser": BROWSER}}
                r = post("/v1/decisions", body, self.test_key)
                count.append((r.status_code, r.json()["test"]))
        crowd = [threading.Thread(target=flood) for _ in range(20)]
        [t.start() for t in crowd]
        took = []
        for _ in range(20):
            begun = time.time()
            self.assertEqual(v.ask("withdraw", user), "allow")
            took.append(time.time() - begun)
            time.sleep(0.1)
        stop.set()
        [t.join() for t in crowd]
        reach = {"a real session": said(post("/v1/outcomes", {"report": "1", "outcome": "proof_passed", "session": v.id, "user": user, "proof": "code"}, self.test_key)),
                 "an old address": evaluate(v.id, user, key=self.test_key).status_code}
        show("test requests, and the slowest real question meanwhile in seconds", [len(count), round(max(took), 2)])
        show("what a test key reaches", reach)
        self.assertEqual(set(count), {(200, True)})
        self.assertEqual(int(rows()) - int(before), 20, "only the 20 real questions have a record")
        self.assertEqual(reach, {"a real session": "no_session", "an old address": 403})
        self.assertLess(max(took), 1)

    def test_what_was_sent_is_in_no_error_and_no_log(self):
        secret = f"hunter2-{uuid.uuid4().hex}"
        v = Visit(self.key, "u")
        base = {"session": v.id, "question": "1", "action": "withdraw", "user": "u", "role": "customer", "client": {"device": "d-1", "address": "192.168.1.100", "browser": BROWSER}}
        wrong = [("/v1/decisions", base | {"action": secret}), ("/v1/decisions", base | {secret: 1}), ("/v1/decisions", base | {"role": secret}),
                 (f"/v1/sessions/{v.id}/behaviour", {"number": 1, "keys": [{"press": 1, "key": secret, "down": 1}]}), ("/v1/outcomes", {"outcome": secret})]
        replies = [post(path, body, self.key) for path, body in wrong]
        logs = subprocess.run(["docker", "compose", "-p", PROJECT, "logs", "--no-color", "engine"], cwd=STACK, capture_output=True, text=True, timeout=120).stdout
        show("errors", [said(r) for r in replies])
        self.assertEqual({r.status_code for r in replies}, {422})
        self.assertFalse(any(secret in r.text for r in replies) or secret in logs)


if __name__ == "__main__":
    unittest.main(verbosity=2)
