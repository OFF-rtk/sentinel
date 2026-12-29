"""
Sessions before a login can't fill Redis (issue 70): each app has a share for them. Who has a user, a strike or an open report never pays for it.
A blocked one without a user pays first (issue 78): its block is in Postgres and goes on without it.
"""

import json
import time

import pytest

from main import state
from persistence.apps import App, serving
from persistence.before_login import count_again
from persistence.connection import KINDS, name_of
from persistence.session_repository import SessionState
from tests.test_bad_input import moves, typing
from tests.test_part_down import failing
from tests.v1.helpers import ANNA, BOB, Shop, Visit, at, keys_of, pointer_of, word

pytestmark = [pytest.mark.usefixtures("local_stack"), pytest.mark.integration]
KB = 1024


@pytest.fixture
def share(monkeypatch):
    """Sets how many bytes each app has for sessions before a login."""
    return lambda size: monkeypatch.setattr(type(state.repo), "share_before_login", lambda self: size, raising=False)


def there(*visits):
    return [bool(state.repo.client.exists(f"{v.shop.name}:SESSION:{v.id}")) for v in visits]


def really_used(shop):
    """What Redis itself says that all of this app's names take. Counters end by themselves after 2 seconds."""
    client = state.repo.client
    return sum(client.memory_usage(k, samples=0) or 0 for k in client.scan_iter(f"{shop.name}:*") if "_RATE:" not in k)


def counted(shop):
    return int(state.repo.client.hget(f"{shop.name}:OPEN_SIZES", "") or 0)


def busy(shop, **more):
    """A visitor with much behaviour that waits: 300 moves without a click."""
    visit = Visit(shop, **more)
    assert visit.send(keys_of(typing(60)), pointer_of(moves(300))).status_code == 204
    return visit


def quiet(visit, seconds):
    """This visit was not used for so long: Redis and the engine's list say so."""
    client, name = state.repo.client, visit.shop.name
    left = 1800 - seconds
    for kind in ("SESSION", "KEYBOARD_STATE", "MOUSE_STATE"):
        client.expire(f"{name}:{kind}:{visit.id}", left)
    client.zincrby(f"{name}:OPEN_ENDS", -seconds * 1000, visit.id)  # its kind of session stays


def earlier(visit, seconds, without=()):
    """As if everything in this session had happened so many seconds ago. without: fields that an older engine didn't write."""
    now = {k: v - seconds * 1000 if k in ("started_ts", "first_strike_ts", "last_strike_decay_ts") else v for k, v in visit.state().items() if k not in without}
    state.repo.client.set(f"{visit.shop.name}:SESSION:{visit.id}", json.dumps(now), keepttl=True)


# --- The share ------------------------------------------------------------------------------

def test_a_flood_stays_within_the_share_of_the_app(shop, share):
    share(100 * KB)
    flood = [busy(shop) for _ in range(60)]
    assert there(flood[-1]) == [True] and there(flood[0]) == [False]
    assert counted(shop) <= 100 * KB
    assert really_used(shop) <= 110 * KB  # what is counted is what is used


def test_unused_sessions_count_too(shop, share):
    share(30 * KB)
    flood = [Visit(shop) for _ in range(100)]
    assert there(flood[-1]) == [True] and there(flood[0]) == [False]
    assert really_used(shop) <= 33 * KB


def test_who_was_quiet_longest_ends_first_and_can_start_again(shop, share):
    first, second = busy(shop), busy(shop)
    quiet(first, 60)
    quiet(second, 30)
    first.like_a_person()  # used again
    share(counted(shop))
    third = busy(shop)
    assert there(first, second, third) == [True, False, True]
    assert word(second.send(pointer=pointer_of(moves()))) == (404, "no_session")
    again = Visit(shop).like_a_person()
    assert again.prove().decision("login") == "allow"
    again.log_in()


def test_a_session_in_use_does_not_end(shop, share):
    """Its request would be answered with 404 in the middle of its work."""
    in_use, other = busy(shop), busy(shop)
    quiet(in_use, 60)
    share(counted(shop))
    with serving(App(shop.name)), state.repo.locked(in_use.id):
        busy(shop)
        assert there(in_use, other) == [True, False]


