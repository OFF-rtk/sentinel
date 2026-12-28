"""
The one try after a failure, and who waits for it (issue 62).

Nobody finds out alone that a part is away: one tries. The others wait a moment for what it finds, but never as long as finding out can take.
"""

import threading
import time
from concurrent.futures import ThreadPoolExecutor

import pytest

from persistence.pause import Pause

pytestmark = pytest.mark.unit


@pytest.fixture
def pause():
    """A part that failed over a second ago, and somebody is trying it now."""
    pause = Pause()
    pause.failed()
    pause._until = time.monotonic() - 0.01
    assert pause.may_try()
    return pause


@pytest.fixture
def crowd():
    with ThreadPoolExecutor(20) as pool:
        yield pool


def timed(pause):
    begun = time.monotonic()
    return pause.may_try(), time.monotonic() - begun


def test_who_comes_during_the_one_try_goes_on_when_it_works(pause, crowd):
    others = [crowd.submit(timed, pause) for _ in range(20)]
    time.sleep(0.05)
    assert not any(o.done() for o in others), "they were told before anybody knew"
    pause.worked()
    told = [o.result(5) for o in others]
    assert all(may for may, _ in told) and max(took for _, took in told) < 0.2, "nobody told them: they waited until the 0.25 seconds were over"


def test_who_comes_during_the_one_try_is_told_at_once_when_it_fails(pause, crowd):
    others = [crowd.submit(timed, pause) for _ in range(20)]
    time.sleep(0.05)
    pause.failed()
    told = [o.result(5) for o in others]
    assert not any(may for may, _ in told) and max(took for _, took in told) < 0.2


def test_nobody_waits_long_for_a_try_that_hangs(pause, crowd):
    told = [o.result(5) for o in [crowd.submit(timed, pause) for _ in range(20)]]
    assert not any(may for may, _ in told) and max(took for _, took in told) < 0.6
    late = [o.result(5) for o in [crowd.submit(timed, pause) for _ in range(20)]]  # the wait counts from the begin of the try, not for each
    assert not any(may for may, _ in late) and max(took for _, took in late) < 0.1


def test_in_the_second_after_a_failure_nobody_waits():
    pause = Pause()
    pause.failed()
    may, took = timed(pause)
    assert not may and took < 0.1


def test_only_one_tries_at_a_time():
    pause = Pause()
    pause.failed()
    pause._until = time.monotonic() - 0.01
    gate = threading.Barrier(20)

    def come():
        gate.wait()
        return pause.may_try()

    with ThreadPoolExecutor(20) as pool:
        assert [o.result(5) for o in [pool.submit(come) for _ in range(20)]].count(True) == 1
