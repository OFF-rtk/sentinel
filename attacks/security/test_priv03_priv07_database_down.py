"""PRIV-3 and PRIV-7: with the database stopped, a known user must not become a "new user", and other calls must not wait.

Stops and starts the TEST stack's Postgres only.
"""
import threading, unittest
from common import *

PG = f"{PROJECT}-postgres-1"


def docker(*a):
    subprocess.run(["docker", *a], check=True, capture_output=True, timeout=60)


class DatabaseDown(unittest.TestCase):
    def setUp(self):
        self.user = new_id("known")
        s = start_session(self.user)
        stream("keyboard", s, self.user, typing(145, seed=90))
        self.assertEqual(evaluate(s, self.user).json()["decision"], "ALLOW")  # the device is now known
        redis("DEL", f"PROFILE:{self.user}:devices")  # as if Redis had restarted empty: the database still knows it

    def tearDown(self):
        docker("start", PG)
        for _ in range(60):
            if subprocess.run(["docker", "exec", PG, "pg_isready", "-h", "127.0.0.1", "-U", "postgres"], capture_output=True).returncode == 0:
                return time.sleep(2)
            time.sleep(0.5)

    def strange_device(self):
        s = start_session(self.user, "never_seen_device")
        stream("keyboard", s, self.user, typing(145, seed=91))
        return evaluate(s, self.user, device="never_seen_device").json()

    def test_control_unknown_device_is_challenged_with_database_up(self):
        r = self.strange_device()
        show("database up, unknown device", [r["decision"], r["risk"]])
        self.assertNotEqual(r["decision"], "ALLOW")

    def test_unknown_device_is_not_trusted_with_database_down(self):
        docker("stop", "-t", "2", PG)
        r = self.strange_device()
        show("database down, unknown device", [r["decision"], r["risk"]])
        self.assertNotEqual(r["decision"], "ALLOW", "a failed read was taken for a new user")

    def test_health_answers_quickly_while_a_question_waits(self):
        s = start_session(self.user)
        stream("mouse", s, self.user, clicks(1, 12))
        docker("stop", "-t", "2", PG)
        t = threading.Thread(target=evaluate, args=(s, self.user))
        t.start()
        time.sleep(0.2)
        start = time.time()
        requests.get(f"{ENGINE}/health", timeout=90)
        took = round(time.time() - start, 1)
        t.join()
        show("/health while one question waits for the database, seconds", took)
        self.assertLess(took, 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