def test_what_ended_by_itself_is_not_counted_any_more(shop, share):
    visits = [busy(shop) for _ in range(5)]
    before = counted(shop)
    for visit in visits[:4]:
        state.repo.client.delete(*state.repo.client.keys(f"{shop.name}:*:{visit.id}*"))
        state.repo.client.zadd(f"{shop.name}:OPEN_ENDS", {visit.id: 1})
    Visit(shop)
    assert counted(shop) < before / 2
    assert there(visits[4]) == [True]


def test_answers_before_a_login_count_and_go_first(shop, share):
    visit = busy(shop)
    before = counted(shop)
    asked = [visit.question("login") for _ in range(20)]
    answers = [shop.post("/v1/decisions", q).json() for q in asked]
    assert counted(shop) > before + 20 * 300
    assert shop.post("/v1/decisions", asked[0]).json() == answers[0]
    share(before + 2 * KB)
    Visit(shop)
    assert there(visit) == [True] and counted(shop) <= before + 2 * KB
    assert shop.post("/v1/decisions", asked[0]).json()["decision"] == "challenge"  # judged again


# --- Who never ends to make room --------------------------------------------------------------

def test_a_user_is_not_counted_and_never_ends(shop, share):
    mine, later = busy(shop, user=ANNA), busy(shop)
    later.log_in()
    assert counted(shop) == 0
    share(30 * KB)
    for _ in range(20):
        busy(shop)
    assert there(mine, later) == [True, True]
    assert mine.send(pointer=pointer_of(moves()), number=2).status_code == 204
    assert mine.ask().status_code == 200


def test_a_login_that_is_taken_back_counts_again(shop):
    visit = busy(shop)
    before = counted(shop)
    with failing("postgres", at=1, only=lambda query: "INSERT INTO engine.outcomes" in query[0]):
        assert visit.report("login_worked").status_code == 503
    assert visit.state()["open"] and abs(counted(shop) - before) < 2 * KB


def without_answers(shop):
    """As if the kept answers of logins had ended by themselves. They would make room first."""
    client = state.repo.client
    client.delete(*client.keys(f"{shop.name}:EVAL_DEDUP:*"))
    with serving(App(shop.name)):
        for name in client.zrange(f"{shop.name}:OPEN_ENDS", 0, -1):
            if ":" in name:
                count_again(client, state.repo._keys_of("*"), name)


def flood(shop):
    for _ in range(25):
        reply = shop.post("/v1/sessions", {"device": "x"})
        if reply.status_code == 201:
            shop.post(f"/v1/sessions/{reply.json()['session']}/behaviour", {"number": 1, "keys": [], "pointer": pointer_of(moves(300))})


def test_a_strike_and_an_open_report_stay(shop, share):
    struck, noted, plain = busy(shop), busy(shop), busy(shop)
    assert struck.send(number=14).status_code == 204
    state.repo.client.hset(f"{shop.name}:FIRST_TRIES:{noted.id}", "r-1", json.dumps({"at": 1.0, "lift": 0, "taken_back": False}))
    assert noted.send(pointer=pointer_of(moves())).status_code == 204
    share(40 * KB)
    flood(shop)
    assert there(struck, noted, plain) == [True, True, False]
    assert state.repo.client.exists(f"{shop.name}:FIRST_TRIES:{noted.id}")


def test_a_report_that_fails_keeps_its_session(shop, share):
    """The note is written before anything else, so it has to hold the session by itself."""
    visit = busy(shop)
    with serving(App(shop.name)):
        state.repo.note_first_try(visit.id, "r-1", {"at": 1.0, "lift": 0})
    share(30 * KB)
    flood(shop)
    assert there(visit) == [True]
    with serving(App(shop.name)):
        state.repo.forget_first_try(visit.id, "r-1")
    flood(shop)
    assert there(visit) == [False]


def test_a_strike_holds_as_long_as_it_counts(shop, share):
    """Half a strike fades in 10 seconds. Else a stranger could hold the share with cheap strikes."""
    struck = busy(shop)
    assert struck.send(number=14).status_code == 204  # half a strike
    client, held = state.repo.client, f"{shop.name}:OPEN_HELD"
    until = client.zscore(held, struck.id)
    assert until == pytest.approx(struck.state()["last_strike_decay_ts"] + 10_000, abs=2)
    client.zadd(held, {struck.id: 1})
    share(30 * KB)
    flood(shop)
    assert there(struck) == [True]  # looked at again: the strike is still there
    state_now = struck.state() | {"last_strike_decay_ts": time.time() * 1000 - 11_000}
    client.set(f"{shop.name}:SESSION:{struck.id}", json.dumps(state_now), keepttl=True)
    client.zadd(held, {struck.id: 1})
    flood(shop)
    assert there(struck) == [False]


