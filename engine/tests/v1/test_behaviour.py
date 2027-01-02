"""A batch holds keys and mouse, and is kept whole or not at all (FR-006, FR-008)."""

import pytest
from redis.exceptions import ConnectionError as RedisIsAway

from main import state
from tests.test_bad_input import moves, typing
from tests.v1.helpers import ANNA, Visit, keys_of, pointer_of, word

pytestmark = [pytest.mark.usefixtures("local_stack"), pytest.mark.integration]


def kept(visit):
    keyboard, mouse = state_of(visit)
    return keyboard.processor.get("keystroke_count", 0), len(mouse.pending_events)


def state_of(visit):
    from persistence import apps
    with apps.serving(apps.App(visit.shop.name)):
        return state.repo.get_keyboard_state(visit.id), state.repo.get_mouse_state(visit.id)


def test_a_batch_that_failed_halfway_is_sent_again(shop, monkeypatch):
    """Whichever write fails, nothing of the batch is kept, and the same batch works afterwards."""
    visit = Visit(shop, ANNA)
    batch = visit.batch(keys_of(typing(10)), pointer_of(moves()))
    real, writes = type(state.repo).save, []

    def fails(*args, **more):
        writes.append(1)
        raise RedisIsAway("away")
    monkeypatch.setattr(type(state.repo), "save", fails)
    assert word(visit.send_again(batch)) == (503, "not_kept")
    monkeypatch.setattr(type(state.repo), "save", real)
    assert writes == [1]  # one write for both halves
    assert kept(visit) == (0, 0)
    assert visit.send_again(batch).status_code == 204
    assert kept(visit) == (10, 12)


def test_the_same_batch_twice_counts_once_and_an_old_one_is_refused(shop):
    visit = Visit(shop, ANNA)
    first = visit.batch(keys_of(typing(10)))
    assert [visit.send_again(first).status_code for _ in range(2)] == [204, 204]
    assert kept(visit) == (10, 0)
    assert word(visit.send_again({**first, "keys": keys_of(typing(3), 11)})) == (409, "old_batch")
    assert visit.send().status_code == 204
    assert word(visit.send_again(first)) == (409, "old_batch")
    assert kept(visit) == (10, 0)


def test_a_key_that_goes_up_in_a_later_batch(shop):
    """All the ways to cut the same typing give the same windows."""
    presses = keys_of(typing(80))
    whole, cut = Visit(shop, ANNA), Visit(shop, ANNA)
    whole.send(presses)
    for press in presses:
        assert cut.send([{k: press[k] for k in ("press", "kind", "down")}]).status_code == 204
        assert cut.send([{k: press[k] for k in ("press", "kind", "up")}]).status_code == 204
    features = [[w["features"] for w in state_of(v)[0].completed_windows] for v in (whole, cut)]
    assert len(features[0]) == 7 and features[0] == features[1]


def test_deleting_is_counted_and_a_password_has_no_kind(shop):
    visit = Visit(shop, ANNA)
    presses = keys_of(typing(50))
    for press in presses[:10]:
        press["kind"] = "delete"
    for press in presses[10:20]:
        del press["kind"]
    visit.send(presses)
    [window] = state_of(visit)[0].completed_windows
    assert window["features"]["error_rate"] == 0.2


def test_a_capital_letter_is_a_whole_press(shop):
    """Its shift goes up first, so the old form had "A" down and "a" up, and never paired them. Now both have one number."""
    visit = Visit(shop, ANNA)
    visit.send(keys_of(typing(50)))
    assert not state_of(visit)[0].processor["unreadable"]


def test_missing_batches_are_noticed(shop):
    shop.known(ANNA)
    visit = Visit(shop, ANNA).like_a_person()
    assert visit.answer(last_batch=1)["missing"] == []
    late = visit.answer(last_batch=2)
    assert (late["decision"], late["missing"]) == ("allow", ["behaviour_incomplete"])
    visit.send(number=4)
    assert visit.answer(last_batch=4)["missing"] == ["behaviour_incomplete"]
    assert visit.answer(last_batch=4)["missing"] == []


def test_a_large_gap_costs_half_a_strike_once(shop):
    """Not once for the keys and once for the mouse."""
    visit = Visit(shop, ANNA).like_a_person()
    visit.send(number=13)
    assert visit.state()["strikes"] == 0.5 and kept(visit) == (0, 0)


def test_a_batch_over_the_limit_is_no_gap(shop, monkeypatch):
    visit = Visit(shop, ANNA)
    with monkeypatch.context() as full:
        full.setattr(state.repo, "STREAM_RATE_LIMIT", 0)
        for _ in range(12):
            assert word(visit.send()) == (429, "too_many")
    assert visit.send().status_code == 204
    assert visit.state()["strikes"] == 0


def test_no_key_and_no_number_of_a_press_is_stored(shop):
    visit = Visit(shop, ANNA)
    visit.send([{"press": 987654, "kind": "letter", "down": 5.0}])
    assert "987654" not in str(state_of(visit)[0].to_dict())
