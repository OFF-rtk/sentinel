"""Tests for the citation check, against a small throwaway repository."""
import subprocess

import pytest

import check_citations

GOOD = """# Trace brief
## Scope traced
- src
## Entry points
- src/app.js:1, .github/workflows/ci.yml:2, the root README.md:1 and Dockerfile:2
## Behaviour today
- It starts at src/app.js:2-3
## Completeness claims
- Only place: `git grep -n start`
## Not verifiable locally
none
## Open questions
none
"""


@pytest.fixture(scope="module")
def repo(tmp_path_factory):
    root = tmp_path_factory.mktemp("repo")
    files = {"src/app.js": "1\n2\n3\n", ".github/workflows/ci.yml": "a\nb\n", "README.md": "x\n",
             "docs/README.md": "y\n", "docs/system.mmd": "a\n", "db/001_init.sql": "a\nb\n",
             "engine/.coveragerc": "a\n", "compose.yaml": "a\nb\n", "auditor/dashboard/app/investigate/[id]/page.tsx": "a\nb\n", "a/same.py": "x\n", "b/same.py": "x\n", "Dockerfile": "FROM x\nRUN y\n"}
    for name, body in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(body)
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    subprocess.run(["git", "-C", str(root), "add", "."], check=True, capture_output=True)
    return root


def check(repo, text):
    brief = repo / "research.md"
    brief.write_text(text, encoding="utf-8")
    return check_citations.main([str(brief), "--repo", str(repo)])


def test_a_good_brief_passes(repo):
    assert check(repo, GOOD) == 0


@pytest.mark.parametrize("old, new, problem", [
    ("src/app.js:2-3", "src/app.js:9", "3 lines"),
    ("src/app.js:2-3", "src/gone.js:1", "no tracked file"),
    ("src/app.js:2-3", "same.py:1", "ambiguous"),
    ("- It starts at", "- It also stops\n- It starts at", "without a `path:line` citation"),
    ("`git grep -n start`", "trust me", "no search stated"),
    ("## Open questions\nnone\n", "", "Missing required section"),
])
def test_each_kind_of_problem_is_reported(repo, capsys, old, new, problem):
    assert check(repo, GOOD.replace(old, new)) == 1
    assert problem in capsys.readouterr().out


def test_a_missing_brief_is_not_a_pass(repo):
    assert check_citations.main([str(repo / "nope.md"), "--repo", str(repo)]) == 2


@pytest.mark.parametrize("citation", ["docs/system.mmd:1", "db/001_init.sql:2", "engine/.coveragerc:1", "compose.yaml:1-2",
                                      "auditor/dashboard/app/investigate/[id]/page.tsx:2", "[id]/page.tsx:1"])
def test_the_kinds_of_file_this_repo_has_can_be_cited(repo, capsys, citation):
    """Checked twice: a citation the script does not recognise would pass a wrong line without a word."""
    assert check(repo, GOOD.replace("src/app.js:2-3", citation)) == 0
    wrong = citation.rpartition(":")[0] + ":99"
    assert check(repo, GOOD.replace("src/app.js:2-3", f"{wrong}, and src/app.js:1")) == 1
    assert "out of range" in capsys.readouterr().out
