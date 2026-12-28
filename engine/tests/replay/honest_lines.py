"""Which straight or even lines count as a robot's? Run by hand, from engine/:

    .venv/bin/python tests/replay/honest_lines.py

Each line is made up, over 300 px, and goes straight through the mouse processor and the mouse rules: no storage, no
API. A robot's line is a BLOCK. Examples, no rates: nobody has measured how often people make them (M3).
"""

import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from core.models.mouse import PhysicsMouseModel  # noqa: E402
from core.processors.mouse import MouseProcessor  # noqa: E402
from core.schemas.inputs import MouseEvent  # noqa: E402

START = 1_770_400_000_000.0
FRAMES = (15, 16, 17, 18, 24)


def is_robot(points):
    """Points are (x, y, milliseconds). A click ends the line."""
    x, y, at = points[-1]
    events = [MouseEvent(x=x, y=y, event_type="MOVE", timestamp=START + ms) for x, y, ms in points]
    events.append(MouseEvent(x=x, y=y, event_type="CLICK", timestamp=START + at + 120))
    processor = MouseProcessor()
    (features,) = [f for e in events if (f := processor.process_event(e))]
    assert features["path_distance"] > 300 and features["segment_count"] >= 10
    return PhysicsMouseModel().score_one(features)[0] == 1.0


def by_hand(seed, degrees, off=0, pixels=1, points_in_all=40):
    """Uneven steps at uneven times in one direction. `off`: so many of the points are `pixels` beside the line."""
    rng, way, at, points = random.Random(seed), 0, 0, []
    beside = set(random.Random(seed).sample(range(1, points_in_all - 1), off))
    for i in range(points_in_all):
        way, at = way + max(4, round(rng.gauss(14, 6))), at + rng.choice(FRAMES)
        x, y = way * math.sin(math.radians(degrees)), way * math.cos(math.radians(degrees))
        points.append((round(x) + pixels * (i in beside), round(y), at))
    return points


def there_and_back(seed):
    out = by_hand(seed, 0)
    turn = out[-1][2]
    return out + [(x, y, 2 * turn + 20 - at) for x, y, at in reversed(out)]


def corner(seed):
    """Out of the corner of the screen in a bow and back into it. The corner holds the cursor, so it ends on the pixel it began on."""
    rng, at, points = random.Random(seed), 0, []
    far, bow = rng.uniform(150, 300), rng.uniform(20, 60)
    for i in range(25):
        at += rng.choice(FRAMES)
        way, side = far * math.sin(math.pi * i / 24), bow * math.sin(2 * math.pi * i / 24)
        points.append((max(0, round(way + side)), max(0, round(way - side)), at) if i % 24 else (0, 0, at))
    return points


def loop(seed):
    """A shaky circle that ends on the pixel it began on."""
    rng, at, points = random.Random(seed), 0, []
    for i in range(41):
        at += rng.choice(FRAMES)
        shake = [rng.gauss(0, 1) if i % 40 else 0 for _ in range(2)]
        turn = 2 * math.pi * (i % 40) / 40
        points.append((round(500 + 80 * math.cos(turn) + shake[0]), round(500 + 80 * math.sin(turn) + shake[1]), at))
    return points


def biggest_bump(count):
    """One point beside the edge: how many pixels off is a robot's, for a line of so many points, in each of 3 lines?"""
    robots = [px for px in range(1, 60) if all(is_robot(by_hand(seed, 0, 1, px, count)) for seed in range(3))]
    return f"{robots[0]} to {robots[-1]}" if robots else "none"


def even_robot(seed, diagonal, clock_off):
    """A simple bot: 60 steps of exactly 10 px, 16 ms apart, with a clock that is off by up to `clock_off` ms."""
    rng = random.Random(seed)
    return [(100 + i * 10, 100 + i * 10 * diagonal, i * 16 + rng.uniform(-clock_off, clock_off)) for i in range(60)]


def robot_out_and_back(end):
    """A bot's exact diagonal, out and back, that ends so many pixels beside its start."""
    out = [(100 + i * 10, 100 + i * 10, i * 16 + i % 3) for i in range(30)]
    back = [(x, y, 960 - at) for x, y, at in reversed(out)]
    return [*out, *back[:-1], (back[-1][0] + end, *back[-1][1:])]


def keys_as_mouse(diagonal, clock):
    """The number pad moves the cursor: the same step in every frame. `clock`: how fine the browser's time is, in ms."""
    return [(100 + i * 8, 100 + i * 8 * diagonal, round(i * 1000 / 60 / clock) * clock) for i in range(50)]


if __name__ == "__main__":
    print("Counted as a robot, of 10 lines:")
    for name, make in [
        ("x never changes", lambda s: by_hand(s, 0)),
        *[(f"the same, but {n} of 40 points {px} pixels off", lambda s, n=n, px=px: by_hand(s, 0, n, px))
          for px in (1, 2, 3, 4, 6, 8) for n in (1, 2, 4, 10)],
        ("x never changes, there and back", there_and_back),
        ("exactly 45 degrees", lambda s: by_hand(s, 45)),
        *[(f"straight at {d} degrees, in whole pixels", lambda s, d=d: by_hand(s, d)) for d in (1, 5, 10, 20, 30, 40, 44)],
        ("a shaky circle that ends on its first pixel", loop),
        ("out of a corner of the screen and back into it", corner),
    ]:
        print(f"  {name}: {sum(is_robot(make(seed)) for seed in range(10))}")
    print("The same step in every frame (number pad as a mouse), by how fine the browser's clock is:")
    for clock in (0.005, 0.1, 1):
        print(f"  {clock} ms: along the screen {'robot' if is_robot(keys_as_mouse(0, clock)) else 'no robot'}, "
              f"diagonal {'robot' if is_robot(keys_as_mouse(1, clock)) else 'no robot'}")
    print("One point beside the edge, by the length of the line: so many pixels off count as a robot's")
    for count in (30, 40, 60, 100, 150):
        print(f"  {count} points: {biggest_bump(count)}")
    print("Real robots that are counted as one, of 10:")
    for clock in (0, 0.02, 0.05, 0.1, 1):
        print(f"  even steps, clock off by up to {clock} ms: level {sum(is_robot(even_robot(s, 0, clock)) for s in range(10))}, "
              f"diagonal {sum(is_robot(even_robot(s, 1, clock)) for s in range(10))}")
    for end in (0, 1):
        print(f"  a diagonal out and back that ends {end} px beside its start: {10 * is_robot(robot_out_and_back(end))}")
