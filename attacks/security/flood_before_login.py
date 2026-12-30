"""Fills the TEST copy's Redis with sessions that never log in (issue 70), while others use Sentinel. Prints what each of them got.

    python3 -B flood_before_login.py <kind> [seconds] [sessions a second that the attacker tries] [seconds that a visitor reads first] [memory of Redis, MB]

Kinds: bare (a session and nothing else), typing (one batch that fills as much as a cheap one can), robot (each gets itself blocked), names (the same, each with the longest device name that is allowed), gaps (each gets half a strike), strikes (each gets 3.5 and never asks), renewed (each gets 2.5, and every 40 seconds a question and 2 again).
At the app's default limits. Less memory than the usual 96 MB is full sooner, so a run can be shorter; it is harder for the visitors, not easier. The attacker is a visitor of the first app; the app passes on whatever its page sends. No number here is about an app that limits
its visitors by address, as the ready-made code does.
"""
import collections, concurrent.futures, statistics, subprocess, sys, threading
from common import *
from test_two_apps import new_app
from test_v1_contract import BROWSER, load_settings

LINE = [{"kind": e["event_type"].lower(), "x": e["x"], "y": e["y"], "at": e["timestamp"]} for e in robot_line()]


def presses(count, first, seed):
    found, open_ones = [], {}
    for e in typing(count, seed=seed):
        if e["event_type"] == "DOWN":
            open_ones[e["key"]] = {"press": first + len(found), "kind": "letter", "down": e["timestamp"]}
            found.append(open_ones[e["key"]])
        elif e["key"] in open_ones:
            open_ones.pop(e["key"])["up"] = e["timestamp"]
    return found


def pointer(count):
    """A hand's movement with bends, so that no rule sees a robot."""
    rng, at, x, y, found = random.Random(count), time.time() * 1000 - count * 20, 300.0, 300.0, []
    for _ in range(count):
        x, y, at = x + rng.gauss(2, 3), y + rng.gauss(1, 3), at + rng.uniform(16, 24)
        found.append({"kind": "move", "x": round(x), "y": round(y), "at": at})
    return found


class Caller:
    """The app's server for one visitor. Counts what Sentinel answers."""

    def __init__(self, key, user=None, device="d-1"):
        self.key, self.user, self.device, self.id, self.number, self.http = key, user, device, None, 0, requests.Session()

    def post(self, path, body):
        return self.http.post(ENGINE + path, json=body, timeout=30, headers={"Authorization": f"Bearer {self.key}"})

    def start(self):
        r = self.post("/v1/sessions", {"device": self.device} | ({"user": self.user} if self.user else {}))
        self.id, self.number = r.json().get("session"), 0
        return r.status_code

    def send(self, keys=(), moves=(), skip=0):
        self.number += 1 + skip
        return self.post(f"/v1/sessions/{self.id}/behaviour", {"number": self.number, "keys": list(keys), "pointer": list(moves)} | ({"user": self.user} if self.user else {})).status_code

    def ask(self, action, user):
        r = self.post("/v1/decisions", {"session": self.id, "question": uuid.uuid4().hex, "action": action, "user": user, "role": "customer",
                                        "client": {"device": self.device, "address": "192.168.1.100", "browser": BROWSER}})
        return r.json().get("decision") or r.json()["error"]["word"]

    def report(self, outcome, user, **more):
        return self.post("/v1/outcomes", {"report": uuid.uuid4().hex, "outcome": outcome, "session": self.id, "user": user} | more).status_code


def attack(kind, key):
    """One session of the attacker. False: the app wasn't allowed to start it."""
    c = Caller(key, device=new_id("d") + "\U0001F600" * 220 if kind == "names" else new_id("d"))
    if c.start() != 201:
        return False
    if kind == "typing":
        c.send(TYPED, MOVED)
    elif kind in ("robot", "names"):
        c.send(TYPED, LINE + MOVED)
        c.ask("login", None)
    elif kind == "gaps":
        c.send(TYPED, MOVED, skip=11)
    elif kind == "strikes":
        for _ in range(7):
            c.send(TYPED[:1], skip=11)
    elif kind == "renewed":
        skipped(c, 5)
        RENEW.append((time.time() + 40, c))
    return True


def skipped(c, times):
    """Half a strike each. Skipping drops the behaviour from before, so the last batch is the one that fills."""
    for n in range(1, times + 1):
        c.send(*(TYPED, MOVED) if n == times else (TYPED[:1],), skip=11)


def renew(c):
    """A question starts the time of the strikes again."""
    c.ask("login", None)
    skipped(c, 4)
    RENEW.append((time.time() + 40, c))


RENEW = collections.deque()  # when, and which session. Always sorted, as each waits for equally long
TYPED, MOVED = presses(150, 1, 1), pointer(300)  # one batch that the engine takes in quickly and that fills much: no click, so all moves wait for one


