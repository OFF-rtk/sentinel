"""The auditor counts its model calls on eval/auditor/engine-records.json. Would this engine still write the same records?"""

import json
import os
import re
import subprocess
import sys

from conftest import REPO

SCRIPT = REPO / "engine" / "tests" / "replay" / "ordinary_use.py"


def told(records):
    """What a review goes by. The numbers inside a sign may differ a little on another computer."""
    seen = [(r["use"], r["step"], r["record"]["sentinel_analysis"]) for r in records]
    return [(use, step, s["decision"], round(s["risk_score"], 1), [re.sub(r"\d\.\d+", "#", sign) for sign in s["anomaly_vectors"]])
            for use, step, s in seen]


def test_the_records_for_the_auditor_are_those_of_this_engine():
    """Different? Write the file again with the command at the top of ordinary_use.py, and look at the auditor's numbers."""
    run = subprocess.run([sys.executable, SCRIPT], cwd=REPO / "engine", env={**os.environ, "PYTHONHASHSEED": "0"}, capture_output=True, text=True)
    assert run.returncode == 0, run.stderr[-2000:]
    kept = json.loads((REPO / "eval" / "auditor" / "engine-records.json").read_text())
    assert told(json.loads(run.stdout)) == told(kept)
