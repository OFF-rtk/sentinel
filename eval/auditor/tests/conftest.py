"""The measuring tool's tests. No key, no database, and no network beyond this computer."""

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "eval" / "auditor"))
