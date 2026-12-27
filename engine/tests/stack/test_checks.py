"""The checks on GitHub: they run on every pull request, need no account, and nothing hides a failure (FR-008, SC-003)."""

import re

import pytest
import yaml

from conftest import REPO

WORKFLOWS = REPO / ".github" / "workflows"
# The developer makes these required on main, by name. A renamed check would block every PR: it never reports.
REQUIRED = {"Engine tests", "Method tests", "Lint", "Types"}
OFF_UNTIL_ISSUE_4 = {"Auditor", "Dashboard"}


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
    assert set(jobs) == REQUIRED | OFF_UNTIL_ISSUE_4


def test_only_the_checks_waiting_for_issue_4_can_be_skipped(jobs):
    """GitHub counts a skipped check as passed."""
    assert {name for name, job in jobs.items() if "if" in job or "needs" in job} <= OFF_UNTIL_ISSUE_4
    skippable = [(name, step) for name, job in jobs.items() for step in job["steps"] if "if" in step]
    assert not skippable  # the check would be green without that step


def test_no_secrets_and_read_only(text, checks, jobs):
    assert not re.search(r"\bsecrets\b", text)
    assert checks["permissions"] == {"contents": "read"}
    assert not any("permissions" in job for job in jobs.values())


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


def test_logs_are_public_so_failures_show_no_captured_output(jobs):
    for job in jobs.values():
        for line in commands(job).splitlines():
            if re.search(r"\bpytest\b(?!==)", line) and "pip install" not in line:
                assert "--show-capture=no" in line


def test_the_old_workflow_is_gone():
    assert not list((REPO / "engine").glob(".github/**/*.yml"))