def skip(visit, times):
    """Half a strike each."""
    for _ in range(times):
        assert visit.send(pointer=pointer_of(moves()), number=visit.number + 12).status_code == 204


def held_for(visit):
    """How many more seconds strikes hold this session. None: they don't."""
    until = state.repo.client.zscore(f"{visit.shop.name}:OPEN_HELD", visit.id)
    return until and until / 1000 - time.time()


def test_strikes_hold_a_session_once_however_often_they_come_again(shop):
    """A question lets strikes fade and starts their time again. So a stranger could hold a session for ever with a question and a few skipped batches."""
    struck = Visit(shop)
    skip(struck, 3)
    earlier(struck, 50)
    assert struck.decision("login") == "challenge"
    skip(struck, 4)
    assert struck.state()["strikes"] == 2.0 and held_for(struck) == pytest.approx(10, abs=3)
    earlier(struck, 11)
    assert struck.decision("login") == "challenge"
    skip(struck, 2)
    assert struck.state()["strikes"] > 0 and held_for(struck) is None


def test_a_session_from_before_the_update_is_held_from_its_start(shop):
    """It doesn't know when its first strike came."""
    old = Visit(shop)
    skip(old, 3)
    earlier(old, 40, without=["first_strike_ts"])
    assert old.decision("login") == "challenge"
    earlier(old, 0, without=["first_strike_ts"])
    assert old.send(pointer=pointer_of(moves())).status_code == 204
    assert held_for(old) is None or held_for(old) <= 20
    earlier(old, 30, without=["first_strike_ts"])
    skip(old, 1)
    assert held_for(old) is None or held_for(old) <= 60  # this strike is the first it knows of


def test_an_honest_visitor_whose_strike_no_longer_holds_still_goes_after_blocked_ones(shop, share):
    honest = busy(shop)
    skip(honest, 1)
    earlier(honest, 70)
    assert honest.decision("login") == "challenge"
    robots = [blocked_one(shop) for _ in range(4)]
    without_answers(shop)
    share(counted(shop))
    Visit(shop)
    assert there(honest) == [True] and not all(there(*robots))
    honest.prove().log_in()


def holding(shop, number=1):
    """Sessions with a report that isn't settled: they may not end."""
    visits = [Visit(shop) for _ in range(number)]
    with serving(App(shop.name)):
        for visit in visits:
            state.repo.note_first_try(visit.id, "r-1", {"at": 1.0, "lift": 0})
    return visits


def test_a_share_full_of_sessions_that_must_stay_refuses_new_visitors_and_nobody_else(shop, share):
    user, held = busy(shop, user=ANNA), holding(shop, 6)
    share(counted(shop))
    refused = shop.post("/v1/sessions", {"device": "d"})
    assert word(refused) == (429, "too_many") and refused.headers["Retry-After"] == "1"
    assert all(there(*held))
    assert user.ask().status_code == 200 and Visit(shop, "u-new").ask(user="u-new").status_code == 200


def test_a_refused_batch_is_not_a_missing_one(shop, share):
    [_], visit = holding(shop), Visit(shop)
    share(counted(shop) + 200)
    for _ in range(12):
        assert word(visit.send(pointer=pointer_of(moves(300)))) == (429, "too_many")
    share(100 * KB)
    assert visit.send(pointer=pointer_of(moves())).status_code == 204
    assert not visit.state().get("strikes")


def test_a_refused_request_ends_nobody(shop, share):
    """Else a flood of sessions that must stay would also cost those who got in, for nothing."""
    held, small = holding(shop, 6), [Visit(shop) for _ in range(5)]
    share(counted(shop))
    assert word(small[0].send(keys_of(typing(150)), pointer_of(moves(300)))) == (429, "too_many")
    assert there(*held, *small) == [True] * 11