def honest(key, wait, log):
    """Somebody who opens the login page, waits, types for 5 seconds and logs in. The app follows docs/api: again after a 429, a new session after a 404."""
    c, user = Caller(key, device=new_id("d")), new_id("honest")
    tries, code, again = 0, 0, 0
    while code != 201 and tries < 5:  # the visitor's page asks again after a second, at most 4 times
        time.sleep(1 if tries else 0)
        tries, code = tries + 1, c.start()
    if code != 201:
        return log.append(("couldn't start", f"{code}", tries))
    time.sleep(wait)
    for n in range(5):
        code = c.send(presses(12, 1 + n * 12, n), pointer(30))
        if code == 404:
            again += 1
            if c.start() != 201:
                return log.append(("lost the session, no new one", "", tries))
        time.sleep(1)
    got = c.ask("login", user), c.report("proof_passed", user, proof="code"), c.ask("login", user), c.report("login_worked", user)
    good = got == ("challenge", 204, "allow", 204)
    log.append(("logged in" if good else "couldn't log in", "started again" if again else "" if good else str(got), tries))


def goes_on(key, stop, log, took):
    """A user who is logged in: a batch and a question each second. took: the seconds of each pair."""
    c = Caller(key, new_id("user"))
    c.start(), c.report("proof_passed", c.user, proof="code")
    while not stop.wait(1):
        begun = time.time()
        log[c.send(presses(12, 1 + c.number * 12, c.number), pointer(30)), c.ask("withdraw", c.user)] += 1
        took.append(time.time() - begun)


def memory():
    """Used and allowed, in MB."""
    info = dict(line.split(":", 1) for line in redis("INFO", "memory").splitlines() if ":" in line)
    return int(info["used_memory"]) / 2**20, int(info["maxmemory"]) / 2**20


def start_engine_again():
    """It reads Redis's limit once a minute, so for that long it would go on with the one of the run before (P-167)."""
    subprocess.run(["docker", "restart", f"{PROJECT}-engine-1"], check=True, capture_output=True, timeout=60)
    for _ in range(60):
        time.sleep(0.5)
        try:
            if requests.get(ENGINE + "/health", timeout=2).ok:
                return
        except requests.ConnectionError:
            pass
    raise SystemExit("The copy's engine didn't start again")


def run(kind, seconds=60, rate=20, wait=0, limit=96, apart=1.0, every=10):
    """The flood, with an honest visitor every `apart` seconds. Gives what happened to everybody."""
    redis("FLUSHDB")  # what an earlier flood left
    redis("CONFIG", "SET", "maxmemory", f"{limit}mb")
    start_engine_again()
    sql("UPDATE engine.app_keys SET revoked_at = now() WHERE app LIKE 'sectest-%' AND revoked_at IS NULL")  # three apps in every run: they share the room
    try:
        return _run(kind, seconds, rate, wait, apart, every)
    finally:
        redis("FLUSHDB")
        redis("CONFIG", "SET", "maxmemory", "96mb")


def _run(kind, seconds, rate, wait, apart, every):
    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        (first, key), (other, other_key) = pool.map(lambda _: new_app(), range(2))
        list(pool.map(load_settings, (first, other)))
    time.sleep(1.1)
    post("/v1/sessions", {}, "a key that nobody has")  # so the engine reads keys and settings again now, and not in 30 seconds
    RENEW.clear()
    stop, visitors, mine, theirs = threading.Event(), [], collections.Counter(), collections.Counter()
    full_at, lines, my_times, their_times, begun = None, [], [], [], time.time()
    with concurrent.futures.ThreadPoolExecutor(120) as pool:
        users = [pool.submit(goes_on, key, stop, mine, my_times), pool.submit(goes_on, other_key, stop, theirs, their_times)]
        people, attacks, renewals, n, seen, came = [], [], [], 0, 0.0, 0.0
        while (now := time.time() - begun) < seconds:
            if n < now * rate:
                attacks.append(pool.submit(attack, kind, key))
                n += 1
            while RENEW and RENEW[0][0] <= time.time():
                renewals.append(pool.submit(renew, RENEW.popleft()[1]))
            if came <= now < seconds - 12 - wait:
                people.append(pool.submit(honest, key, wait, visitors))
                came += apart
            if seen <= now:
                used, limit = memory()
                share = int(redis("HGET", f"{first}:OPEN_SIZES", "") or 0) / 2**20  # since issue 70
                full_at = full_at or (round(now) if used >= limit * 0.99 else None)
                lines.append((round(used, 1), round(share, 1)))
                print(f"    {now:4.0f} s: {used:5.1f} of {limit:.0f} MB, {share:4.1f} by this app's sessions before a login", flush=True)
                seen += every
            time.sleep(0.005)
        concurrent.futures.wait([*attacks, *people, *renewals])
        stop.set()
        concurrent.futures.wait(users)
    started = sum(a.result() for a in attacks)
    for work in (*people, *users, *renewals):
        work.result()
    result = {"kind": kind, "attacker tried": n, "attacker started": started, "full after seconds": full_at, "most memory MB": max(used for used, _ in lines), "most before a login MB": max(share for _, share in lines),
              "honest": dict(collections.Counter(what for what, _, _ in visitors)), "honest, first try": sum(t == 1 for w, _, t in visitors if w == "logged in"),
              "honest, details": dict(collections.Counter(why for _, why, _ in visitors if why)),
              "a user of this app": {str(k): v for k, v in mine.items()}, "a user of another app": {str(k): v for k, v in theirs.items()},
              "their seconds, median and slowest": [[round(statistics.median(t), 2), round(max(t), 2)] for t in (my_times, their_times) if t]}
    show("result", result)
    return result


if __name__ == "__main__":
    run(sys.argv[1], *(int(a) for a in sys.argv[2:]))
