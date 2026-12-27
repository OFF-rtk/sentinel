"""Tests for the board helper. A fake `gh` answers, so nothing reaches GitHub."""
import json
import re
from pathlib import Path

import pytest

import board

PLUGIN = Path(__file__).resolve().parent.parent
ROOT = PLUGIN.parents[2]
TOKEN = "gho_fake_token_for_tests"
STATUSES = ("Todo", "In progress", "Needs input", "Testing", "QA", "Production verification", "Done")


class FakeGh:
    """Stands in for board.run: records each call and answers like gh would."""

    def __init__(self, active="OFF-rtk", status="In progress", on_board=True, bot_login=True,
                 board_exists=True, statuses=STATUSES, writable=True):
        self.calls, self.active, self.status = [], active, status
        self.on_board, self.bot_login = on_board, bot_login
        self.board_exists, self.statuses, self.writable = board_exists, statuses, writable

    def __call__(self, args, token=None):
        self.calls.append((args, token))
        if args[:2] == ["auth", "status"]:
            accounts = [{"login": self.active, "active": True}, {"login": "OFF-rtk-bot", "active": False}]
            return json.dumps({"hosts": {"github.com": accounts}})
        if args[:2] == ["auth", "token"]:
            if not self.bot_login:
                raise board.BoardError("no oauth token found")
            return TOKEN + "\n"
        if args[:2] == ["project", "item-edit"]:
            return ""
        if args[:2] == ["project", "item-add"]:
            return json.dumps({"id": "NEW-ITEM", "title": "x"})
        project = {"id": "PROJECT", "title": "Sentinel", "viewerCanUpdate": self.writable, "field": {
            "id": "FIELD", "options": [{"id": f"opt-{name}", "name": name} for name in self.statuses]}}
        if not self.board_exists:
            return json.dumps({"data": {"user": {"projectV2": None}, "repository": {"issue": None}}})
        if any("items(" in a for a in args):
            second = any("NEXT" in a for a in args)
            project["items"] = {
                "pageInfo": {"hasNextPage": not second, "endCursor": "NEXT"},
                "nodes": [self.card(4, "Todo")] if second else [self.card(3, self.status), self.card(1, "QA")]}
            return json.dumps({"data": {"user": {"projectV2": project}}})
        items = [{"id": "OTHER", "project": {"id": "ANOTHER-BOARD"}, "status": None}]
        if self.on_board:
            items.append({"id": "ITEM", "project": {"id": "PROJECT"}, "status": {"name": self.status}})
        return json.dumps({"data": {"user": {"projectV2": project},
                                    "repository": {"issue": {"projectItems": {"nodes": items}}}}})

    @staticmethod
    def card(number, status):
        return {"status": {"name": status}, "content": {
            "number": number, "title": f"Issue {number}", "assignees": {"nodes": [{"login": "OFF-rtk-bot"}]}}}


@pytest.fixture(autouse=True)
def setting(tmp_path, monkeypatch):
    """A config.json of the test's own, with board 7. Returns a function that rewrites it."""
    path = tmp_path / "config.json"
    monkeypatch.setattr(board, "CONFIG", path)
    path.write_text('{"board_number": 7}')
    return path.write_text


@pytest.fixture
def gh(monkeypatch):
    def install(**options):
        fake = FakeGh(**options)
        monkeypatch.setattr(board, "run", fake)
        return fake
    return install


def edits(fake):
    return [args for args, _ in fake.calls if args[:2] == ["project", "item-edit"]]


def test_move_edits_the_card_of_that_issue(gh, capsys):
    fake = gh()
    assert board.main(["move", "3", "QA"]) == 0
    [args] = edits(fake)
    assert args[2:] == ["--id", "ITEM", "--project-id", "PROJECT", "--field-id", "FIELD",
                        "--single-select-option-id", "opt-QA"]
    assert "In progress -> QA" in capsys.readouterr().out


def test_status_name_ignores_case(gh):
    fake = gh()
    assert board.main(["move", "3", "needs INPUT"]) == 0
    assert "opt-Needs input" in edits(fake)[0]


def test_unknown_status_moves_nothing_and_lists_the_real_ones(gh, capsys):
    fake = gh()
    assert board.main(["move", "3", "Finished"]) == 1
    assert not edits(fake)
    assert "Production verification" in capsys.readouterr().err


def test_issue_without_a_card_is_an_error(gh, capsys):
    fake = gh(on_board=False)
    assert board.main(["move", "3", "QA"]) == 1
    assert not edits(fake)
    assert "no card" in capsys.readouterr().err


def test_every_github_call_is_made_as_the_bot(gh):
    fake = gh()
    assert board.main(["move", "3", "QA"]) == 0 and board.main(["show"]) == 0
    assert all(token == TOKEN for args, token in fake.calls if args[0] != "auth")


@pytest.mark.parametrize("command", [["move", "3", "QA"], ["show"]])
def test_stops_when_off_rtk_is_not_the_active_account(gh, capsys, command):
    fake = gh(active="another-account")
    assert board.main(command) == 1
    assert [args[:2] for args, _ in fake.calls] == [["auth", "status"]]
    assert "active" in capsys.readouterr().err


def test_stops_when_the_bot_is_not_logged_in(gh):
    fake = gh(bot_login=False)
    assert board.main(["move", "3", "QA"]) == 1
    assert not edits(fake)


def test_show_groups_every_page_by_status(gh, capsys):
    gh()
    assert board.main(["show"]) == 0
    out = capsys.readouterr().out
    assert out.index("Todo") < out.index("#4") < out.index("In progress") < out.index("#3") < out.index("#1")
    assert "OFF-rtk-bot" in out


