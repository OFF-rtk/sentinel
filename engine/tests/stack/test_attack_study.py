"""The attack study (attacks/security/) may only ever act on its own copy, never on the normal stack.

`docker` and `requests` are stand-ins here: nothing is started, stopped or asked.
"""

import os
import subprocess
import sys

import pytest

from conftest import REPO

STUDY = REPO / "attacks" / "security"
DOCKER = """#!/bin/sh
echo "$@" >>"$CALLS"
[ "$1" = port ] && echo "127.0.0.1:$PUBLISHED"
exit 0
"""


@pytest.fixture
def study(tmp_path):
    """Runs something in the study's folder, with a copy whose compose.yaml has this project name."""
    (tmp_path / "bin").mkdir()
    (tmp_path / "bin/docker").write_text(DOCKER)
    (tmp_path / "bin/docker").chmod(0o755)
    (tmp_path / "requests.py").write_text("")
    copy = tmp_path / "copy"
    copy.mkdir()

    def run(*command, name="sentinel-sectest", published="18100", **env):
        (copy / "compose.yaml").write_text(f"name: {name}\nservices: {{}}\n")
        calls = tmp_path / "calls"
        calls.write_text("")
        clean = {k: v for k, v in os.environ.items() if not k.startswith(("SECTEST_", "COMPOSE_"))}
        clean |= {"PATH": f"{tmp_path / 'bin'}:{os.environ['PATH']}", "PYTHONPATH": str(tmp_path), "CALLS": str(calls),
                  "PUBLISHED": published, "SECTEST_STACK": str(copy), **env}
        out = subprocess.run([str(c) for c in command], cwd=STUDY, env=clean, capture_output=True, text=True, timeout=30)
        return out, calls.read_text().splitlines()

    run.copy = copy
    return run


REVIEW = (sys.executable, "-B", "-c", "import test_p011_priv11_priv19_auditor as t; t.review('u', 'BLOCK', verdict='ALLOW')")


def test_the_auditor_runs_in_the_copy(study):
    out, calls = study(*REVIEW)
    assert out.returncode == 0, out.stderr
    [review] = [c for c in calls if "run --rm" in c]
    assert review.startswith("compose -p sentinel-sectest ")


@pytest.mark.parametrize("name", ["sentinel", "sentinel-sectest-other"])
def test_a_folder_of_another_stack_is_refused(study, name):
    out, calls = study(*REVIEW, name=name)
    assert out.returncode != 0 and "SECTEST_STACK" in out.stderr
    assert not calls


def test_a_port_that_belongs_to_something_else_is_refused(study):
    """Otherwise a test talks to another program, and one for an open hole can pass."""
    out, _ = study(*REVIEW, published="22100")
    assert out.returncode != 0 and "18100" in out.stderr


@pytest.mark.parametrize("settings", [{"SECTEST_PROJECT": "sentinel"}, {"SECTEST_PROJECT": "other"}, {"SECTEST_PORTS": "0"}])
def test_the_normal_names_and_ports_are_refused(study, settings):
    out, calls = study(*REVIEW, **settings)
    assert out.returncode != 0 and not calls


def test_cleanup_names_its_project_whatever_the_shell_says(study):
    """COMPOSE_PROJECT_NAME wins over the name in compose.yaml, and cleanup deletes volumes."""
    out, calls = study("bash", "cleanup.sh", study.copy, COMPOSE_PROJECT_NAME="sentinel")
    assert calls, out.stderr
    assert all(c.startswith("compose -p sentinel-sectest ") for c in calls if c.startswith("compose"))


def test_cleanup_refuses_the_normal_stack(study):
    out, calls = study("bash", "cleanup.sh", study.copy, name="sentinel")
    assert out.returncode != 0 and not calls
    assert study.copy.exists()