def test_many_sessions_end_in_steps(shop, share, monkeypatch):
    """Redis answers nobody while a script runs. A new app makes the parts of the others smaller at once."""
    old = [Visit(shop) for _ in range(45)]
    client, left, call = state.repo.client, [], state.repo.client.eval
    monkeypatch.setattr("persistence.before_login.END_AT_ONCE", 10, raising=False)

    def watched(*args):
        answer = call(*args)
        left.append(client.zcard(f"{shop.name}:OPEN_ENDS"))
        return answer
    monkeypatch.setattr(client, "eval", watched)
    share(6 * KB)
    new = Visit(shop)
    assert there(new) == [True] and there(old[0]) == [False] and counted(shop) < 6.5 * KB
    assert max(a - b for a, b in zip([45, *left], left)) == 10


# --- A blocked session without a user ends first, its block doesn't (issue 78) ---------------------

def blocked_one(shop, **more):
    robot = Visit(shop, **more).like_a_robot()
    assert robot.decision("login") == "block"
    return robot


def ended(shop, share, **more):
    """A blocked session that made room for others."""
    robot = blocked_one(shop, **more)
    share(30 * KB)
    flood(shop)
    assert there(robot) == [False]
    share(1000 * KB)
    return robot


def an_answer_is_due(shop, owner):
    """A blocked session is answered once per 10 seconds. These are over."""
    owner.execute("UPDATE engine.blocks SET last_answer_at = NULL WHERE app = %s", (shop.name,))


def test_blocked_sessions_make_room_before_anybody_else(shop, share):
    """Else each newcomer would end the visitor who is typing, and a flood of blocked sessions would keep the whole share."""
    honest = busy(shop)
    quiet(honest, 600)
    robots = [blocked_one(shop) for _ in range(4)]
    without_answers(shop)
    share(counted(shop))
    newcomers = [Visit(shop) for _ in range(3)]
    assert there(honest, *newcomers) == [True] * 4
    assert there(*robots).count(False) >= 1 and there(robots[0]) == [False]  # the one that was quiet longest
    assert counted(shop) <= state.repo.share_before_login()


def test_a_blocked_session_stays_while_there_is_room(shop):
    robot = blocked_one(shop)
    flood(shop)
    assert there(robot) == [True]


def test_a_blocked_session_with_a_user_or_a_request_does_not_end(shop, share):
    mine, in_use, plain = Visit(shop, user=ANNA).like_a_robot(), blocked_one(shop), blocked_one(shop)
    assert mine.decision() == "block"
    with serving(App(shop.name)), state.repo.locked(in_use.id):
        share(30 * KB)
        flood(shop)
        assert there(mine, in_use, plain) == [True, True, False]


@pytest.mark.parametrize("over", ["ended", "lifted"])
def test_a_refused_report_does_not_hold_a_blocked_session_and_never_counts(shop, share, owner, over):
    """Somebody with an account and a right code could else make the app hold it. Its note only matters while the session is there."""
    robot = blocked_one(shop)
    report = {"report": "r-1", "outcome": "proof_passed", "session": robot.id, "user": ANNA, "proof": "code"}
    assert word(shop.post("/v1/outcomes", report)) == (409, "blocked") and robot.notes()
    share(30 * KB)
    flood(shop)
    assert there(robot) == [False] and not robot.notes()
    share(1000 * KB)
    assert word(shop.post("/v1/outcomes", report)) == (409, "blocked")
    change = "lifted_at = now()" if over == "lifted" else "created_at = created_at - interval '2 hours', ends_at = ends_at - interval '2 hours'"
    owner.execute(f"UPDATE engine.blocks SET {change} WHERE app = %s", (shop.name,))
    assert word(shop.post("/v1/outcomes", report)) == (404, "no_session")
    assert not shop.rows("outcomes") and not shop.rows("user_context")
    assert "unknown_device" in Visit(shop).like_a_person().answer("login")["reasons"]