def test_the_token_is_never_printed(gh, capsys, monkeypatch):
    fake = gh()

    def failing(args, token=None):
        if args[:2] == ["project", "item-edit"]:
            raise board.BoardError(f"gh failed with {TOKEN}")
        return fake(args, token)

    monkeypatch.setattr(board, "run", failing)
    assert board.main(["move", "3", "QA"]) == 1
    captured = capsys.readouterr()
    assert TOKEN not in captured.out + captured.err


def test_a_token_in_the_environment_cannot_hide_the_active_account(monkeypatch):
    monkeypatch.setenv("GH_TOKEN", "someone-else")
    monkeypatch.setenv("GITHUB_TOKEN", "someone-else")
    assert not {"GH_TOKEN", "GITHUB_TOKEN"} & set(board.environment(None))
    assert board.environment(TOKEN)["GH_TOKEN"] == TOKEN


# --- The one setting ----------------------------------------------------------------------------------------------------

COMMANDS = [["show"], ["check"], ["move", "3", "QA"], ["add", "3"]]


@pytest.mark.parametrize("command", COMMANDS)
@pytest.mark.parametrize("text", ['{"board_number": null}', "{}", '{"board_number": "7"}', '{"board_number": 0}',
                                  '{"board_number": true}', "[]", "not json"])
def test_without_a_board_number_nothing_is_called_and_the_message_says_what_to_do(gh, setting, capsys, command, text):
    setting(text)
    fake = gh()
    assert board.main(command) == 1
    assert fake.calls == []
    message = capsys.readouterr().err
    assert "board_number" in message and "config.json" in message and "sdlc.md" in message
    assert "Traceback" not in message


def test_a_missing_settings_file_gives_the_same_message(gh, monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(board, "CONFIG", tmp_path / "gone.json")
    fake = gh()
    assert board.main(["show"]) == 1
    assert fake.calls == [] and "board_number" in capsys.readouterr().err


@pytest.mark.parametrize("command", COMMANDS)
def test_the_number_in_the_setting_is_the_one_used(gh, command):
    fake = gh()
    assert board.main(command) == 0
    assert any("board=7" in args or args[:3] == ["project", "item-add", "7"] for args, _ in fake.calls)


def test_the_real_settings_file_has_that_one_setting():
    settings = json.loads((PLUGIN / "config.json").read_text(encoding="utf-8"))
    assert set(settings) == {"board_number"}
    assert settings["board_number"] is None or settings["board_number"] > 0


def test_the_number_is_written_nowhere_else():
    for path in [*PLUGIN.glob("skills/*/SKILL.md"), *PLUGIN.glob("scripts/*.py")]:
        assert not re.search(r"project item-add \d|BOARD = \d", path.read_text(encoding="utf-8")), path


# --- add and check ------------------------------------------------------------------------------------------------------

def test_every_call_is_about_the_sentinel_repo(gh):
    fake = gh()
    assert board.main(["move", "3", "QA"]) == 0 and board.main(["add", "3"]) == 0
    text = json.dumps(fake.calls)
    assert "repo=sentinel" in text and "OFF-rtk/sentinel/issues/3" in text


def test_add_puts_a_new_card_in_todo(gh, capsys):
    fake = gh()
    assert board.main(["add", "3"]) == 0
    [args] = edits(fake)
    assert args[2:] == ["--id", "NEW-ITEM", "--project-id", "PROJECT", "--field-id", "FIELD",
                        "--single-select-option-id", "opt-Todo"]
    assert "Todo" in capsys.readouterr().out


def test_add_with_an_unknown_status_adds_nothing(gh):
    fake = gh()
    assert board.main(["add", "3", "Finished"]) == 1
    assert not [args for args, _ in fake.calls if args[0] == "project"]


def test_check_passes_on_the_right_board(gh, capsys):
    fake = gh()
    assert board.main(["check"]) == 0
    assert not [args for args, _ in fake.calls if args[0] == "project"], "check only reads"
    assert "ready" in capsys.readouterr().out


@pytest.mark.parametrize("options, problem", [
    ({"statuses": ("Todo", "In Progress", "Done")}, "Needs input"),
    ({"statuses": (*STATUSES, "Later")}, "Later"),
    ({"statuses": STATUSES[::-1]}, "order"),
    ({"writable": False}, "Write"),
])
def test_check_names_what_is_wrong_with_the_board(gh, capsys, options, problem):
    gh(**options)
    assert board.main(["check"]) == 1
    assert problem in capsys.readouterr().err


@pytest.mark.parametrize("command", COMMANDS)
def test_a_board_the_bot_cannot_see_is_a_clear_error(gh, capsys, command):
    gh(board_exists=False)
    assert board.main(command) == 1
    message = capsys.readouterr().err
    assert "board 7" in message and "OFF-rtk-bot" in message


def test_the_statuses_are_the_ones_in_sdlc_md():
    table = re.search(r"### The board.*?(?=\n### |\n## |\Z)", (ROOT / ".claude/sdlc.md").read_text(encoding="utf-8"), re.S)
    assert table, "sdlc.md has no board section"
    assert tuple(re.findall(r"^\| ([A-Z][\w ]+?) \|", table[0], re.M))[1:] == STATUSES == board.STATUSES


@pytest.mark.parametrize("command", COMMANDS)
def test_github_s_own_not_found_answer_is_explained_too(gh, monkeypatch, capsys, command):
    """What gh really says for a wrong number or a board the bot cannot see (tried on 2026-12-27)."""
    fake = gh()

    def failing(args, token=None):
        if args[:2] == ["api", "graphql"]:
            raise board.BoardError("gh: Could not resolve to a ProjectV2 with the number 7.")
        return fake(args, token)

    monkeypatch.setattr(board, "run", failing)
    assert board.main(command) == 1
    assert "board 7" in (message := capsys.readouterr().err) and "OFF-rtk-bot" in message
