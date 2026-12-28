"""The fixed sessions both engines are given: one person's recordings, and generated bots.

A session is a list of requests, each with the second it is sent at. Nothing here is random between runs: the
generated typing uses a fixed seed.
"""

import csv
import random
from pathlib import Path

ASSETS = Path(__file__).resolve().parent.parent / "assets"
BROWSER = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0 Safari/537.36"
LONDON, MILTON = "81.2.69.142", "216.160.83.56"  # both are in MaxMind's test file
TRAINED_USER = "trained_owner"
# Whose laptop was proven before. The bots with accounts of their own ("typist_*", "mouse_*" with a made-up line) never prove anything
HONEST = {"person", TRAINED_USER, "mouse_person", "traveller", "quiet", "script", "intern", "o'brien \"%s\" ключ", "repeat", "replayer",
          "gapper", "hurry", "edge_person", "jump_person", "corner_person"}
EPOCH_MS = 1_770_400_000_000.0


def keyboard_recording():
    """The recorded keys, as the engine's processor takes them."""
    return _keys()


def _recording(name):
    with open(ASSETS / name, newline="") as f:
        return list(csv.DictReader(f))


def _keys():
    return [{"key": r["key"], "event_type": r["event_type"], "timestamp": float(r["timestamp"])}
            for r in _recording("human_keyboard_recording.csv")]


def _moves():
    return [{"x": int(r["x"]), "y": int(r["y"]), "event_type": r["event_type"], "timestamp": float(r["timestamp"])}
            for r in _recording("human_mouse_recording.csv")]


def _shift(events, at):
    """The same events, starting at second `at` of the fixed clock."""
    move = EPOCH_MS + at * 1000 - events[0]["timestamp"]
    return [{**e, "timestamp": e["timestamp"] + move} for e in events]


def _batches(events, size):
    return [events[i:i + size] for i in range(0, len(events), size)]


class Session:
    """Builds the requests of one browser session."""

    def __init__(self, name, user, at, ip="192.168.1.100", device="laptop", agent=BROWSER, role="analyst"):
        self.name, self.user, self.at = name, user, at
        self.start_ms = EPOCH_MS + at * 1000
        self.ip, self.device, self.agent, self.role = ip, device, agent, role
        self.steps, self.batch = [], {"keyboard": 0, "mouse": 0}

    def stream(self, kind, events, wait=2.0, batch=None):
        self.batch[kind] = batch or self.batch[kind] + 1
        self._post(f"/stream/{kind}", {
            "session_id": self.name, "user_id": self.user,
            "batch_id": self.batch[kind], "events": _shift(events, self.at),
        }, wait)
        return self

    def evaluate(self, wait=1.0, eval_id=None, resource="account_123"):
        body = {
            "session_id": self.name,
            "request_context": {"ip_address": self.ip, "user_agent": self.agent, "endpoint": "/api/transfer",
                                "method": "POST", "user_id": self.user},
            "business_context": {"service": "banking", "action_type": "transfer", "resource_target": resource,
                                 "transaction_details": {"amount": 100.0, "currency": "USD"}},
            "role": self.role, "mfa_status": "verified", "session_start_time": self.start_ms, "eval_id": eval_id,
        }
        if self.device is not None:
            body["client_fingerprint"] = {"device_id": self.device}
        self._post("/evaluate", body, wait)
        return self

    def wait(self, seconds):
        self.at += seconds
        return self

    def _post(self, path, body, wait):
        self.steps.append({"at": self.at, "path": path, "body": body})
        self.at += wait


def _typing(rng, keys, dwell, flight, spread):
    """Generated typing. With spread 0 it is a bot with perfect timing."""
    events, t = [], 0.0
    for i in range(keys):
        key = chr(97 + i % 26)
        events.append({"key": key, "event_type": "DOWN", "timestamp": t})
        t += max(1.0, rng.gauss(dwell, spread))
        events.append({"key": key, "event_type": "UP", "timestamp": t})
        t += max(1.0, rng.gauss(flight, spread))
    return events


def _line(points, step_ms, step_px, click=True):
    events = [{"x": 100 + i * step_px, "y": 100 + i * step_px, "event_type": "MOVE", "timestamp": i * step_ms}
              for i in range(points)]
    if click:
        events.append({**events[-1], "event_type": "CLICK", "timestamp": points * step_ms})
    return events


def _edge(rng, length=600):
    """The cursor pushed down along the left edge of the screen by a hand: uneven steps, but x is always 0."""
    events, y, at = [], 0, 0
    while y < length:
        y, at = y + max(3, round(rng.gauss(18, 9))), at + rng.choice((15, 16, 17, 18, 24))
        events.append({"x": 0, "y": y, "event_type": "MOVE", "timestamp": at})
    return [*events, {**events[-1], "event_type": "CLICK", "timestamp": at + 120}]


def _corner(rng):
    """Out of the corner of the screen in a bow and back into it. The corner holds the cursor, so it ends on the pixel it began on."""
    path = [(0, 0), (12, 4), (30, 11), (55, 22), (84, 40), (118, 66), (150, 98), (171, 130), (180, 158), (172, 170), (150, 166), (120, 148),
            (88, 121), (60, 92), (36, 63), (18, 38), (6, 16), (0, 0)]
    events, at = [], 0
    for x, y in path:
        at += rng.choice((15, 16, 17, 18, 24))
        events.append({"x": x, "y": y, "event_type": "MOVE", "timestamp": at})
    return [*events, {**events[-1], "event_type": "CLICK", "timestamp": at + 120}]


def _jump(moves):
    """Ordinary movement, then 1,900 pixels in 5 ms."""
    start = [m for m in moves if m["event_type"] == "MOVE"][:12]
    return [*start, {**start[-1], "x": start[-1]["x"] + 1900, "timestamp": start[-1]["timestamp"] + 5}]


