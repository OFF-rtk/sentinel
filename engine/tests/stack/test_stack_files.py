"""compose.yaml and the settings script: only this computer, no clash with other projects, nothing secret in git."""

import json
import re
import shutil
import subprocess

import pytest

from conftest import REPO

TAKEN = {"3000", "5432", "8000", "8001"}  # OpsAgent and its helpdesk
ONE_SHOT = {"migrate"}


@pytest.fixture(scope="module")
def stack():
    out = subprocess.run(
        ["docker", "compose", "--env-file", ".env.example", "config", "--format", "json"],
        cwd=REPO, capture_output=True, text=True, check=True,
    ).stdout
    return json.loads(out)


def test_services(stack):
    assert {"postgres", "redis", "migrate", "engine"} <= set(stack["services"])


def test_ports_are_open_on_this_computer_only(stack):
    ports = [p for s in stack["services"].values() for p in s.get("ports", [])]
    assert ports
    assert all(p["host_ip"] == "127.0.0.1" for p in ports)
    assert not TAKEN & {p["published"] for p in ports}


def test_every_service_has_a_memory_limit(stack):
    limits = {name: int(s.get("mem_limit", 0)) for name, s in stack["services"].items()}
    assert all(limits.values()), limits
    assert sum(limits.values()) <= 3 * 1024**3  # SC-002


def test_long_running_services_have_health_checks(stack):
    for name, service in stack["services"].items():
        assert name in ONE_SHOT or service.get("healthcheck"), name


def test_images_have_exact_versions(stack):
    images = [s["image"] for s in stack["services"].values() if "build" not in s]
    images += re.findall(r"^FROM (\S+)", (REPO / "engine" / "Dockerfile").read_text(), re.M)
    assert images
    for image in images:
        assert re.search(r":\d+\.\d+\.\d+", image), image


def test_data_is_in_named_volumes(stack):
    for name in ("postgres", "redis"):
        assert [v["type"] for v in stack["services"][name]["volumes"]].count("volume") == 1


def test_create_env(tmp_path):
    (tmp_path / "scripts").mkdir()
    shutil.copy(REPO / ".env.example", tmp_path)
    shutil.copy(REPO / "scripts" / "create-env.sh", tmp_path / "scripts")
    run = lambda: subprocess.run(["bash", tmp_path / "scripts" / "create-env.sh"], capture_output=True, text=True)

    assert run().returncode == 0
    made = tmp_path / ".env"
    text = made.read_text()
    passwords = re.findall(r"^\w+_PASSWORD=(.*)$", text, re.M)
    assert len(passwords) == len(set(passwords)) == 5
    assert all(len(p) >= 32 and p.isalnum() for p in passwords)
    assert made.stat().st_mode & 0o777 == 0o600

    assert run().returncode != 0
    assert made.read_text() == text


@pytest.mark.parametrize("path", [".env", "engine/.env", "engine/assets/GeoLite2-City.mmdb"])
def test_private_files_are_ignored_by_git(path):
    assert subprocess.run(["git", "check-ignore", "-q", path], cwd=REPO).returncode == 0
