"""How often are people asked for a code, in the order of the guide: work, ask, and prove when asked? Run by hand, from engine/:

    PYTHONHASHSEED=0 .venv/bin/python tests/replay/visits.py owner <events per batch> <events per question> | others <keys per session> | jump | honest

owner    a new account, the recorded person types the same text in 6 visits, the first part of it before the first proof
others   8 made-up typists at that owner's device, 8 sessions each, one question at the end of a session
jump     an hour of ordinary mouse use on a known device with a question every 2 minutes, and jumps of the cursor
honest   what a person can do with a mouse, a keyboard or a touch screen that may end in a BLOCK, on a known device

Storage is in memory and the clock is fixed. One recording and made-up people: examples, no rates.
"""

import contextlib
import io
import json
import logging
import math
import random
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[2]), str(Path(__file__).parent)]
import run_engine  # noqa: E402
import sessions  # noqa: E402

tables = {}


class Visit:
    """One session. The clock moves with what is sent."""

    def __init__(self, client, user, device="laptop"):
        self.client, self.user, self.device, self.batches, self.codes = client, user, device, {"keyboard": 0, "mouse": 0}, 0
        self.id = self.post("/sessions", {"user_id": user, "device_id": device}).json()["session_id"]

    def post(self, path, body):
        with contextlib.redirect_stdout(io.StringIO()):
            return self.client.post(path, json=body)

    def send(self, kind, events):
        """Sent at the moment of its last event, as a browser does."""
        start = run_engine.Clock.now
        run_engine.Clock.now += (events[-1]["timestamp"] - events[0]["timestamp"]) / 1000
        self.batches[kind] += 1
        events = [{**e, "timestamp": start * 1000 + e["timestamp"] - events[0]["timestamp"]} for e in events]
        reply = self.post(f"/stream/{kind}", {"session_id": self.id, "user_id": self.user, "batch_id": self.batches[kind], "events": events})
        assert reply.status_code == 204, reply.text

    def ask(self):
        reply = self.post("/evaluate", sessions.Session(self.id, self.user, 0, device=self.device).evaluate().steps[0]["body"])
        assert reply.status_code == 200, reply.text
        return reply.json()

    def prove(self):
        assert self.post(f"/sessions/{self.id}/proof", {"user_id": self.user}).status_code == 204

    def ask_and_prove(self):
        """The first answer, as "A0.00". After a CHALLENGE the user types the code, and the app asks again."""
        first = self.ask()
        if first["decision"] == "CHALLENGE":
            self.codes += 1
            self.prove()
            assert self.ask()["decision"] == "ALLOW"
        return f"{first['decision'][0]}{first['risk']:.2f}"


def learned(user):
    return next((r["feature_window_count"] for r in tables.get("user_behavior_models", []) if r["user_id"] == user), 0)


def owner_visits(client, count, size=64, every=128, show=True):
    for visit in range(1, count + 1):
        person, seen = Visit(client, "person"), []
        for part in sessions._batches(sessions.keyboard_recording(), every):
            for batch in sessions._batches(part, min(size, every)):
                person.send("keyboard", batch)
            seen.append(person.ask_and_prove())
        if show:
            print(f"  visit {visit}: {' '.join(seen)} | codes: {person.codes} | windows learned: {learned('person')}")
        run_engine.Clock.now += 90_000


def owner(client, size, every):
    print(f"A new account, {size} events per batch, a question every {every} events:")
    owner_visits(client, 6, int(size), int(every))


def others(client, keys):
    owner_visits(client, 2, show=False)
    kept = json.dumps(tables["user_behavior_models"], default=str)
    typists = [(50, 50, 0), (70, 120, 20), (110, 200, 40), (130, 160, 30), (160, 220, 45), (190, 300, 60), (90, 260, 50), (150, 90, 25)]
    print(f"At the owner's known device, a model of {learned('person')} windows, 8 typists with 8 sessions each:")
    allowed, taught = 0, 0
    for number, style in enumerate(typists):
        tables["user_behavior_models"][:] = json.loads(kept)  # each typist meets the owner's model as it was
        before = learned("person")
        for session in range(8):
            visit = Visit(client, "person")
            for batch in sessions._batches(sessions._typing(random.Random(100 * number + session), int(keys), *style), 200):
                visit.send("keyboard", batch)
            allowed += visit.ask()["decision"] == "ALLOW"
            run_engine.Clock.now += 60
        taught += learned("person") > before
    print(f"  {keys} keys per session: {allowed} of 64 ALLOW | typists who taught the model something: {taught} of 8")


