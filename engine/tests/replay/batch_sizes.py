"""How the size of a batch changes what the engine decides. Run by hand, from engine/:

    PYTHONHASHSEED=0 .venv/bin/python tests/replay/batch_sizes.py <folder of an engine> <events per batch> <events per question> [live]

One recorded person visits three times (the same recording), then a bot with perfect timing uses their account.
Storage is in memory and the clock is fixed. It prints each decision with its risk, and "500" for each refused batch.
One person's recording: an example, not a rate.

Without "live", batches are sent faster than they were typed, and each one's times start when it is sent: the client's times overlap
between batches. With "live", every batch is sent at the moment of its last event, as a browser does.
"""

import contextlib
import io
import logging
import random
import sys
from pathlib import Path


def main():
    engine_folder, size, every, live = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4:] == ["live"]
    sys.path[:0] = [engine_folder, str(Path(__file__).parent)]
    import run_engine
    import sessions

    tables = {}
    run_engine.install_fakes("fake", tables)
    run_engine.use_fake_database("fake", tables)
    import main as engine
    from fastapi.testclient import TestClient

    logging.disable(logging.CRITICAL)
    keys, bot = sessions.keyboard_recording(), sessions._typing(random.Random(7), 540, 50, 50, 0)
    at, lines = 0.0, []
    with TestClient(engine.app, raise_server_exceptions=False, headers=run_engine.KEY) as client:
        for name, events, step in [("visit 1", keys, every), ("visit 2", keys, every), ("visit 3", keys, every), ("bot", bot, 120)]:
            session = sessions.Session(name, "person", at)
            for part in sessions._batches(events, step):
                for batch in sessions._batches(part, min(size, step)):
                    if live:
                        session.at = at + (batch[0]["timestamp"] - events[0]["timestamp"]) / 1000  # stream() starts the batch's times here
                        session.stream("keyboard", batch, wait=0)
                        session.at += (batch[-1]["timestamp"] - batch[0]["timestamp"]) / 1000
                        session.steps[-1]["at"] = session.at
                    else:
                        session.stream("keyboard", batch, wait=4.0 * size / every)
                session.evaluate()
            seen = []
            run_engine.Clock.now = run_engine.START + session.steps[0]["at"]
            run_engine.start_session(engine.state.repo, session.steps)
            for request in session.steps:
                run_engine.Clock.now = run_engine.START + request["at"]
                with contextlib.redirect_stdout(io.StringIO()):
                    reply = client.post(request["path"], json=request["body"])
                if request["path"] == "/evaluate":
                    seen.append(f"{reply.json()['decision'][0]}{reply.json()['risk']:.2f}")
                elif reply.status_code != 204:
                    seen.append(str(reply.status_code))
            windows = [row["feature_window_count"] for row in tables["user_behavior_models"]]
            lines.append(f"  {name}: {' '.join(seen)} | windows learned: {windows[0]}")
            at = session.at + 90_000  # a block of the visit before no longer counts
    print(f"{size} events per batch, a question every {every}:", *lines, sep="\n")


if __name__ == "__main__":
    main()
