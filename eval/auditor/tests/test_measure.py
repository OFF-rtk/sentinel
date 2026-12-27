"""One command measures any version, with fixed answers unless --real is given (FR-002). No model is ever asked here."""

import json
import re
import subprocess
import threading
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

import cases as tool
import measure
from conftest import REPO

ALL = tool.load_all()  # the known cases, then the held-out ones


def lines_of(folder):
    return [json.loads(row) for path in folder.glob("*.jsonl") for row in path.read_text().splitlines()]


@pytest.fixture(scope="module")
def both(tmp_path_factory):
    """The old review and today's, on all cases, with a key in the environment that must not be used."""
    folder = tmp_path_factory.mktemp("both")
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("GROQ_API_KEY", "a-key-that-must-not-be-used")
        # As if nobody had confirmed a label, whatever the files say
        patch.setattr(tool, "load_all", lambda: {name: replace(case, status="proposed") for name, case in ALL.items()})
        path = measure.main(["--versions", "v2.1", ".", "--out", str(folder)])
    return lines_of(folder), path


def test_both_versions_review_the_same_cases(both):
    lines, _ = both
    for version in ("v2.1", "this folder"):
        mine = [row for row in lines if row["version"] == version]
        assert sorted(row["case"] for row in mine) == sorted(ALL)
        assert all(row["record"] == tool.fingerprint(ALL[row["case"]].record) for row in mine)
        assert not [row for row in mine if row["outcome"] == "FAILED"]
        assert len({row["outcome"] for row in mine}) >= 2


def test_the_commit_of_each_version_is_noted(both):
    tag = subprocess.run(["git", "rev-parse", "v2.1^{commit}"], cwd=REPO, capture_output=True, text=True).stdout.strip()
    commits = {row["version"]: row["commit"] for row in both[0]}
    assert commits["v2.1"] == tag
    assert re.match(r"[0-9a-f]{40}", commits["this folder"])


def test_the_old_code_itself_ran(both):
    """v2.1 takes an answer it can't read for a BLOCK; today such a case waits for a person (issue 24)."""
    for version, outcome in (("v2.1", "BLOCK"), ("this folder", "PERSON")):
        unreadable = [row for row in both[0] if row["version"] == version and row["calls"] and "no JSON" in row["calls"][-1]["text"]]
        assert unreadable
        assert {row["outcome"] for row in unreadable} == {outcome}


def test_the_new_review_asks_in_its_own_way(both):
    """Issue 27: one call for a plain case, two at most, and never the ended models."""
    mine = [row for row in both[0] if row["version"] == "this folder"]
    assert {len(row["calls"]) for row in mine} == {0, 1, 2}
    assert {call["model"] for row in mine for call in row["calls"]} == {"openai/gpt-oss-20b", "openai/gpt-oss-120b"}
    assert all(row["reason"].startswith("STD-00: ") for row in mine if row["word"])


def test_the_review_of_issue_24_still_runs(tmp_path):
    """Built with LangChain, stored in Postgres: between v2.1 and today."""
    if measure.git("cat-file", "-e", "f011982^{commit}") is None:
        pytest.skip("this copy of the repo doesn't hold that commit")
    measure.main(["--versions", "f011982", "--only", *CHOSEN, "--out", str(tmp_path)])
    assert {call["model"] for row in lines_of(tmp_path) for call in row["calls"]} >= {"llama-3.1-8b-instant"}


def test_the_report_of_fixed_answers_says_so_everywhere(both):
    _, path = both
    assert path.name.startswith("NOT-A-MEASUREMENT")
    text = path.read_text()
    first = text.splitlines()[0]
    assert "NOT A MEASUREMENT" in first and "not confirmed" in first
    for part in ("v2.1", "this folder", "llama-3.1-8b-instant", "Agrees with", "Cost of a review", "Time of a review", "## NOT A MEASUREMENT: Every miss"):
        assert part in text, part


def test_no_model_was_asked_although_there_was_a_key(both):
    assert {row["answers"] for row in both[0]} == {"fixed"}
    assert "must-not-be-used" not in json.dumps(both[0])


def test_five_runs(tmp_path):
    chosen = list(ALL)[:3]
    measure.main(["--versions", ".", "--runs", "5", "--only", *chosen, "--out", str(tmp_path)])
    assert sorted((row["case"], row["run"]) for row in lines_of(tmp_path)) == sorted((c, n) for c in chosen for n in range(1, 6))


@pytest.mark.parametrize("arguments, words", [
    (["--versions", ".", "--real"], "GROQ_API_KEY"),
    (["--versions", "no-such-version"], "no-such-version"),
    (["--versions", ".", "--only", "no-such-case"], "no-such-case"),
])
def test_what_cannot_be_measured_stops_with_a_reason(tmp_path, monkeypatch, arguments, words):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    with pytest.raises(SystemExit, match=words):
        measure.main([*arguments, "--out", str(tmp_path)])
    assert not list(tmp_path.iterdir())


# --- The path to a real provider, tried against a server on this computer