def curve(rng, points=40):
    x, y, bend = rng.uniform(300, 900), rng.uniform(300, 700), rng.uniform(0.02, 0.09)
    at, events = 0.0, []
    for i in range(points):
        speed = 2 + 9 * math.sin(math.pi * i / points)
        x, y, at = x + speed * math.cos(bend * i) + rng.gauss(0, 0.7), y + speed * math.sin(bend * i) + rng.gauss(0, 0.7), at + rng.uniform(14, 22)
        events.append({"x": round(x), "y": round(y), "event_type": "MOVE", "timestamp": at})
    return [*events, {**events[-1], "event_type": "CLICK", "timestamp": at + rng.uniform(60, 200)}]


def jump(client):
    print("An hour with a question every 2 minutes, on a known device:")
    for name, minutes in (("no jump", ()), ("one jump in the first minute", (0,)), ("a jump every 10 minutes", range(0, 60, 10)),
                          ("a jump every 2 minutes", range(0, 60, 2))):
        rng, user = random.Random(5), name.replace(" ", "_")
        Visit(client, user).prove()
        run_engine.Clock.now += 3600
        person, seen = Visit(client, user), ""
        for minute in range(0, 60, 2):
            person.send("mouse", curve(rng))
            if minute in minutes:
                near = curve(rng, 12)
                person.send("mouse", [*near[:-1], {"x": near[0]["x"] + 1900, "y": near[0]["y"], "event_type": "MOVE", "timestamp": near[-2]["timestamp"] + 5}])
            seen += person.ask_and_prove()[0]
            run_engine.Clock.now += 118
        print(f"  {name}: {person.codes} codes | {seen}")


def honest(client):
    """Enter presses or taps (clicks without movement) with one jump of the cursor, and the cursor pushed along the edge of the screen."""
    def ask(name, *batches):
        Visit(client, name).prove()
        run_engine.Clock.now += 3600
        person = Visit(client, name)
        for events in batches:
            person.send("mouse", events)
        return person.ask_and_prove()[0]

    print("On a known device, one question. A, C, B: ALLOW, CHALLENGE, BLOCK")
    for count in range(1, 6):
        rng = random.Random(count)
        near = curve(rng, 12)
        jumps = [*near[:-1], {"x": near[0]["x"] + 1900, "y": near[0]["y"], "event_type": "MOVE", "timestamp": near[-2]["timestamp"] + 5}]
        presses = [{"x": 200, "y": 200, "event_type": "CLICK", "timestamp": n * 400} for n in range(count)]
        print(f"  {count} clicks without movement: alone {ask(f'presses{count}', presses)}, with one jump {ask(f'both{count}', presses, jumps)}")
    for length in (250, 350, 600, 1000):
        for wobble in (0, 1):
            got = ""
            for seed in range(5):
                rng, y, at, line = random.Random(seed), 0.0, 0, []
                while y < length:
                    y, at = y + max(3, rng.gauss(18, 9)), at + rng.choice((15, 16, 17, 18, 24))
                    line.append({"x": max(0, round(rng.gauss(0, wobble))), "y": round(y), "event_type": "MOVE", "timestamp": at})
                got += ask(f"edge{length}_{wobble}_{seed}", [*line, {**line[-1], "event_type": "CLICK", "timestamp": at + 120}])
            print(f"  {length} px down, uneven steps, {'x moves by about a pixel' if wobble else 'x always 0, the edge of the screen'}: {got}")


if __name__ == "__main__":
    run_engine.install_fakes("fake", tables)
    run_engine.use_fake_database("fake", tables)
    import main as engine
    from fastapi.testclient import TestClient

    logging.disable(logging.CRITICAL)
    with TestClient(engine.app, raise_server_exceptions=False, headers=run_engine.KEY) as http:
        {"owner": owner, "others": others, "jump": jump, "honest": honest}[sys.argv[1]](http, *sys.argv[2:])
