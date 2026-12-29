"""
Every record's turn comes (review of PR 80). Random queues, with attackers in them, are played on the real queue and on a simple model beside it.

The bound: when a record comes, the older ones of its lane are counted. After at most 4 times as many reviews of that lane, and 4 more, it had its own, whatever
comes later. A try that fails counts as a review. A look that only puts a record back, to wait for a code, does not. A lane has at least every 6th turn of its app, and an app every 2nd when two have records.
The oldest record of a user has a much closer one: at most 2 of each other user who waits already, and a 4th more for those that are there longest.
"""

import random
from collections import defaultdict

import pytest

from agents import reviews

LANES = {(1, False): ("BLOCK", ("x",)), (2, False): ("CHALLENGE", ("x",)), (3, False): ("ALLOW", ("x",)), (3, True): ("ALLOW", ())}


class Model:
    """What README.md, "Whose turn it is", says, with lists and numbers instead of SQL."""

    def __init__(self, some_fail):
        self.some_fail = some_fail
        self.now, self.waiting, self.bound, self.new = 0, {}, {}, []
        self.turn, self.taken, self.round = defaultdict(int), defaultdict(int), defaultdict(int)

    def add(self, event, app, lane, user):
        self.now += 1
        older = [w for w in self.waiting.values() if w["lane"] == (app, lane)]
        mine = [w for w in older if w["user"] == user]
        others = {w["user"] for w in older}
        self.waiting[event] = {"lane": (app, lane), "user": user, "came": self.now, "round": 0, "tries": 0}
        self.new.append(self.waiting[event])
        most = 4 * len(older) + 4
        if not mine and not self.some_fail:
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
        there = [e for e, w in self.waiting.items() if w["lane"] == lane]
        never_tried = [e for e in there if not self.waiting[e]["tries"]]
        if self.taken[lane] % 4 == 3 and never_tried:
            return min(never_tried, key=lambda e: self.waiting[e]["came"])
        return min(there, key=lambda e: (self.waiting[e]["round"], self.waiting[e]["came"]))

    def put_back(self, event):
        """It waits for a code: a quick look, and 20 of them would be a turn. Here none is, so that every look is a new choice."""
        done = self.waiting[event]
        if self.taken[done["lane"]] % 4 != 3:
            self.round[done["lane"]] = max(self.round[done["lane"]], done["round"])

    def reviewed(self, event, failed):
        done = self.waiting[event]
        lane = done["lane"]
        done["tries"] += 1
        if not failed or done["tries"] == 3:
            del self.waiting[event]
        self.now += 1
        if self.taken[lane] % 4 != 3:
            self.round[lane] = max(self.round[lane], done["round"])
        self.taken[lane] += 1
        self.turn[lane] = self.turn[lane[0]] = self.now
        assert self.taken[lane] <= self.bound.pop(event, float("inf"))  # its first review counts
        for other, w in self.waiting.items():
            assert w["lane"] != lane or w["tries"] or self.taken[lane] < self.bound[other], f"{other} of {w['user']} waits longer than the bound"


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


def the_provider_is_away_for_some(rng, step):
    """What the first review of the rounds found: older records that fail again and again, and two new names for each review."""
    yield from [("shop", (3, False), f"fails{step}", 0.9)] * (step < 12)
    yield from [("shop", (3, False), f"new{step}.{n}", 0.9) for n in range(2)]


def nobody(rng, step):
    return ()


@pytest.mark.parametrize("attack", [nobody, same_user_adds, others_come_back, many_of_one_and_ever_more_names, every_lane_is_flooded, the_provider_is_away_for_some])
@pytest.mark.parametrize("seed", [1, 2])
def test_the_turn_of_every_record_comes_within_the_bound(evaluate, monkeypatch, attack, seed):
    import main
    done = []
    monkeypatch.setattr(main, "MOST_PER_APP", 10_000)  # the two limits are other tests' matter
    for choice in ("CLAIM", "CLAIM_OLDEST"):
        monkeypatch.setattr(reviews, choice, getattr(reviews, choice).replace("count(*) >= 5", "count(*) >= 10000"))
    monkeypatch.setattr(main, "PAUSE_BEFORE_RETRY", 0)
    monkeypatch.setattr(main, "WAIT_FOR_CODE", main.WAIT_FOR_CODE.replace("created_at + %(look)s * interval '1 second'", "now()"))
    rng, model, looks, some_fail = random.Random(seed), Model(attack is the_provider_is_away_for_some), {}, attack is the_provider_is_away_for_some

    def review(record):
        event = record["event_id"]
        done.append(event)
        if looks.get(event):
            looks[event] -= 1
            return main.WAIT
        if some_fail and record["user_id"].startswith("fails"):
            raise RuntimeError("the provider is away")
        main.save_result(record, "RECOMMENDED", "x", "ALLOW")
    monkeypatch.setattr(main, "review", review)

    def add(app, lane, user, risk):
        decision, signs = LANES[lane]
        event = evaluate(user=user, app=app, decision=decision, signs=signs, risk=risk)
        model.add(event, app, lane, user)
        looks[event] = 2 if some_fail and rng.random() < 0.2 else 0  # some wait for a code: two looks before the review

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
        waits = looks[expected]
        assert main.review_next_record()
        assert done[-1] == expected, f"step {step}: {model.waiting[done[-1]]} came before {model.waiting[expected]}"
        if waits:
            model.put_back(expected)
        else:
            model.reviewed(expected, failed=model.waiting[expected]["user"].startswith("fails"))
    assert some_fail or len(done) == len(set(done))
    assert len(set(done)) > 50