def test_the_note_still_stops_an_old_report_when_the_blocked_session_is_there(shop, owner):
    """As since P-112: sent again after a lift, it is kept and doesn't count."""
    robot = blocked_one(shop)
    report = {"report": "r-1", "outcome": "proof_passed", "session": robot.id, "user": ANNA, "proof": "code"}
    assert word(shop.post("/v1/outcomes", report)) == (409, "blocked")
    owner.execute("UPDATE engine.blocks SET lifted_at = now() WHERE app = %s", (shop.name,))
    assert robot.answer("login")["decision"] == "challenge"
    assert shop.post("/v1/outcomes", report).status_code == 204
    assert not robot.state()["proofs"] and robot.state()["open"] and not shop.rows("user_context")


def test_a_report_that_is_worked_on_holds_a_blocked_session(shop, share, monkeypatch):
    import main
    robot, refuse, during = blocked_one(shop), main.refuse_if_blocked, []

    def while_others_need_room(*args):
        share(30 * KB)
        with serving(App(shop.name)):
            for n in range(25):
                state.repo.start_open_session(f"ses_other_{n}", "d")
                state.repo._make_room(f"ses_other_{n}", 5 * KB)
        during.extend(there(robot))
        refuse(*args)
    monkeypatch.setattr(main, "refuse_if_blocked", while_others_need_room)
    assert word(robot.report("proof_passed", proof="code")) == (409, "blocked")
    assert during == [True]


def test_a_block_goes_on_when_its_session_has_ended(shop, share, owner):
    """The old number is refused by every address, and never a new, clean session."""
    robot = ended(shop, share)
    assert word(robot.send(pointer=pointer_of(moves()))) == (409, "blocked")
    assert word(robot.report("proof_passed", proof="code")) == (409, "blocked")
    assert word(robot.report("login_worked")) == (409, "blocked")
    assert robot.answer("login", user=BOB)["reasons"] == ["blocked_before"]  # whatever name is tried
    assert word(robot.ask("login")) == (429, "still_blocked")
    an_answer_is_due(shop, owner)
    assert robot.decision("withdraw") == "block"
    assert there(robot) == [False] and not robot.notes()


def test_the_block_ends_when_it_would_have(shop, share, owner, monkeypatch):
    robot = ended(shop, share)
    [(lasts,)] = shop.rows("blocks", "extract(epoch FROM ends_at - now())::float")
    an_answer_is_due(shop, owner)
    at(lasts - 5, monkeypatch)
    assert robot.decision("login") == "block"
    monkeypatch.undo()
    at(lasts + 5, monkeypatch)
    assert word(robot.ask("login")) == word(robot.send(pointer=pointer_of(moves()))) == (404, "no_session")


def test_the_device_stays_strict_when_the_blocked_session_has_ended(shop, share):
    shop.known(ANNA)
    assert Visit(shop).like_a_person().decision("login") == "allow"
    ended(shop, share)
    after = Visit(shop).like_a_person().answer("login")
    assert after["decision"] == "challenge" and after["reasons"] == ["blocked_before"]


def test_a_lift_after_the_blocked_session_has_ended(shop, share, owner):
    """There is nothing left to forget: the browser starts again, and nothing holds it back."""
    shop.known(ANNA)
    robot = ended(shop, share)
    owner.execute("UPDATE engine.blocks SET lifted_at = now() WHERE app = %s", (shop.name,))
    for reply in (robot.ask("login"), robot.send(pointer=pointer_of(moves())), robot.report("proof_passed", proof="code")):
        assert word(reply) == (404, "no_session")
    again = Visit(shop).like_a_person()
    assert again.decision("login") == "allow"
    again.log_in()


def test_the_record_and_the_block_keep_everything(shop, share):
    robot = blocked_one(shop)
    before = shop.records(), shop.rows("blocks")
    assert before[1]
    share(30 * KB)
    flood(shop)
    assert there(robot) == [False] and (shop.records(), shop.rows("blocks")) == before


def test_an_ended_blocked_session_does_not_use_up_a_users_questions(shop, share):
    """Before a login anybody can name any user. When the session is gone, nobody can say that it was theirs."""
    robot = ended(shop, share)
    robot.ask("login", user=BOB)
    with serving(App(shop.name)):
        assert not state.repo.client.keys(f"{shop.name}:USER_EVAL_RATE:*")


# --- So does one with more than 3 strikes that never asks (issue 78). Fewer hold it while they fade ----

