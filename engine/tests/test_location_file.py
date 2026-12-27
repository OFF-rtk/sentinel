"""The engine starts without the location file and says so once; with it, it is used (FR-007)."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

ENGINE = Path(__file__).resolve().parents[1]
MAXMIND_TEST_FILE = ENGINE / "tests" / "assets" / "location" / "GeoLite2-City-Test.mmdb"
LONDON = "81.2.69.142"

START = f"""
import fakeredis, redis
redis.Redis = lambda connection_pool: fakeredis.FakeRedis(decode_responses=True)
import main
from fastapi.testclient import TestClient
with TestClient(main.app) as client:
    print("health", client.get("/health").status_code)
    print("engine", main.state.orchestrator.context_processor._resolve_ip("{LONDON}")["country"])
    print("audit", main.state.audit_logger._resolve_ip("{LONDON}")["country"])
"""


def start_engine(folder):
    """Start the engine in a new process, with `folder` as its working folder."""
    done = subprocess.run(
        [sys.executable, "-c", START], cwd=folder, capture_output=True, text=True, timeout=60,
        env={**os.environ, "PYTHONPATH": str(ENGINE), "REDIS_URL": "redis://fake",
             "DATABASE_URL": "postgresql://nobody@127.0.0.1:1/none"},
    )
    assert done.returncode == 0, done.stderr
    return done.stdout.split("\n"), [line for line in done.stderr.split("\n") if "GeoLite2-City.mmdb" in line]


def test_without_the_file(tmp_path):
    answers, about_the_file = start_engine(tmp_path)
    assert answers[:3] == ["health 200", "engine XX", "audit unknown"]
    assert len(about_the_file) == 1
    assert "WARNING" in about_the_file[0]


def test_with_the_file(tmp_path):
    (tmp_path / "assets").mkdir()
    shutil.copy(MAXMIND_TEST_FILE, tmp_path / "assets" / "GeoLite2-City.mmdb")
    answers, about_the_file = start_engine(tmp_path)
    assert answers[:3] == ["health 200", "engine GB", "audit GB"]
    assert not [line for line in about_the_file if "WARNING" in line]


def test_with_a_damaged_file(tmp_path):
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "GeoLite2-City.mmdb").write_text("not a location file")
    answers, about_the_file = start_engine(tmp_path)
    assert answers[:3] == ["health 200", "engine XX", "audit unknown"]
    assert len(about_the_file) == 1