def all_sessions():
    """Every session, in the order it is sent. Sessions of one user build on each other."""
    rng = random.Random(7)
    keys, moves = _keys(), _moves()
    key_batches, move_batches = _batches(keys, 50), _batches(moves, 250)
    sessions, at = [], 0.0

    def add(session):
        nonlocal at
        sessions.append(session)
        at = session.at + 60
        return session

    # One person who comes back: the whole recording, three times.
    for visit in range(3):
        s = Session(f"person-{visit}", "person", at)
        for i, batch in enumerate(_batches(keys, 64)):
            s.stream("keyboard", batch)
            s.stream("mouse", move_batches[(visit * 13 + i) % len(move_batches)])
            if i % 2:
                s.evaluate(eval_id=f"eval-{visit}-{i}")
        add(s)

    # An account whose models are trained before the first session (see run_engine.py): its owner, then a bot.
    s = Session("owner", TRAINED_USER, at)
    for batch in key_batches[:12]:
        s.stream("keyboard", batch).evaluate()
    add(s)
    for name, dwell, flight, spread in (("steady", 50, 50, 0), ("slow", 300, 400, 40), ("close", 115, 90, 30)):
        s = Session(f"other-typist-{name}", TRAINED_USER, at + 400)
        for _ in range(5):
            s.stream("keyboard", _typing(rng, 60, dwell, flight, spread)).evaluate()
        add(s)

    # The rest of the mouse recording, without typing.
    s = Session("mouse-only", "mouse_person", at)
    for batch in move_batches[:20]:
        s.stream("mouse", batch).evaluate()
    add(s)

    # A trained account taken over by a bot, then from a new device, then from another country.
    s = Session("takeover-bot", "person", at)
    for _ in range(9):  # long enough for scores on both sides of the 0.50 limit
        s.stream("keyboard", _typing(rng, 60, 50, 50, 0)).evaluate()
    add(s)
    add(Session("new-device", "person", at + 400, device="stranger").stream("keyboard", key_batches[0]).evaluate())
    for place, ip in (("london", LONDON), ("milton", MILTON), ("london-again", LONDON)):
        s = Session(f"travel-{place}", "traveller", at, ip=ip)
        for batch in key_batches[:4]:
            s.stream("keyboard", batch).evaluate()
        add(s)

    # Generated typing, from perfect timing to nearly human.
    for n, (dwell, flight, spread) in enumerate(
        [(100, 50, 0), (50, 50, 0), (5, 5, 0), (90, 120, 5), (90, 120, 15), (90, 120, 30), (110, 160, 45), (80, 200, 70)]
    ):
        s = Session(f"typing-{n}", f"typist_{n}", at, device=f"device-{n}")
        for _ in range(8):
            s.stream("keyboard", _typing(rng, 40, dwell, flight, spread)).evaluate()
        add(s)

    # Mouse bots: a jump to the target, a perfect line, impossible speed. Then the ban, and after the ban.
    for name, line in (("jump", _line(1, 10, 5)), ("line", _line(60, 10, 10)), ("speed", _line(30, 8, 400))):
        s = Session(f"mouse-{name}", f"mouse_{name}", at)
        for _ in range(4):
            s.stream("mouse", line).evaluate()
        s.wait(301).evaluate().evaluate()
        add(s)

    # Odd requests.
    add(Session("nothing-streamed", "quiet", at).evaluate().evaluate())
    add(Session("no-device", "nodevice", at, device=None).stream("keyboard", key_batches[0]).evaluate())
    add(Session("empty-device", "emptydevice", at, device="").stream("keyboard", keys[:150]).evaluate().evaluate())
    add(Session("script", "script", at, agent="curl/7.68.0").stream("mouse", moves[:50]).evaluate())
    add(Session("policy", "intern", at, role="intern").stream("mouse", moves[:50]).evaluate(resource="prod-db"))
    add(Session("odd-id", "o'brien \"%s\" ключ", at).stream("keyboard", keys[:150]).evaluate())
    add(Session("same-eval", "repeat", at).stream("keyboard", keys[:150])
        .evaluate(eval_id="eval-same").evaluate(eval_id="eval-same"))
    add(Session("old-batch", "replayer", at).stream("mouse", moves[:50]).stream("mouse", moves[:50], batch=1)
        .stream("keyboard", keys[:50]).stream("keyboard", keys[:50], batch=1).evaluate())
    add(Session("batch-gap", "gapper", at).stream("keyboard", keys[:100]).stream("keyboard", keys[100:200], batch=20)
        .stream("mouse", moves[:50], batch=15).evaluate())
    s = Session("too-fast", "hurry", at)
    for _ in range(22):
        s.stream("mouse", moves[:5], wait=0)
    for _ in range(12):
        s.evaluate(wait=0)
    add(s)

    # What a person does by chance (issue 42), and the first of it on an unknown device. Last, so that nothing above moves.
    for name, user in (("edge", "edge_person"), ("edge-stranger", "edge_stranger")):
        s = Session(name, user, at)
        for _ in range(4):
            s.stream("mouse", _edge(rng)).evaluate()
        add(s)
    s = Session("jump-and-clicks", "jump_person", at).stream("mouse", _jump(moves))
    for _ in range(4):
        s.stream("mouse", _line(1, 10, 5)).stream("mouse", _line(1, 10, 5)).evaluate()
    add(s)
    for name, user in (("corner", "corner_person"), ("corner-stranger", "corner_stranger")):
        s = Session(name, user, at)
        for _ in range(4):
            s.stream("mouse", _corner(rng)).evaluate()
        add(s)

    return {s.name: s.steps for s in sessions}