def struck_often(shop, **more):
    """Seven times it skipped more than 10 batches: 3.5 strikes."""
    visit = Visit(shop, **more)
    for _ in range(7):
        assert visit.send(pointer=pointer_of(moves()), number=visit.number + 12).status_code == 204
    assert visit.state()["strikes"] == 3.5
    return visit


def test_the_order_is_blocked_then_many_strikes_then_the_others(shop, share):
    honest, struck, robot = busy(shop), struck_often(shop), blocked_one(shop)
    quiet(honest, 600)
    quiet(struck, 300)
    without_answers(shop)
    share(counted(shop) - 100)
    Visit(shop)
    assert there(honest, struck, robot) == [True, True, False]
    share(counted(shop) - 100)
    Visit(shop)
    assert there(honest, struck, robot) == [True, False, False]
    share(counted(shop) - 100)
    Visit(shop)
    assert there(honest) == [False]


def test_strikes_before_a_login_never_reached_the_device_or_a_later_session(shop, share):
    """So a session that ends with them loses nothing that a new one wouldn't lose."""
    shop.known(ANNA)
    struck = struck_often(shop)
    assert not state.repo.client.keys(f"{shop.name}:STRICT:*")
    assert Visit(shop).like_a_person().decision("login") == "allow"
    share(30 * KB)
    flood(shop)
    assert there(struck) == [False] and word(struck.ask("login")) == (404, "no_session")
    share(1000 * KB)
    assert Visit(shop).like_a_person().decision("login") == "allow"


def test_many_strikes_of_a_user_or_with_an_open_report_stay(shop, share):
    mine, noted = struck_often(shop, user=ANNA), struck_often(shop)
    with serving(App(shop.name)):
        state.repo.note_first_try(noted.id, "r-1", {"at": 1.0, "lift": 0})
    share(30 * KB)
    flood(shop)
    assert there(mine, noted) == [True, True]


def test_what_ended_by_itself_is_not_counted_whatever_it_was(shop, share):
    """Each kind has its own place in the order, and each place is looked through."""
    gone, stays = [struck_often(shop), blocked_one(shop)], busy(shop)
    without_answers(shop)
    client, ends = state.repo.client, f"{shop.name}:OPEN_ENDS"
    for visit in gone:
        client.delete(*client.keys(f"{shop.name}:*:{visit.id}*"))
        client.zincrby(ends, -2_000_000, visit.id)
    Visit(shop)
    assert client.zscore(ends, gone[0].id) is None and client.zscore(ends, gone[1].id) is None
    assert there(stays) == [True] and counted(shop) == pytest.approx(really_used(shop), rel=0.3)


# --- Less for each session, and the same answers --------------------------------------------------

def test_a_session_before_its_login_takes_little(shop):
    visit = Visit(shop)
    assert 0 < counted(shop) < 1.2 * KB
    visit.send(keys_of(typing(150)), pointer_of(moves(300)))
    assert counted(shop) < 13 * KB  # it was 35
    with serving(App(shop.name)):
        kept = state.repo.get_mouse_state(visit.id), state.repo.get_keyboard_state(visit.id)
    assert len(kept[0].pending_events) == 300 and kept[1].processor["keystroke_count"] == 150


@pytest.mark.parametrize("name", ["\U0001F600" * 256, "d" * 256], ids=["emoji", "letters"])
def test_a_long_device_name_takes_no_more_room(shop, name):
    """An app that passes on a cookie without a look lets a stranger choose it."""
    Visit(shop, device="d-7f3a")
    usual = counted(shop)
    visit = Visit(shop, device=name)
    assert counted(shop) - usual < usual + 200
    assert word(shop.post("/v1/decisions", visit.question("login") | {"client": visit.question("login")["client"] | {"device": name[:-1]}})) == (403, "other_device")
    visit.like_a_person().prove().log_in()
    later = Visit(shop, device=name).like_a_person()
    assert "unknown_device" not in later.answer("login")["reasons"]  # the same device


def test_a_blocked_session_keeps_only_what_was_found(shop):
    """Behaviour of a session that is blocked decides nothing. So many blocked ones take little room."""
    robot = Visit(shop).like_a_robot()
    robot.send(pointer=pointer_of(moves(300)))
    assert robot.decision("login") == "block"
    small = counted(shop)
    assert 0 < small < 2.5 * KB
    robot.send(keys_of(typing(150)), pointer_of(moves(300)))
    assert counted(shop) < small + 0.5 * KB
    with serving(App(shop.name)):
        mouse = state.repo.get_mouse_state(robot.id)
    assert mouse.last_score == 1.0 and not mouse.pending_events and not mouse.completed_strokes


