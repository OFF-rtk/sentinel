"""The auditor is tested on eval/auditor/engine-records.json and engine-blocks.json. Would this engine still write the same records?"""

import json
import os
import re
import subprocess
import sys

import pytest

from conftest import REPO

SCRIPT = REPO / "engine" / "tests" / "replay" / "ordinary_use.py"


def told(records):
    """What a review goes by. The numbers inside a sign may differ a little on another computer."""
    seen = [(r.get("use"), r["step"], r["record"]["sentinel_analysis"], r.get("block")) for r in records]
    return [(use, step, block and block["reason"], s["decision"], round(s["risk_score"], 1), [re.sub(r"\d\.\d+", "#", sign) for sign in s["anomaly_vectors"]])
            for use, step, s, block in seen]


@pytest.mark.parametrize("what, file", [([], "engine-records.json"), (["blocks"], "engine-blocks.json")])
def test_the_records_for_the_auditor_are_those_of_this_engine(what, file):
    """Different? Write the file again with the command at the top of ordinary_use.py, and look at the auditor's numbers."""
    run = subprocess.run([sys.executable, SCRIPT, *what], cwd=REPO / "engine", env={**os.environ, "PYTHONHASHSEED": "0"}, capture_output=True, text=True)
    assert run.returncode == 0, run.stderr[-2000:]
    kept = json.loads((REPO / "eval" / "auditor" / file).read_text())
    assert told(json.loads(run.stdout)) == told(kept)
