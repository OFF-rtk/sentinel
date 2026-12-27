"""Measures any version of the auditor's review on the cases in cases/ and held-out/. See README.md.

    python eval/auditor/measure.py                                  fixed answers, v2.1 and this folder. Not a measurement
    python eval/auditor/measure.py --real --runs 5                  asks Groq; needs GROQ_API_KEY, and costs money
    python eval/auditor/measure.py --report eval/auditor/results/*.jsonl    the report again, without a key
"""

import argparse
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

import cases as case_files
import report

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
CODE = "auditor/api"
THIS_FOLDER = "this folder"


def git(*arguments: str) -> bytes | None:
    done = subprocess.run(["git", *arguments], cwd=REPO, capture_output=True)
    return done.stdout if done.returncode == 0 else None


def copy_of(version: str, to: Path) -> tuple[str, bool]:
    """Puts the auditor's code of a version into a folder. Returns its commit, and whether it has changes that no commit holds."""
    if version == ".":
        shutil.copytree(REPO / CODE, to, ignore=shutil.ignore_patterns(".*", "venv", "tests", "__pycache__"))
        commit = git("rev-parse", "HEAD")
        return (commit or b"unknown").decode().strip(), bool(git("status", "--porcelain", "--", CODE))
    commit = git("rev-parse", "--verify", "--quiet", f"{version}^{{commit}}")
    packed = commit and git("archive", commit.decode().strip(), CODE)
    if not commit or not packed:
        sys.exit(f"There is no version {version!r} with a folder {CODE}. For v2.1: git fetch origin tag v2.1")
    with tarfile.open(fileobj=io.BytesIO(packed)) as archive:
        archive.extractall(to.parent, filter="data")
    (to.parent / CODE).rename(to)
    return commit.decode().strip(), False


def read(paths: list[Path]) -> list[dict]:
    return [json.loads(line) for path in paths for line in path.read_text().splitlines()]


def run_version(version: str, chosen: dict, given: argparse.Namespace, answers: str) -> tuple[Path, int]:
    """Reviews what isn't in the version's file yet. Returns the file, and how many reviews are still missing."""
    name = THIS_FOLDER if version == "." else version
    server = os.environ.get("AUDITOR_EVAL_TEST_SERVER", "") if given.real else ""
    with tempfile.TemporaryDirectory(prefix="auditor-eval-") as folder:
        code = Path(folder) / "code"
        commit, changed = copy_of(version, code)
        if changed and answers == "groq":
            sys.exit(f"{CODE} has changes that are not committed. A number needs a commit: commit first")
        # One file per version, commit and choice of models, each with the model it replaces, so that their answers never mix (P-049)
        parts = [name, commit[:12], *(f"{new} for {old}" for old, new in sorted(given.model.items()))]
        mark = "" if answers == "groq" else "NOT-A-MEASUREMENT-"
        path = given.out / f"{mark}{re.sub(r'[^A-Za-z0-9.]+', '-', '-'.join(parts))}.jsonl"
        given.out.mkdir(parents=True, exist_ok=True)
        if answers == "fixed":
            path.unlink(missing_ok=True)  # it takes seconds, and the code may have changed

        def missing() -> list[tuple[int, str]]:
            have = {(row["run"], row["case"], row["record"]) for row in read([path] if path.exists() else [])}
            return [(run, c.id) for run in range(1, given.runs + 1) for c in chosen.values()
                    if (run, c.id, case_files.fingerprint(c.record)) not in have]

        for run in sorted({run for run, _ in missing()}):
            job = {"code": str(code), "out": str(path), "run": run, "answers": answers, "server": server, "models": given.model,
                   "line": {"version": name, "commit": commit + (" with changes" if changed else ""), "answers": answers, "models": given.model},
                   "todo": [{"case": c, "record": chosen[c].record, "fingerprint": case_files.fingerprint(chosen[c].record)}
                            for r, c in missing() if r == run]}
            # Both versions put the policies they found in the order of a set, which changes from start to start. With the run's
            # number as the seed, five runs see different orders, and the same five every time.
            passed_on = ("PATH", "HOME", "HF_HOME", "EMBEDDING_MODEL", *(["GROQ_API_KEY"] if given.real else []))
            environment = {k: os.environ[k] for k in passed_on if k in os.environ}
            done = subprocess.run([sys.executable, str(HERE / "worker.py")], input=json.dumps(job), text=True, stderr=subprocess.PIPE,
                                  cwd=folder, env=environment | {"PYTHONHASHSEED": str(run), "PYTHONDONTWRITEBYTECODE": "1"})
            print(done.stderr[-2000:], file=sys.stderr, end="")
            if done.returncode:
                break
        return path, len(missing())


def swap(text: str) -> tuple[str, str]:
    old, _, new = text.partition("=")
    if not old or not new:
        raise argparse.ArgumentTypeError("write OLD=NEW")
    return old, new


def main(arguments: list[str] | None = None) -> Path:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--versions", nargs="+", default=["v2.1", "."], help="git tags or commits; . is this folder")
    parser.add_argument("--runs", type=int, default=1, help="how often each case is reviewed")
    parser.add_argument("--only", nargs="+", metavar="CASE", help="ids of cases; without it, all")
    parser.add_argument("--real", action="store_true", help="ask Groq. Without it the answers are fixed")
    parser.add_argument("--model", action="append", type=swap, default=[], metavar="OLD=NEW", help="ask NEW wherever the code asks OLD")
    parser.add_argument("--out", type=Path, help="folder for answers and report")
    parser.add_argument("--report", nargs="+", type=Path, metavar="FILE", help="only make the report, from saved answers")
    given = parser.parse_args(arguments)
    given.model = dict(given.model)
    given.out = given.out or HERE / ("results" if given.real or given.report else "out")
    known = case_files.load_all()

    if given.report:
        return write_report(given.report, known, given.out)
    if given.real and not os.environ.get("GROQ_API_KEY"):
        sys.exit("--real needs GROQ_API_KEY. Without --real the tool runs on fixed answers, which measure nothing")
    unknown = [name for name in given.only or [] if name not in known]
    if unknown:
        sys.exit(f"There is no case called {', '.join(unknown)}")
    chosen = {name: known[name] for name in given.only or known}
    answers = "fixed" if not given.real else "test server" if os.environ.get("AUDITOR_EVAL_TEST_SERVER") else "groq"

    paths, missing = [], 0
    for version in given.versions:
        path, left = run_version(version, chosen, given, answers)
        paths.append(path)
        missing += left
    if missing:
        sys.exit(f"{missing} reviews are missing. What was answered is saved; run the same command again for the rest")
    return write_report(paths, known, given.out)


def write_report(paths: list[Path], known: dict, folder: Path) -> Path:
    lines = read(paths)
    path = folder / ("report.md" if report.is_measurement(lines) else "NOT-A-MEASUREMENT-report.md")
    path.write_text(report.write(lines, known))
    print(f"{path.read_text().splitlines()[0]}\n\nThe report: {path}")
    return path


if __name__ == "__main__":
    main()
