"""How long are the runs of windows that look strange, for the recorded person and for made-up others? Run by hand, from engine/:

    .venv/bin/python tests/replay/strange_runs.py

A model learns the whole recording (142 windows) in the order given. Then the same person types it again, and 16 other typists 300 keys
each. A run of 20 windows asks for proof (STRANGE_RUN). The person's numbers are the best case: the model has seen this very text.
"""

import random
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[2]), str(Path(__file__).parent)]
from core.models import KeyboardAnomalyModel  # noqa: E402
from core.orchestrator import STRANGE_SCORE  # noqa: E402
from core.processors import keyboard  # noqa: E402
from core.schemas.inputs import KeyboardEvent  # noqa: E402
from sessions import _typing, keyboard_recording  # noqa: E402

keyboard.DEBUG = False


def windows(events):
    processor = keyboard.KeyboardProcessor()
    return [w for e in events if (w := processor.process_event(KeyboardEvent(**e)))]


def longest_run(model, typed):
    longest = run = 0
    for window in typed:
        run = run + 1 if model.score_one(window)[0] >= STRANGE_SCORE else 0
        longest = max(longest, run)
    return longest


def main():
    own = windows(keyboard_recording())
    for name, order in (("as typed", own), ("second half first", own[71:] + own[:71])):
        model = KeyboardAnomalyModel()
        for window in order:
            model.learn_one(window)
        others = {f"{dwell}/{flight}/{spread}": longest_run(model, windows(_typing(random.Random(5), 300, dwell, flight, spread)))
                  for dwell, flight in ((50, 50), (95, 90), (130, 160), (300, 400)) for spread in (0, 15, 30, 60)}
        print(f"learned {name}: longest run of the person {longest_run(model, own)} of {len(own)} windows")
        print(f"  others, of 51 windows (key held/pause/spread in ms): {others}")
        print(f"  {sum(n >= 20 for n in others.values())} of {len(others)} reach 20")


if __name__ == "__main__":
    main()