@pytest.fixture
def provider(monkeypatch):
    seen = []

    class Answer(BaseHTTPRequestHandler):
        def do_POST(self):
            asked = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            seen.append((asked["model"], self.headers["Authorization"]))
            status = 500 if provider.broken else 400 if provider.refuses else 200
            verdict = '["travel"]' if "Triage" in str(asked["messages"]) else f'{{"decision": "ALLOW", "confidence": {provider.confidence}, "reasoning": "r"}}'
            if "response_format" in asked:
                provider.forms.append(asked["response_format"])
                verdict = '{"decision": "ALLOW", "policies": ["STD-00"], "reason": "r"}'
            body = json.dumps({"id": "1", "object": "chat.completion", "created": 1, "model": asked["model"],
                               "choices": [{"index": 0, "finish_reason": provider.finish, "message": {"role": "assistant", "content": verdict}}],
                               "usage": {"prompt_tokens": 100, "completion_tokens": 10, "total_tokens": 110}}).encode()
            if provider.refuses:
                body = json.dumps({"error": {"message": provider.refuses, "type": "invalid_request_error", "failed_generation": "{"}}).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_):
            pass

    server = HTTPServer(("127.0.0.1", 0), Answer)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    monkeypatch.setenv("AUDITOR_EVAL_TEST_SERVER", f"http://127.0.0.1:{server.server_port}")
    provider.broken, provider.refuses, provider.finish = False, "", "stop"
    provider.confidence, provider.forms = 95, []
    provider.seen = seen
    yield provider
    server.shutdown()


CHOSEN = [c.id for c in ALL.values() if c.record["sentinel_analysis"]["decision"] == "BLOCK"][:2]
REAL = ["--versions", "v2.1", "--real", "--only", *CHOSEN]


def test_real_answers_are_saved_once(provider, tmp_path):
    arguments = [*REAL, "--model", "llama-3.1-8b-instant=openai/gpt-oss-20b", "--out", str(tmp_path)]
    path = measure.main(arguments)
    assert [model for model, _ in provider.seen] == ["openai/gpt-oss-20b"] * 4
    rows = lines_of(tmp_path)
    assert [(row["outcome"], row["calls"][0]["input"], row["calls"][0]["output"]) for row in rows] == [("ALLOW", 100, 10)] * 2
    assert "in place of llama-3.1-8b-instant" in path.read_text()
    assert path.read_text().startswith("# NOT A MEASUREMENT")  # this server is not Groq
    assert "test-key" not in path.read_text() + json.dumps(rows)

    measure.main(arguments)
    assert len(provider.seen) == 4  # nothing was missing, so nothing was asked


def test_the_new_review_is_asked_for_real_too(provider, tmp_path):
    measure.main(["--versions", ".", "--real", "--only", *CHOSEN, "--model", "openai/gpt-oss-120b=another/model", "--out", str(tmp_path)])
    rows = lines_of(tmp_path)
    assert [(row["outcome"], row["reason"]) for row in rows] == [("ALLOW", "STD-00: r")] * 2
    assert [(c["input"], c["output"], c["finish"]) for row in rows for c in row["calls"]] == [(100, 10, "stop")] * len(provider.seen)
    assert {model for model, _ in provider.seen} <= {"openai/gpt-oss-20b", "another/model"}
    assert all(form["json_schema"]["strict"] for form in provider.forms) and provider.forms


def test_answers_of_different_models_never_mix(provider, tmp_path):
    """The same two models the other way round, and each of them alone, are four different measurements."""
    small, large = "llama-3.1-8b-instant", "llama-3.3-70b-versatile"
    provider.confidence = 50  # so that the large model is asked too
    swaps = [{small: "x", large: "y"}, {small: "y", large: "x"}, {small: "x"}, {large: "x"}]
    for swap in swaps:
        before = len(provider.seen)
        measure.main([*REAL, *(a for old, new in swap.items() for a in ("--model", f"{old}={new}")), "--out", str(tmp_path)])
        assert {model for model, _ in provider.seen[before:]} == {swap.get(small, small), swap.get(large, large)}
    before = len(provider.seen)
    measure.main([*REAL, "--model", f"{large}=y", "--model", f"{small}=x", "--out", str(tmp_path)])
    assert len(provider.seen) == before  # only the order on the command line differs


def test_a_cut_off_answer_is_saved_as_cut_off(provider, tmp_path):
    provider.finish = "length"
    text = measure.main([*REAL, "--out", str(tmp_path)]).read_text()
    assert {call["finish"] for row in lines_of(tmp_path) for call in row["calls"]} == {"length"}
    assert "2 of 2" in next(r for r in text.splitlines() if r.startswith("| Reviews with an answer that was cut off"))


@pytest.mark.parametrize("version", ["v2.1", "."])
def test_a_provider_that_fails_is_not_measured_as_an_answer(provider, tmp_path, version):
    arguments = ["--versions", version, *REAL[2:], "--out", str(tmp_path)]
    provider.broken = True
    with pytest.raises(SystemExit, match="2 reviews are missing"):
        measure.main(arguments)
    assert lines_of(tmp_path) == []

    provider.broken = False
    measure.main(arguments)
    assert len(lines_of(tmp_path)) == 2


def test_a_form_that_the_provider_refuses_is_a_failure_of_the_model(provider, tmp_path):
    provider.refuses = "Generated JSON does not match the expected schema."
    measure.main(["--versions", ".", "--real", "--only", *CHOSEN, "--out", str(tmp_path)])
    rows = lines_of(tmp_path)
    assert [row["outcome"] for row in rows] == ["PERSON"] * 2
    assert {(call["finish"], call["text"]) for row in rows for call in row["calls"]} == {("refused", "{")}
    assert all(row["calls"][-1]["model"] == "openai/gpt-oss-120b" for row in rows)


def test_a_report_can_be_made_again_without_a_key(provider, tmp_path, monkeypatch):
    path = measure.main([*REAL, "--out", str(tmp_path)])
    text = path.read_text()
    path.unlink()
    monkeypatch.delenv("GROQ_API_KEY")
    again = measure.main(["--report", *map(str, tmp_path.glob("*.jsonl")), "--out", str(tmp_path)])
    assert again.read_text() == text