def test_after_the_block_the_robot_is_still_a_robot(shop, owner):
    robot = Visit(shop).like_a_robot()
    assert robot.decision("login") == "block"
    owner.execute("UPDATE engine.blocks SET created_at = created_at - interval '2 hours', ends_at = ends_at - interval '2 hours' WHERE app = %s", (shop.name,))
    assert robot.answer("login")["reasons"] == ["robot_mouse"]


def test_after_a_lift_the_app_does_not_hear_that_nothing_came(shop, owner):
    shop.known(ANNA)
    visit = Visit(shop).like_a_person().like_a_robot()
    assert visit.decision("login") == "block"
    owner.execute("UPDATE engine.blocks SET lifted_at = now() WHERE app = %s", (shop.name,))
    assert "no_behaviour" not in visit.answer("login")["missing"]


def test_only_what_differs_is_stored_and_nothing_is_lost():
    full = SessionState(open=True, logged_in=False, device_id="d", started_ts=5.0, strikes=0.5, proofs={"code": 3.0}, last_batch="x")
    short = full.changed()
    assert set(short) == {"open", "logged_in", "device_id", "started_ts", "strikes", "proofs", "last_batch"}
    assert SessionState.from_dict(json.loads(json.dumps(short))) == full


# --- Other apps --------------------------------------------------------------------------------

def test_a_flood_in_one_app_changes_nothing_in_another(http, owner, shop, share):
    bank = Shop(http, owner)
    visitor, user = busy(bank), busy(bank, user=ANNA)
    before = counted(bank)
    share(30 * KB)
    flood(shop)
    assert there(visitor, user) == [True, True] and counted(bank) == before
    assert visitor.prove().decision("login") == "allow"


def test_each_app_has_the_same_part_of_half_the_memory(shop):
    repo, limit = state.repo, 96 * 2**20
    state.repo.memory_limit = lambda: limit
    try:
        shares = []
        for apps in (1, 2, 8):
            with serving(App(shop.name, apps=apps)):
                shares.append(repo.share_before_login())
        assert shares == [limit // 2, limit // 4, limit // 16]
    finally:
        del state.repo.memory_limit


def test_the_engine_knows_the_limit_of_redis_and_how_many_apps_there_are(shop, owner):
    limit = int(state.repo.client.info("memory")["maxmemory"])
    assert state.repo.memory_limit() == (limit or 96 * 2**20)
    shop.post("/v1/sessions", {})
    [(apps,)] = owner.execute("SELECT count(DISTINCT app) FROM engine.app_keys WHERE revoked_at IS NULL AND NOT test").fetchall()
    assert {a.apps for a in state.keys._apps.values()} == {apps}


def test_the_new_names_end_and_are_known(shop):
    busy(shop)
    for kind in ("OPEN_ENDS", "OPEN_SIZES"):
        with serving(App(shop.name)):
            assert 0 < state.repo.client.ttl(name_of(kind)) <= KINDS[kind].seconds


def test_a_block_is_saved_also_without_room(shop, share, monkeypatch):
    """Else the robot's session would not know that it was blocked."""
    robot = Visit(shop).like_a_robot()
    monkeypatch.setattr("persistence.session_repository.make_room", lambda *_: False)
    assert robot.decision("login") == "block"
    assert robot.state()["was_blocked"] and robot.state()["strikes"] == 2.0


def test_numbers_that_stand_in_two_places_are_the_same():
    from core.orchestrator import MAX_STRIKE_DECAY_INTERVALS, STRIKE_DECAY_INTERVAL
    from persistence.audit_logger import BLOCK_LASTS
    from persistence.before_login import SCRIPT
    assert state.repo.BLOCK_LASTS == BLOCK_LASTS.total_seconds()
    assert state.repo.FADES_AT_ONCE == MAX_STRIKE_DECAY_INTERVALS * 0.5 == 3 and STRIKE_DECAY_INTERVAL == 10
    assert "strikes > 3 " in SCRIPT and "* 10000" in SCRIPT
