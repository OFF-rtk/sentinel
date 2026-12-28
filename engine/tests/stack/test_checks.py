"""The checks on GitHub: they run on every pull request, need no account, and nothing hides a failure (FR-008, SC-003)."""

import json
import re

import pytest
import yaml

from conftest import REPO

WORKFLOWS = REPO / ".github" / "workflows"
# The developer makes these required on main, by name. A renamed check would block every PR: it never reports.
REQUIRED = {"Engine tests", "Method tests", "Lint", "Types", "Auditor", "Dashboard", "SDK"}


@pytest.fixture(scope="module")
def text():
    return (WORKFLOWS / "checks.yml").read_text()


@pytest.fixture(scope="module")
def checks(text):
    return yaml.load(text, Loader=yaml.BaseLoader)  # BaseLoader: otherwise YAML reads "on" as true


@pytest.fixture(scope="module")
def jobs(checks):
    return {job["name"]: job for job in checks["jobs"].values()}


def commands(job):
    return "\n".join(step.get("run", "") for step in job["steps"])


def test_every_pull_request_is_checked(checks):
    """A filter on paths or branches would leave a required check waiting forever."""
    assert not checks["on"]["pull_request"]
    assert "pull_request_target" not in checks["on"]  # it would give a stranger's code our rights


def test_names_are_stable(jobs):
    assert set(jobs) == REQUIRED


def test_no_check_can_be_skipped(jobs):
    """GitHub counts a skipped check as passed."""
    assert not {name for name, job in jobs.items() if "if" in job or "needs" in job}
    skippable = [(name, step) for name, job in jobs.items() for step in job["steps"] if "if" in step]
    assert not skippable  # the check would be green without that step


def test_no_secrets_and_read_only(text, checks, jobs):
    assert not re.search(r"\bsecrets\b", text)
    assert checks["permissions"] == {"contents": "read"}
    assert not any("permissions" in job for job in jobs.values())


def test_no_key_of_an_ai_provider(text):
    assert not re.search(r"API_KEY|TOKEN|GROQ", text)


def test_nothing_hides_a_failure(text):
    assert not re.search(r"continue-on-error|\|\| *true|set \+e|--exit-zero", text)


def test_versions_are_fixed(text, jobs):
    """A tag of an action can be moved to other code; a commit cannot."""
    used = re.findall(r"uses: *(\S+)", text)
    assert used
    assert all(re.fullmatch(r"[\w./-]+@[0-9a-f]{40}", action) for action in used), used
    assert not any("latest" in job["runs-on"] for job in jobs.values())


def test_all_engine_tests_run_on_the_containers_of_the_stack(jobs):
    run = commands(jobs["Engine tests"])
    assert "docker compose up --wait postgres redis" in run
    pytest_line = next(line for line in run.splitlines() if "pytest" in line)
    assert not re.search(r"tests/| -k | -m |--ignore|--deselect", pytest_line)


def test_all_of_the_auditor_is_checked(jobs):
    run = commands(jobs["Auditor"])
    assert "docker compose up --wait postgres redis" in run
    assert re.search(r"^\.venv/bin/pytest --show-capture=no$", run, re.M)
    assert re.search(r"^\.venv/bin/mypy$", run, re.M)
    assert re.search(r"^auditor/api/\.venv/bin/pytest --show-capture=no eval/auditor/tests$", run, re.M)
    assert "auditor" not in (REPO / "ruff.toml").read_text()  # its lint is in the check "Lint"


def test_all_of_the_dashboard_is_checked(jobs):
    run = commands(jobs["Dashboard"])
    assert "docker compose up --wait postgres" in run
    for command in ("eslint --max-warnings 0", "tsc --noEmit", "vitest run --silent", "next build", "vitest run --mode browser --silent"):  # silent: these logs are public
        assert re.search(rf"^npx {command}$", run, re.M), command


def test_all_of_the_sdk_is_checked(jobs):
    run = commands(jobs["SDK"])
    for command in ("npm ci --no-audit --no-fund", "npm run check", "npm test -- --silent", "npm run test:engine -- --silent"):
        assert re.search(rf"^{command}$", run, re.M), command
    scripts = json.loads((REPO / "sdk/package.json").read_text())["scripts"]
    assert scripts["test"] == "vitest run --exclude 'tests/engine/**'" and scripts["test:engine"] == "vitest run tests/engine"  # together: all


def test_checks_use_the_versions_of_the_images(jobs):
    """Otherwise a check can pass on something else than what runs."""
    image = (REPO / "auditor/api/Dockerfile").read_text()
    run = commands(jobs["Auditor"])
    assert re.search(r"uv venv --python (\S+)", run)[1] == re.search(r"^FROM python:(\d+\.\d+)\.", image, re.M)[1]
    torch = r"(torch==\S+ --index-url \S+)"
    assert re.search(torch, run)[1] == re.search(torch, image)[1]

    image = (REPO / "auditor/dashboard/Dockerfile").read_text()
    job = jobs["Dashboard"]
    node = next(s["with"]["node-version"] for s in job["steps"] if "setup-node" in s.get("uses", ""))
    assert node == re.search(r"^FROM node:(\d+)\.", image, re.M)[1]
    package = json.loads((REPO / "auditor/dashboard/package.json").read_text())
    assert package["packageManager"] in commands(job)


def test_logs_are_public_so_failures_show_no_captured_output(jobs):
    for job in jobs.values():
        for line in commands(job).splitlines():
            if re.search(r"\bpytest\b(?!==)", line) and "pip install" not in line:
                assert "--show-capture=no" in line


def test_the_old_workflow_is_gone():
    assert not list((REPO / "engine").glob(".github/**/*.yml"))
