"""Does one person's typing score depend on how a lost key up is handled? v2.1's windows against this version's. Run by hand, from engine/:

    .venv/bin/python tests/replay/lost_key_up.py

40 cuts of one recording. In each, a new model learns the last 20 windows of four batches of 300 events, then judges the rest.
"""

import subprocess
import sys
import types
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[2]), str(Path(__file__).parent)]
from core.models import KeyboardAnomalyModel  # noqa: E402
from core.processors import keyboard as now  # noqa: E402
from core.schemas.inputs import KeyboardEvent  # noqa: E402
from sessions import keyboard_recording  # noqa: E402

v2_1 = sys.modules["v2_1"] = types.ModuleType("v2_1")
code = subprocess.run(["git", "show", "v2.1:./core/processors/keyboard.py"], capture_output=True, text=True, check=True).stdout
exec(compile(code, "v2_1", "exec"), v2_1.__dict__)
now.DEBUG = v2_1.DEBUG = False

keys = keyboard_recording()
again = keys[-1]["timestamp"] - keys[0]["timestamp"] + 1000
events = [KeyboardEvent(**{**k, "timestamp": k["timestamp"] + shift}) for shift in (0, again) for k in keys]


def score(version, start):
    def windows(part):
        processor = version.KeyboardProcessor()
        return [w for event in part if (w := processor.process_event(event))]

    model = KeyboardAnomalyModel()
    for batch in range(start, start + 1200, 300):
        for window in windows(events[batch:batch + 300])[-20:]:
            model.learn_one(window)
    return max(model.score_one(w)[0] for w in windows(events[start + 1200:start + len(keys)]))


def both(start):
    return score(v2_1, start), score(now, start)


if __name__ == "__main__":
    with ProcessPoolExecutor(3) as pool:
        scores = list(pool.map(both, range(0, len(keys), 38)))
    allowed = [(old * 0.70 < 0.50, new * 0.70 < 0.50) for old, new in scores]  # the typing weight and the ALLOW limit
    print(f"{len(scores)} cuts, same score: {sum(abs(o - n) < 1e-9 for o, n in scores)}, other answer: {sum(o != n for o, n in allowed)}")
    print(f"allowed: {sum(o for o, _ in allowed)} on v2.1, {sum(n for _, n in allowed)} now")
