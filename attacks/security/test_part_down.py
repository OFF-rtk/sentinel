"""PRIV-3, PRIV-7 and PRIV-22 again, for issue 25: stop, freeze or fill one part of the TEST copy, and ask.

A question must never get an ALLOW that way, a batch no OK, and others must not wait. Every test puts the part back.
The times are of this computer with whatever else runs on it: they show that others don't wait, not how fast the engine is.
"""
import concurrent.futures, threading, unittest
from common import *

PG, RD = f"{PROJECT}-postgres-1", f"{PROJECT}-redis-1"


def docker(*a):
    subprocess.run(["docker", *a], check=True, capture_output=True, timeout=60)


def timed(work):
    start = time.time()
    r = work()
    return r, round(time.time() - start, 2)


def wait_for_both():
    for _ in range(120):
        try:
            if redis("PING") == "PONG" and sql("SELECT 1") == "1":
                return time.sleep(1.5)  # the engine tries a part that was away once a second
        except (RuntimeError, subprocess.TimeoutExpired):
            pass
        time.sleep(0.5)
    raise SystemExit("the copy didn't come back")


class PartDown(unittest.TestCase):
    def setUp(self):
        """An owner on their own device. The control: with everything up they are allowed."""
        self.user = new_id("owner")
        self.s = own_session(self.user)
        stream("keyboard", self.s, self.user, typing(145, seed=90))
        self.batch = 1
        self.assertEqual(decision(evaluate(self.s, self.user)), "ALLOW")

    def tearDown(self):
        for name in (PG, RD):
            subprocess.run(["docker", "unpause", name], capture_output=True, timeout=60)
            docker("start", name)
        wait_for_both()

    def send(self):
        self.batch += 1
        return stream("keyboard", self.s, self.user, typing(20), batch=self.batch)

    def while_away(self, how, name):
        docker(*how, name)
        first, took = timed(lambda: evaluate(self.s, self.user))
        batch, batch_took = timed(self.send)
        later = [decision(evaluate(self.s, self.user)) for _ in range(5)]
        show(f"{name.split('-')[-2]} {how[0]}", {"first question": decision(first), "seconds": took, "batch": batch.status_code, "batch seconds": batch_took, "next questions": later})
        self.assertNotIn("ALLOW", [decision(first), *later])
        self.assertEqual(batch.status_code, 503)
        self.assertLess(took, 5)
        return decision(first), later

    def back(self):
        self.tearDown()
        r = decision(evaluate(self.s, self.user))
        show("the part is back, the engine was not restarted", r)
        self.assertEqual(r, "ALLOW")

    def test_redis_stopped(self):
        first, later = self.while_away(("stop", "-t", "2"), RD)
        self.assertEqual({first, *later}, {"CHALLENGE"})
        self.back()

    def test_redis_frozen(self):
        first, later = self.while_away(("pause",), RD)
        self.assertEqual({first, *later}, {"CHALLENGE"})
        self.back()

    def test_postgres_stopped(self):
        first, later = self.while_away(("stop", "-t", "2"), PG)
        self.assertEqual({first, *later}, {"refused, HTTP 503"})
        self.back()

    def test_postgres_frozen(self):
        first, later = self.while_away(("pause",), PG)
        self.assertEqual({first, *later}, {"refused, HTTP 503"})
        self.back()

    def others_while_questions_wait(self, how, waiting):
        """The slowest of 20 calls of each kind that doesn't need Postgres, while `waiting` questions wait for it."""
        other = new_id("other")
        mine = start_session(other)
        askers = [(start_session(u), u) for u in (new_id("asker") for _ in range(waiting))]
        time.sleep(1)  # an app may start 20 sessions in one second. These and the 20 below must not meet in the same one
        docker(*how, PG)
        slowest, stop = {}, threading.Event()

        def ask(asker):
            while not stop.is_set():
                evaluate(*asker)

        with concurrent.futures.ThreadPoolExecutor(waiting) as pool:
            for asker in askers:
                pool.submit(ask, asker)
            time.sleep(0.2)
            try:
                for i in range(20):
                    for name, call in (("health", lambda: requests.get(f"{ENGINE}/health", timeout=60)),
                                       ("new session", lambda: post("/sessions", {"user_id": new_id("new"), "device_id": "x"})),
                                       ("mouse batch", lambda: stream("mouse", mine, other, clicks(1, 12), batch=i + 1))):
                        r, took = timed(call)
                        self.assertTrue(r.ok, (name, r.status_code))
                        slowest[name] = max(took, slowest.get(name, 0))
                    time.sleep(0.05)
            finally:
                stop.set()
        show(f"postgres {how[0]}, {waiting} waiting: the slowest of 20 others, seconds", slowest)
        return slowest

    def test_others_go_on_while_one_question_waits(self):
        for how in (("stop", "-t", "2"), ("pause",)):
            slowest = self.others_while_questions_wait(how, 1)
            self.assertLess(max(slowest.values()), 1)
            self.tearDown()

    def test_others_go_on_while_20_questions_wait(self):
        self.assertLess(max(self.others_while_questions_wait(("pause",), 20).values()), 1)

    def test_a_full_redis_accepts_nothing_and_allows_nobody(self):
        limit = redis("CONFIG", "GET", "maxmemory").split()[-1]
        try:
            redis("CONFIG", "SET", "maxmemory", "1mb")
            batch, new = self.send(), post("/sessions", {"user_id": self.user, "device_id": "demo_laptop"})
            asked = [decision(evaluate(self.s, self.user)) for _ in range(3)]
        finally:
            redis("CONFIG", "SET", "maxmemory", limit)
        show("redis full", {"batch": batch.status_code, "new session": new.status_code, "questions": asked})
        self.assertEqual((batch.status_code, new.status_code), (503, 503))
        self.assertEqual(asked, ["CHALLENGE"] * 3)
        self.batch -= 1
        self.assertEqual(self.send().status_code, 204)  # the same batch, once there is room

    def test_one_account_cannot_fill_redis_with_sessions(self):
        user, started = new_id("many"), []
        used = lambda: int(re.search(r"used_memory:(\d+)", redis("INFO", "memory"))[1])
        memory = used()
        for n in range(300):
            started.append(start_session(user, f"device-{n}"))
            stream("keyboard", started[-1], user, typing(60, seed=n))
        # counted by name: the number of all keys includes counters that ended and that Redis hasn't removed yet
        left = {what: int(redis("EXISTS", *(kept(what, s) for s in started))) for what in ("SESSION", "KEYBOARD_STATE")}
        show("300 sessions of one account", {"kept in Redis": left, "more memory, KB": (used() - memory) // 1024})
        self.assertLessEqual(max(left.values()), 20)
        newest = start_session(user)
        stream("mouse", newest, user, clicks(1, 12))
        self.assertEqual(decision(evaluate(newest, user)), "CHALLENGE")  # a new session is never refused: nobody is locked out


if __name__ == "__main__":
    unittest.main(verbosity=2)
