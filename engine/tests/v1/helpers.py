"""An app that is connected through /v1, for the tests in this folder. Everything goes through the real API, Redis and Postgres."""

import hashlib
import json
import secrets
import time

from main import state
from persistence.session_repository import SessionState
from tests.test_bad_input import moves, typing
from tests.test_blocks import line

ANNA, BOB = "u-anna", "u-bob"
BROWSER = "Mozilla/5.0 (X11; Linux x86_64; rv:140.0) Gecko/20100101 Firefox/140.0"


def action(strictness="normal", without_answer="hold", proofs=("code", "passkey")):
    return {"strictness": strictness, "without_answer": without_answer, "proofs": list(proofs)}


SETTINGS = {"actions": {"login": action(), "withdraw": action(), "strict one": action("strict"), "relaxed one": action("relaxed")}}


def read_keys_again():
    state.keys._read_at = float("-inf")


def keys_of(events, first=1, kind="letter"):
    """Key events of the old form as presses: each with its number, kind and two times."""
    presses, open_ones, number = [], {}, first
    for event in events:
        if event["event_type"] == "DOWN":
            open_ones[event["key"]] = {"press": number, "kind": kind, "down": event["timestamp"]}
            presses.append(open_ones[event["key"]])
            number += 1
        else:
            open_ones.pop(event["key"])["up"] = event["timestamp"]
    return presses


def pointer_of(events):
    return [{"kind": e["event_type"].lower(), "x": e["x"], "y": e["y"], "at": e["timestamp"]} for e in events]


class Shop:
    """The app's server."""

    def __init__(self, http, owner, settings=SETTINGS):
        self.http, self.owner, self.name = http, owner, f"shop-{secrets.token_hex(4)}"
        owner.execute("SELECT engine.add_app(%s)", (self.name,))
        owner.execute("SELECT engine.set_limits(%s, 100000, 100000, 100000)", (self.name,))
        self.key, self.test_key = self.new_key("add_key"), self.new_key("add_test_key")
        if settings:
            self.use(settings)
        read_keys_again()

    def new_key(self, function):
        key = f"test-{secrets.token_urlsafe(32)}"
        self.owner.execute(f"SELECT engine.{function}(%s, %s)", (self.name, hashlib.sha256(key.encode()).digest()))
        return key

    def use(self, settings):
        [number] = self.owner.execute("SELECT engine.add_settings(%s, %s::jsonb)", (self.name, json.dumps(settings))).fetchone()
        read_keys_again()
        return number

    def post(self, path, body=None, key=None, **more):
        more.setdefault("headers", {"Authorization": f"Bearer {key or self.key}", "Content-Type": "application/json"})
        return self.http.post(path, **({"json": body} if body is not None else {}), **more)

    def records(self):
        return [r for (r,) in self.owner.execute("SELECT payload FROM engine.audit_logs WHERE app = %s ORDER BY id", (self.name,))]

    def rows(self, table, columns="*"):
        return self.owner.execute(f"SELECT {columns} FROM engine.{table} WHERE app = %s", (self.name,)).fetchall()

    def known(self, user, device="laptop"):
        """The user proved this device on an earlier day."""
        self.owner.execute("INSERT INTO engine.user_context (app, user_id, proven_devices) VALUES (%s, %s, ARRAY[%s])", (self.name, user, device))


class Visit:
    """One browser at the app: its session, and everything the app sends for it."""

    def __init__(self, shop, user=None, device="laptop"):
        self.shop, self.user, self.device, self.number, self.press = shop, user, device, 0, 1
        reply = shop.post("/v1/sessions", {k: v for k, v in {"device": device, "user": user}.items() if v is not None})
        assert reply.status_code == 201, reply.text
        self.id = reply.json()["session"]

    def batch(self, keys=(), pointer=(), number=None, **more):
        self.number = number or self.number + 1
        body = {"number": self.number, "keys": list(keys), "pointer": list(pointer), **more}
        return body if self.user is None or "user" in more else {**body, "user": self.user}

    def send(self, keys=(), pointer=(), **more):
        return self.send_again(self.batch(keys, pointer, **more))

    def send_again(self, body):
        return self.shop.post(f"/v1/sessions/{self.id}/behaviour", body)

    def like_a_person(self, seed=1, presses=145):
        keys = keys_of(typing(presses, seed=seed), self.press)
        self.press += len(keys)
        reply = self.send(keys, pointer_of(moves()))
        assert reply.status_code == 204, reply.text
        return self

    def like_a_robot(self):
        assert self.send(pointer=pointer_of(line())).status_code == 204
        return self

    def question(self, action="withdraw", user=ANNA, **more):
        body = {"session": self.id, "question": secrets.token_hex(6), "action": action, "user": user, "role": "customer",
                "client": {"device": self.device, "address": "192.168.1.100", "browser": BROWSER}, **more}
        if self.device is None:
            body["client"].pop("device", None)
        return body

    def ask(self, *action, **more):
        return self.shop.post("/v1/decisions", self.question(*action, **more))

    def answer(self, *action, **more):
        reply = self.ask(*action, **more)
        assert reply.status_code == 200, reply.text
        return reply.json()

    def decision(self, *action, **more):
        return self.answer(*action, **more)["decision"]

    def report(self, outcome, user=ANNA, **more):
        body = {"report": secrets.token_hex(6), "outcome": outcome, "session": self.id, "user": user, **more}
        return self.shop.post("/v1/outcomes", body)

    def prove(self, user=ANNA, proof="code"):
        reply = self.report("proof_passed", user, proof=proof)
        assert reply.status_code == 204, reply.text
        return self

    def log_in(self, user=ANNA):
        reply = self.report("login_worked", user)
        assert reply.status_code == 204, reply.text
        self.user = user
        return self

    def state(self):
        """Every field. A session without a user is stored without those that are as in a new one (issue 70)."""
        return SessionState.from_dict(json.loads(state.repo.client.get(f"{self.shop.name}:SESSION:{self.id}"))).to_dict()

    def notes(self):
        """The reports of this session that came and are not settled."""
        return state.repo.client.hgetall(f"{self.shop.name}:FIRST_TRIES:{self.id}")


def word(reply):
    """The error's fixed word, after a look at its form."""
    error = reply.json()["error"]
    assert set(error) - {"where"} == {"word", "says", "more"}, error
    assert error["more"].endswith(f"docs/api/errors.md#{error['word']}")
    return reply.status_code, error["word"]


def at(seconds, monkeypatch):
    """The engine's clock, moved ahead."""
    real = time.time
    monkeypatch.setattr(time, "time", lambda: real() + seconds)
