"""
A full proof ends the strikes from before it. Sent again, it is the same proof, so strikes that came after its first try stay (issue 68).

Everything goes through the real API, Redis and Postgres. A strike is made by leaving out batch numbers: half a strike each time.
"""

import json
import time
from concurrent.futures import ThreadPoolExecutor

import pytest

from main import state
from tests.test_bad_input import empty_redis, moves, new_id  # noqa: F401 (empty_redis runs by itself)
from tests.test_lifts import FAILS_EARLY, blocked_and_lifted, lift, proof_of  # noqa: F401 (lift is a fixture)
from tests.test_part_down import HOW, PARTS, forget_failures, no_rate_limit, nobody_waits, one_after_another  # noqa: F401 (two run by themselves)
from tests.v1.helpers import ANNA, Visit, at, pointer_of
from tests.v1.test_full_allow import lose_answers

pytestmark = [pytest.mark.usefixtures("local_stack"), pytest.mark.integration]


def skip(visit, times):
    """Half a strike for each."""
    for _ in range(times):
        assert visit.send(pointer=pointer_of(moves()), number=visit.number + 14).status_code == 204


def tell(shop, visit, report="r-1", status=204):
    assert shop.post("/v1/outcomes", proof_of(visit, report)).status_code == status


def fails(shop, visit, monkeypatch, report="r-1", kept=True):
    with monkeypatch.context() as broken:
        lose_answers(broken, kept)
        tell(shop, visit, report, 503)


def strict_because_of(shop):
    """The sessions whose strikes make Anna's laptop strict."""
    return {one for name in state.repo.client.scan_iter(f"{shop.name}:STRICT:*") for one in json.loads(state.repo.client.get(name))}


def new_visit(shop):
    return Visit(shop, ANNA).like_a_person().answer()


@pytest.fixture
def visit(shop):
    shop.known(ANNA)
    return Visit(shop, ANNA).like_a_person()


# --- The rule ---

@FAILS_EARLY
def test_a_repeated_proof_clears_only_strikes_from_before_its_first_try(shop, visit, monkeypatch, how, number):
    skip(visit, 3)
    with monkeypatch.context() as broken:
        how(broken, number)
        tell(shop, visit, status=503)
    skip(visit, 2)
    assert visit.state()["strikes"] == 2.5
    for _ in range(2):  # once more changes nothing
        tell(shop, visit)
        assert visit.state()["strikes"] == 1.0
    skip(visit, 4)
    assert visit.decision() == "block"


@FAILS_EARLY
def test_a_proof_repeated_in_time_works_as_one_that_arrived(shop, visit, monkeypatch, how, number):
    skip(visit, 5)
    with monkeypatch.context() as broken:
        how(broken, number)
        tell(shop, visit, status=503)
    tell(shop, visit)
    assert visit.state()["strikes"] == 0 and not strict_because_of(shop)
    assert visit.decision() == "allow" and new_visit(shop)["decision"] == "allow"


@pytest.mark.parametrize("how", HOW.values(), ids=HOW)
@PARTS
def test_newer_strikes_stay_wherever_the_first_report_failed(shop, part, how):
    """Each call of the first report to Redis and to Postgres fails in turn. Only one that never reached Redis can't be known (D-099)."""
    unknown = []

    def prepare():
        visit = Visit(shop, device=new_id("phone")).log_in()
        skip(visit, 1)
        return visit

    def check(visit, reply, when):
        forget_failures()
        noted = visit.notes()
        for lock in state.repo.client.scan_iter(f"*LOCK*{visit.id}*"):
            state.repo.client.delete(lock)
        skip(visit, 2)
        tell(shop, visit, visit.id[-20:])
        if visit.state()["strikes"] != 1.0:
            assert visit.state()["strikes"] == 0 and not noted and reply.status_code == 503, when
            unknown.append(when)
    one_after_another(part, how, prepare, lambda visit: shop.post("/v1/outcomes", proof_of(visit, visit.id[-20:])), check)
    assert part == "redis" or not unknown
    assert len(unknown) <= 3, unknown


@pytest.mark.parametrize("how", HOW.values(), ids=HOW)
@PARTS
def test_a_repeat_that_fails_too_clears_no_newer_strike(shop, monkeypatch, part, how):
    def prepare():
        visit = Visit(shop, device=new_id("phone")).log_in()
        skip(visit, 1)
        fails(shop, visit, monkeypatch, visit.id[-20:])
        skip(visit, 2)
        return visit

    def check(visit, reply, when):
        forget_failures()
        for lock in state.repo.client.scan_iter(f"*LOCK*{visit.id}*"):
            state.repo.client.delete(lock)
        assert visit.state()["strikes"] in (1.0, 1.5), when
        tell(shop, visit, visit.id[-20:])
        assert visit.state()["strikes"] == 1.0 and visit.id in strict_because_of(shop), when
    one_after_another(part, how, prepare, lambda visit: shop.post("/v1/outcomes", proof_of(visit, visit.id[-20:])), check)


# --- Other ways a first report can end, as in the table of D-099 ---

@pytest.mark.parametrize("limit", ["app_may_report", "app_may_prove"])
def test_newer_strikes_stay_after_the_apps_limit(shop, visit, monkeypatch, limit):
    """A stranger can cause that on purpose, with many wrong logins at once."""
    with monkeypatch.context() as full:
        full.setattr(state.repo, limit, lambda: False)
        tell(shop, visit, status=429)
    skip(visit, 2)
    tell(shop, visit)
    assert visit.state()["strikes"] == 1.0


