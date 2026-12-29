"""
Every record's turn comes (review of PR 80). Random queues, with attackers in them, are played on the real queue and on a simple model beside it.

The bound: when a record comes, the older ones of its lane are counted. After at most 4 times as many reviews of that lane, and 4 more, it had its own, whatever
comes later. A lane has at least every 6th turn of its app, and an app every 2nd when two have records.
The oldest record of a user has a much closer one: at most 2 of each other user who waits already, and a 4th more for those that are there longest.
"""

import random
from collections import defaultdict

import pytest

from agents import reviews

LANES = {(1, False): ("BLOCK", ("x",)), (2, False): ("CHALLENGE", ("x",)), (3, False): ("ALLOW", ("x",)), (3, True): ("ALLOW", ())}


class Model:
    """What README.md, "Whose turn it is", says, with lists and numbers instead of SQL."""

    def __init__(self):
        self.now, self.waiting, self.bound, self.new = 0, {}, {}, []
        self.turn, self.taken, self.round = defaultdict(int), defaultdict(int), defaultdict(int)

    def add(self, event, app, lane, user):
        self.now += 1
        older = [w for w in self.waiting.values() if w["lane"] == (app, lane)]
        mine = [w for w in older if w["user"] == user]
        others = {w["user"] for w in older}
        self.waiting[event] = {"lane": (app, lane), "user": user, "came": self.now, "round": 0}
        self.new.append(self.waiting[event])
        most = 4 * len(older) + 4
        if not mine:
            most = min(most, (2 * len(others) + 1) * 4 // 3 + 2)
        self.bound[event] = self.taken[app, lane] + most

    def place_new_ones(self):
        placed = [w for w in self.waiting.values() if w["round"]]
        on = {lane: max(self.round[lane], min([w["round"] for w in placed if w["lane"] == lane], default=0)) for lane in {w["lane"] for w in self.new}}
        for new in self.new:
            mine = [w["round"] for w in self.waiting.values() if (w["lane"], w["user"]) == (new["lane"], new["user"])]
            new["round"] = max(on[new["lane"]], *mine) + 1
        self.new = []

    def next(self):
        self.place_new_ones()

        def place(lane):
            block = lane[1] == (1, False) and self.turn[lane] < self.turn[lane[0]]
            return self.turn[lane[0]], lane[0], not block, self.turn[lane], lane[1]
        lane = min({w["lane"] for w in self.waiting.values()}, key=place)
        oldest = self.taken[lane] % 4 == 3
        return min((e for e, w in self.waiting.items() if w["lane"] == lane), key=lambda e: (0 if oldest else self.waiting[e]["round"], self.waiting[e]["came"]))

    def reviewed(self, event):
        done = self.waiting.pop(event)
        lane = done["lane"]
        self.now += 1
        if self.taken[lane] % 4 != 3:
            self.round[lane] = max(self.round[lane], done["round"])
        self.taken[lane] += 1
        self.turn[lane] = self.turn[lane[0]] = self.now
        assert self.taken[lane] <= self.bound.pop(event)
        for other, w in self.waiting.items():
            assert w["lane"] != lane or self.taken[lane] < self.bound[other], f"{other} of {w['user']} waits longer than the bound"


def same_user_adds(rng, step):
    """The thief's withdrawal is followed by ever more of their own small actions."""
    yield from [("shop", (3, False), "thief", 0.3)] * 2


def others_come_back(rng, step):
    """15 names who had a review send a new block each time, and there are always new names too."""
    yield "shop", (1, False), f"again{step % 15}", 1.0
    yield "shop", (1, False), f"new{step}", 1.0


def many_of_one_and_ever_more_names(rng, step):
    """The user's own records before it make a record wait for several rounds, and each round gets longer."""
    if step == 5:
        yield from [("shop", (3, False), "thief", 0.3)] * 6
    yield from [("shop", (3, False), f"new{step}.{n}", 1.0) for n in range(4)]


def every_lane_is_flooded(rng, step):
    for lane in LANES:
        yield "shop", lane, f"new{step}", 0.9
        yield "bank", lane, "one name", 0.9


def nobody(rng, step):
    return ()


@pytest.mark.parametrize("attack", [nobody, same_user_adds, others_come_back, many_of_one_and_ever_more_names, every_lane_is_flooded])
@pytest.mark.parametrize("seed", [1, 2])
def test_the_turn_of_every_record_comes_within_the_bound(evaluate, monkeypatch, attack, seed):
    import main
    done = []
    monkeypatch.setattr(main, "MOST_PER_APP", 10_000)  # the two limits are other tests' matter
    for choice in ("CLAIM", "CLAIM_OLDEST"):
        monkeypatch.setattr(reviews, choice, getattr(reviews, choice).replace("count(*) >= 5", "count(*) >= 10000"))
    monkeypatch.setattr(main, "review", lambda record: (done.append(record["event_id"]), main.save_result(record, "RECOMMENDED", "x", "ALLOW"))[0])
    rng, model = random.Random(seed), Model()

    def add(app, lane, user, risk):
        decision, signs = LANES[lane]
        model.add(evaluate(user=user, app=app, decision=decision, signs=signs, risk=risk), app, lane, user)

    for _ in range(12):
        add(rng.choice(["shop", "bank"]), rng.choice(list(LANES)), rng.choice("abcd"), rng.random())
    for step in range(120):
        if rng.random() < 0.6:
            add(rng.choice(["shop", "bank"]), rng.choice(list(LANES)), rng.choice("abcdefgh"), rng.random())
        for one in attack(rng, step):
            add(*one)
        if not model.waiting:
            continue
        expected = model.next()
        assert main.review_next_record()
        assert done[-1] == expected, f"step {step}: {model.waiting[done[-1]]} came before {model.waiting[expected]}"
        model.reviewed(done[-1])
    assert len(done) == len(set(done)) > 60
