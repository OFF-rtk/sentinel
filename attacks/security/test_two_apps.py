"""Two apps on one Sentinel (issue 44): what one app can reach of another one, with its own good key. Needs the code of issue 44."""
import concurrent.futures, socket, unittest, urllib.parse
from common import *
from common import _exec


def admin(*words):
    """The admin's command, as in the README."""
    out = subprocess.run(["docker", "compose", "-p", PROJECT, "run", "--rm", "--no-deps", "-T", "migrate", "python", "/db/apps.py", *map(str, words)],
                         cwd=STACK, capture_output=True, text=True, timeout=120)
    if out.returncode:
        raise SystemExit(f"apps.py {words[0]}: {out.stderr.strip()[-300:]}")
    return out.stdout


def new_app():
    """(its name, its key)"""
    name = f"sectest-{uuid.uuid4().hex[:8]}"
    return name, re.search(r"\bsentinel_[\w-]{40,}", admin("add", name))[0]


def session_of(key, user, device="demo_laptop"):
    return post("/sessions", {"user_id": user, "device_id": device}, key).json()["session_id"]


class TwoApps(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.name, cls.other = new_app()

    def test_a_session_of_another_app_does_not_exist(self):
        """The attacker is an app: it knows the user, the device and even the session of the first app."""
        user = new_id("shared")
        s = own_session(user)
        got = {"typing": stream("keyboard", s, user, typing(5), key=self.other).status_code, "question": evaluate(s, user, key=self.other).status_code,
               "proof": post(f"/sessions/{s}/proof", {"user_id": user}, self.other).status_code}
        show("another app in the first app's session", got)
        show("control, the first app itself", evaluate(s, user).status_code)
        self.assertEqual(set(got.values()), {404})
        self.assertEqual(evaluate(s, user).status_code, 200)

    def test_what_one_app_proved_or_did_changes_nothing_in_the_other(self):
        user = new_id("shared")
        own_session(user)
        s = session_of(self.other, user)
        stream("keyboard", s, user, typing(60), key=self.other)
        answer = decision(evaluate(s, user, key=self.other))
        blocked = session_of(self.other, user)
        stream("mouse", blocked, user, robot_line(), key=self.other)
        theirs, mine = decision(evaluate(blocked, user, key=self.other)), start_session(user)
        stream("mouse", mine, user, clicks(2, 12))
        first = decision(evaluate(mine, user))
        show("device proven in the first app, used in the other", answer)
        show("blocked in the other app, then the owner in the first", [theirs, first])
        self.assertEqual((answer, theirs, first), ("CHALLENGE", "BLOCK", "ALLOW"))

    def test_the_database_itself_refuses_the_other_app(self):
        """Somebody who can run SQL with the engine's login, for one app: the filter of our code is not there."""
        user = new_id("shared")
        block(user)
        as_engine = lambda query: _exec("postgres", "psql", "-U", "postgres", "-d", "sentinel", "-qAt", "-c", "SET ROLE sentinel_engine", "-c", query)
        see = f"SELECT count(*) FROM engine.blocks WHERE user_id = '{user}'"
        got = {app: as_engine(f"SET sentinel.app = '{app}'; {see}") for app in (self.name, "first")} | {"no app": as_engine(see)}
        show("rows the engine's login sees of a block of the first app", got)
        self.assertEqual(got, {self.name: "0", "first": "1", "no app": "0"})

    def test_a_flood_of_new_sessions_ends_at_the_apps_limit_and_the_others_go_on(self):
        name, key = new_app()
        user, took = new_id("u"), []
        s = start_session(user)
        with concurrent.futures.ThreadPoolExecutor(20) as crowd:
            begun = time.time()
            flood = [crowd.submit(lambda n: post("/sessions", {"user_id": f"{user}_{n}", "device_id": "x"}, key).status_code, n) for n in range(600)]
            while not all(f.done() for f in flood):
                at = time.time()
                self.assertEqual(stream("mouse", s, user, clicks(1, 3), batch=len(took) + 1).status_code, 204)
                took.append(time.time() - at)
                time.sleep(0.1)
            seconds = time.time() - begun
        started = [f.result() for f in flood].count(201)
        show("600 starts of one app: seconds, sessions started, slowest batch of the other app", [round(seconds, 1), started, round(max(took), 2)])
        self.assertLessEqual(started, 20 * (int(seconds) + 2))
        self.assertLess(started, 600)
        self.assertLess(max(took), 1)

    def test_bodies_that_never_end_stop_nobody(self):
        """An app's server that drops 40 connections halfway, with a good key: more than an app's 30 places."""
        name, key = new_app()
        address = urllib.parse.urlparse(ENGINE)
        begun, halves = time.time(), []
        for _ in range(40):
            s = socket.create_connection((address.hostname, address.port), timeout=30)
            s.sendall(f"POST /sessions HTTP/1.1\r\nHost: x\r\nAuthorization: Bearer {key}\r\nContent-Type: application/json\r\nContent-Length: 50\r\n\r\n{{".encode())
            halves.append(s)
            self.addCleanup(s.close)
        time.sleep(1)
        at = time.time()
        login = post("/sessions", {"user_id": "u", "device_id": "x"}, key, timeout=20).status_code
        took = time.time() - at
        ends = []
        for s in halves:
            said = s.recv(1000)
            while part := s.recv(1000):  # until the engine closes it
                said += part
            ends.append(said.split()[1].decode())
        show("40 bodies that never end: a login of the same app, seconds", [login, round(took, 2)])
        show("what the 40 got, seconds until the last was closed", [sorted(set(ends)), round(time.time() - begun, 1)])
        self.assertEqual((login, set(ends)), (201, {"408"}))
        self.assertLess(took, 1)
        self.assertLess(time.time() - begun, 15)

    def test_a_revoked_key_stops_within_60_seconds(self):
        name, key = new_app()
        number = re.search(r"Key (\d+)", second := admin("key", name))[1]
        new = re.search(r"\bsentinel_[\w-]{40,}", second)[0]
        ask = lambda k: post("/sessions", {"user_id": "u", "device_id": "x"}, k).status_code
        self.assertEqual((ask(key), ask(new)), (201, 201), "both keys work")
        begun = time.time()
        admin("revoke", number)
        while ask(new) != 401 and time.time() - begun < 90:
            time.sleep(1)
        seconds = time.time() - begun
        show("seconds until the revoked key stopped, the older one", [round(seconds), ask(key)])
        self.assertLessEqual(seconds, 62)
        self.assertEqual(ask(key), 201)

    def test_no_key_is_in_the_database_or_a_log(self):
        dump = _exec("postgres", "psql", "-U", "postgres", "-d", "sentinel", "-qAtc", "SELECT to_jsonb(k) FROM engine.app_keys k")
        logs = subprocess.run(["docker", "compose", "-p", PROJECT, "logs", "--no-color"], cwd=STACK, capture_output=True, text=True, timeout=120).stdout
        found = {where: any(k in text for k in (KEY, self.other)) for where, text in (("the table of keys", dump), ("all logs", logs))}
        show("a readable key in", found)
        self.assertEqual(set(found.values()), {False})


if __name__ == "__main__":
    unittest.main(verbosity=2)