def test_newer_strikes_stay_when_there_was_no_room_for_a_note(shop, visit, monkeypatch):
    other = Visit(shop, ANNA)
    with monkeypatch.context() as full:
        full.setattr(state.repo, "app_may_report", lambda: False)
        for n in range(30):
            tell(shop, visit, f"r-{n}", 429)
    skip(visit, 2)
    skip(other, 1)
    tell(shop, visit, "r-29")
    assert visit.state()["strikes"] == 1.0
    assert strict_because_of(shop) == {visit.id, other.id}


def test_newer_strikes_stay_after_a_report_during_a_block_that_ended_by_itself(shop, visit, monkeypatch):
    skip(visit, 6)
    assert visit.decision() == "block"
    tell(shop, visit, status=409)
    at(3700, monkeypatch)
    assert visit.decision() != "block"  # three of the five strikes have faded
    skip(visit, 2)
    assert visit.state()["strikes"] == 3.0
    tell(shop, visit)
    assert visit.state()["strikes"] == 1.0


def test_a_proof_after_a_lift_counts_only_strikes_after_the_lift(shop, visit, lift, monkeypatch):  # noqa: F811
    skip(visit, 2)
    blocked_and_lifted(shop, visit, lift)
    fails(shop, visit, monkeypatch)
    skip(visit, 1)
    tell(shop, visit)
    assert visit.state()["strikes"] == 0.5


# --- What happens in between ---

def test_the_oldest_strikes_fade_first(shop, visit, monkeypatch):
    skip(visit, 2)
    fails(shop, visit, monkeypatch)
    skip(visit, 2)
    at(10, monkeypatch)
    visit.ask()
    assert visit.state()["strikes"] == 1.5
    tell(shop, visit)
    assert visit.state()["strikes"] == 1.0
    at(10, monkeypatch)
    visit.ask()
    assert visit.state()["strikes"] == 0.5


def test_a_repeat_brings_no_strike_back_that_a_newer_proof_cleared(shop, visit, monkeypatch):
    fails(shop, visit, monkeypatch)
    skip(visit, 3)
    visit.prove()
    tell(shop, visit)
    assert visit.state()["strikes"] == 0 and not strict_because_of(shop)


@pytest.mark.parametrize("kept", [True, False], ids=["Postgres has it", "Postgres never had it"])
def test_copies_that_cross_clear_only_older_strikes(shop, visit, monkeypatch, kept):
    skip(visit, 2)
    fails(shop, visit, monkeypatch, kept=kept)
    skip(visit, 3)
    with ThreadPoolExecutor(4) as pool:
        replies = list(pool.map(lambda _: shop.post("/v1/outcomes", proof_of(visit)).status_code, range(4)))
    assert set(replies) == {204}
    assert visit.state()["strikes"] == 1.5 and strict_because_of(shop) == {visit.id}


def test_a_first_report_clears_a_strike_that_came_while_it_waited(shop, visit, monkeypatch):
    """A batch had the lock. The report is no repeat, so it works as it always did."""
    note = state.repo.note_first_try

    def note_then_a_batch(*args):
        noted = note(*args)
        skip(visit, 1)
        return noted
    monkeypatch.setattr(state.repo, "note_first_try", note_then_a_batch)
    tell(shop, visit)
    assert visit.state()["strikes"] == 0 and not strict_because_of(shop)


# --- Strikes follow the device: the same rule there ---

def test_a_repeat_ends_only_older_strictness_of_the_device(shop, visit, monkeypatch):
    before, after = Visit(shop, ANNA), Visit(shop, ANNA)
    skip(before, 2)
    fails(shop, visit, monkeypatch)
    skip(after, 2)
    assert strict_because_of(shop) == {before.id, after.id}
    tell(shop, visit)
    assert strict_because_of(shop) == {after.id}
    answer = new_visit(shop)
    assert (answer["decision"], answer["reasons"]) == ("challenge", ["blocked_before"])
    at(60, monkeypatch)  # it still ends when the strikes have faded
    assert new_visit(shop)["decision"] == "allow"


def test_an_entry_without_a_time_counts_as_older(shop, visit, monkeypatch):
    """The engine of before this issue wrote those."""
    skip(Visit(shop, ANNA), 2)
    [name] = state.repo.client.scan_iter(f"{shop.name}:STRICT:*")
    state.repo.client.set(name, json.dumps({"old": [time.time() * 1000.0 + 60_000, 0]}), keepttl=True)
    assert new_visit(shop)["decision"] == "challenge"
    fails(shop, visit, monkeypatch)
    tell(shop, visit)
    assert not strict_because_of(shop) and new_visit(shop)["decision"] == "allow"


def test_a_block_that_was_taken_back_gives_no_credit(shop, visit, monkeypatch):
    """The report came while the session had the two strikes of a BLOCK whose record then couldn't be saved. The note counts them, the session no longer does."""
    fails(shop, visit, monkeypatch)
    name = f"{shop.name}:FIRST_TRIES:{visit.id}"
    note = json.loads(state.repo.client.hget(name, "r-1"))
    state.repo.client.hset(name, "r-1", json.dumps({**note, "strikes": note["strikes"] + 2}))
    skip(visit, 1)
    tell(shop, visit)
    assert visit.state()["strikes"] == 0
