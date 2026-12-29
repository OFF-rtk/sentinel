"""What is written down is what the engine does (FR-009, US3.4)."""

import json
import re

import pytest

from conftest import REPO
from tests.v1.helpers import Visit, word
from v1 import saved_copy
from v1.errors import ERRORS

pytestmark = [pytest.mark.usefixtures("local_stack"), pytest.mark.integration]

DOCS = REPO / "docs" / "api"
README, ERROR_LIST, SETTINGS = ((DOCS / name).read_text() for name in ("README.md", "errors.md", "settings.md"))


def test_the_saved_copy_is_the_contract():
    """Changed on purpose? Run `.venv/bin/python -m v1.saved_copy` in engine/, and say in the PR what an app has to change."""
    assert saved_copy.FILE == DOCS / "openapi.v1.json"
    assert saved_copy.FILE.read_text() == saved_copy.text()


@pytest.mark.parametrize("change", ["a new field that is needed", "a field less", "another word", "an address less"])
def test_a_changed_contract_does_not_match(change):
    contract = json.loads(saved_copy.text())
    form = contract["components"]["schemas"]
    if change == "a new field that is needed":
        form["Question"]["required"].append("reason")
    elif change == "a field less":
        del form["Answer"]["properties"]["reference"]
    elif change == "another word":
        form["Role"]["enum"][0] = "client"
    else:
        del contract["paths"]["/v1/outcomes"]
    assert saved_copy.written(contract) != saved_copy.FILE.read_text()


def test_a_change_in_the_code_reaches_the_copy(monkeypatch):
    """The copy is made from the forms that the addresses really use."""
    paths = json.loads(saved_copy.text())["paths"]
    assert set(paths) == {"/v1/sessions", "/v1/sessions/{session}/behaviour", "/v1/sessions/{session}/sentence", "/v1/decisions", "/v1/outcomes", "/v1/users/{user}"}
    for name, path in paths.items():
        [(method, address)] = path.items()
        assert (method == "delete") == (name == "/v1/users/{user}") != ("requestBody" in address) and {"401", "422", "429", "503"} <= set(address["responses"])
        assert "HTTPValidationError" not in str(path)


def test_the_list_of_errors_is_complete():
    listed = dict(re.findall(r'^\| <a id="(\w+)"></a>`\1` \| ([\d, ]+) \|', ERROR_LIST, re.M))
    assert {word: str(status) for word, (status, _) in ERRORS.items()} == {word: status.split(",")[0] for word, status in listed.items()}


def test_every_word_of_an_answer_is_explained():
    from v1.forms import Missing, Reason
    for kind, words in (("reasons", Reason), ("missing", Missing)):
        table = README.split(f"| `{kind}` | |")[1].split("\n\n")[0]
        assert set(re.findall(r"`(\w+)`", "".join(row.split("|")[1] for row in table.splitlines()[2:]))) == {w.value for w in words}


def test_the_examples_work_in_their_order(shop):
    """Each block of the page is sent as it stands there."""
    shop.use(json.loads((DOCS / "settings.example.json").read_text()))
    blocks = re.findall(r"^```json (request|answer) (.*?)\n(.*?)^```", README, re.M | re.S)
    session, reply, sent = None, None, []
    for kind, head, text in blocks:
        body = json.loads(text.replace("{session}", session or ""))
        if kind == "answer":
            real = reply.json()
            assert reply.status_code == int(head) and real.keys() == body.keys()
            assert {k: v for k, v in body.items() if k not in ("session", "reference", "counts_until")}.items() <= real.items()
            continue
        path = head.split()[1].replace("{session}", session or "")
        reply = shop.post(path, body, key=shop.test_key if "test_answer" in body else None)
        assert reply.is_success, (head, reply.text)
        sent.append(path)
        session = reply.json().get("session", session) if path == "/v1/sessions" else session
    assert len(sent) == 7 and reply.json()["decision"] == "block"


def test_the_example_settings_are_those_on_the_page(shop):
    [text] = re.findall(r"^```json\n(.*?)^```", SETTINGS, re.M | re.S)
    assert shop.use(json.loads(text)) > 1
    example = json.loads((DOCS / "settings.example.json").read_text())["actions"]
    assert json.loads(text)["actions"].items() <= example.items()


def test_the_example_error_is_a_real_one(shop):
    [text] = re.findall(r"^```json\n(.*?)^```", ERROR_LIST, re.M | re.S)
    visit = Visit(shop, "u-1")
    question = visit.question()
    question["client"]["address"] = "nowhere"
    reply = shop.post("/v1/decisions", question)
    assert word(reply) == (422, "bad_value") and reply.json() == json.loads(text)
