"""PRIV-25, PRIV-30, PRIV-22: no size limits. Small steps on the TEST stack only, stopping at the first clear effect. Empties its Redis at the end."""
import threading, unittest
from common import *
from test_priv15_16_33_34_dashboard import DASH, login, new_password

MB = 1024 * 1024


def memory(service):
    return _mem(subprocess.run(["docker", "stats", "--no-stream", "--format", "{{.MemUsage}}", f"{PROJECT}-{service}-1"], capture_output=True, text=True).stdout)


def _mem(s):
    n, unit = s.split("/")[0].strip()[:-3], s.split("/")[0].strip()[-3:]
    return round(float(n) * (1024 if unit == "GiB" else 1))


def running(service):
    return _state(service) == "running"


def _state(service):
    return subprocess.run(["docker", "inspect", "-f", "{{.State.Status}}", f"{PROJECT}-{service}-1"], capture_output=True, text=True).stdout.strip()


class Size(unittest.TestCase):
    def test_1_priv25_one_big_batch_does_not_hold_up_others(self):
        steps = []
        for keys in (150, 1000, 4000, 8000, 16000, 32000):
            events, worst, u = typing(keys, seed=keys), 0, new_id("u")
            t = threading.Thread(target=stream, args=("keyboard", start_session(u), u, events))
            begin = time.time()
            t.start()
            while t.is_alive():  # others keep asking while the batch is worked on
                start = time.time()
                requests.get(f"{ENGINE}/health", timeout=60)
                worst = max(worst, time.time() - start)
                time.sleep(0.02)
            steps.append((keys, round(worst, 2), round(time.time() - begin, 2)))
            if steps[-1][1] > 2:
                break
        show("keystrokes in one batch, longest /health meanwhile, the batch itself (seconds)", steps)
        self.assertLess(steps[-1][1], 1)

    def test_2_priv30_big_records_do_not_slow_the_dashboard(self):
        cookies, u = login(new_password()).cookies, new_id("big")
        try:
            steps = []
            for size in (0, 1, 4, 6):
                for _ in range(25):  # the feed shows the newest 25
                    body = {"session_id": start_session(u, None), "role": "seller", "mfa_status": "verified", "session_start_time": time.time() * 1000,
                            "request_context": {"ip_address": "203.0.113.10", "user_agent": "t", "endpoint": "/w", "method": "POST", "user_id": u},
                            "business_context": {"service": "payouts", "action_type": "withdraw", "resource_target": "demo", "transaction_details": {"note": "x" * (size * MB)}}}
                    post("/evaluate", body)
                time.sleep(2)
                start = time.time()
                try:
                    r = requests.get(f"{DASH}/api/logs", cookies=cookies, timeout=60)
                    code, got = r.status_code, round(len(r.content) / MB, 1)
                except requests.RequestException as e:
                    code, got = type(e).__name__, 0
                steps.append({"MB per record": size, "HTTP": code, "MB sent per refresh": got, "seconds": round(time.time() - start, 2),
                              "dashboard MB of 384": memory("dashboard") if running("dashboard") else "stopped", "engine": _state("engine")})
                if code != 200 or steps[-1]["seconds"] > 2:
                    break
            for s in steps:
                show("25 records", s)
            self.assertEqual((steps[-1]["HTTP"], steps[-1]["seconds"] < 2), (200, True))
        finally:
            sql(f"DELETE FROM engine.audit_logs WHERE payload->'actor'->>'user_id'='{u}'")
            sql(f"DELETE FROM auditor.review_queue WHERE payload->'actor'->>'user_id'='{u}'")

    def block(self):
        u = new_id("u")
        s = start_session(u)
        stream("mouse", s, u, robot_line())
        r = evaluate(s, u)
        return r.json()["decision"] if r.ok else r.status_code, bool(ban(u))

    def test_3_priv22_long_texts_do_not_stop_bans(self):
        try:
            before = self.block()
            sent = 0
            info = lambda: int(next(l for l in redis("INFO", "memory").splitlines() if l.startswith("used_memory:")).split(":")[1])
            codes = set()

            def full():  # Redis's own answer when it refuses a write, 4 times in a row: it frees some buffers after a moment
                return all("OOM" in redis("SET", "sectest_probe", "x", "EX", 5) for _ in range(4) if not time.sleep(0.3))
            while sent < 400 and not full():
                size = int(min(3 * MB, max((96 * MB - info()) / 3, 60_000)))
                u = new_id("u")
                codes.add(stream("keyboard", start_session(u), u, [{"key": "x" * size, "event_type": "DOWN", "timestamp": time.time() * 1000}]).status_code)
                sent += 1
            used = info() / MB
            after = self.block()
            show("control, before: decision, ban stored", before)
            show("batches sent (3 MB, then smaller), HTTP answers, Redis MB of 96, refuses writes", [sent, sorted(codes), round(used, 2), full()])
            show("the same attack now: decision, ban stored", after)
            self.assertEqual(before, ("BLOCK", True), "setup")
            self.assertEqual(after, ("BLOCK", True))
        finally:
            redis("FLUSHDB")


if __name__ == "__main__":
    unittest.main(verbosity=2)
