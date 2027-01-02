"""
Sentinel Saved Copy of /v1

The exact form of the contract, in docs/api/openapi.v1.json. A test fails when the engine differs from it (FR-009).
Changed on purpose? In engine/: `.venv/bin/python -m v1.saved_copy`
"""

import json
from pathlib import Path
from typing import Any, Dict

import main  # noqa: F401 (first, because it and this package import each other)
from fastapi.openapi.utils import get_openapi

from v1.routes import router

FILE = Path(__file__).resolve().parents[2] / "docs" / "api" / "openapi.v1.json"


def written(contract: Dict[str, Any]) -> str:
    return json.dumps(contract, indent=2, ensure_ascii=False) + "\n"


def text() -> str:
    return written(get_openapi(title="Sentinel for apps", version="1", description="Explained in docs/api/README.md", routes=router.routes))


if __name__ == "__main__":
    FILE.write_text(text())
