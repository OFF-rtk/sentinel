"""Reads the Sentinel board and moves an issue's card, always as OFF-rtk-bot (.claude/sdlc.md, Tooling).

  python3 .claude/skills/sentinel-sdlc/scripts/board.py check                  is the board set up right?
  python3 .claude/skills/sentinel-sdlc/scripts/board.py show
  python3 .claude/skills/sentinel-sdlc/scripts/board.py add 3                  a new card, in Todo
  python3 .claude/skills/sentinel-sdlc/scripts/board.py move 3 "In progress"

The board's number is `board_number` in config.json, next to this folder, and nowhere else. It looks ids up by name on
every run, so a renamed or recreated column gives an error instead of a wrong move.
"""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

DEVELOPER, BOT = "OFF-rtk", "OFF-rtk-bot"
REPO = "sentinel"
CONFIG = Path(__file__).resolve().parent.parent / "config.json"
STATUSES = ("Todo", "In progress", "Needs input", "Testing", "QA", "Production verification", "Done")

STATUS_FIELD = 'id field(name: "Status") { ... on ProjectV2SingleSelectField { id options { id name } } }'
CARD_STATUS = 'status: fieldValueByName(name: "Status") { ... on ProjectV2ItemFieldSingleSelectValue { name } }'
FIND_BOARD = f"""query($owner: String!, $board: Int!) {{
  user(login: $owner) {{ projectV2(number: $board) {{ title viewerCanUpdate {STATUS_FIELD} }} }}
}}"""
FIND_CARD = f"""query($owner: String!, $repo: String!, $board: Int!, $issue: Int!) {{
  user(login: $owner) {{ projectV2(number: $board) {{ {STATUS_FIELD} }} }}
  repository(owner: $owner, name: $repo) {{ issue(number: $issue) {{
    projectItems(first: 20) {{ nodes {{ id project {{ id }} {CARD_STATUS} }} }} }} }}
}}"""
LIST_CARDS = f"""query($owner: String!, $board: Int!, $cursor: String) {{
  user(login: $owner) {{ projectV2(number: $board) {{ {STATUS_FIELD}
    items(first: 100, after: $cursor) {{
      pageInfo {{ hasNextPage endCursor }}
      nodes {{ {CARD_STATUS} content {{ ... on Issue {{ number title assignees(first: 5) {{ nodes {{ login }} }} }} }} }}
    }} }} }}
}}"""


class BoardError(Exception):
    pass


def board_number():
    try:
        number = json.loads(CONFIG.read_text(encoding="utf-8"))["board_number"]
    except (OSError, ValueError, KeyError, TypeError):
        number = None
    if type(number) is not int or number < 1:
        raise BoardError(
            "no board yet: `board_number` is not set in .claude/skills/sentinel-sdlc/config.json. The developer creates "
            "the board (.claude/sdlc.md, The board); its number is the last part of its address. Until then, skip the "
            "card moves and say so in your report.")
    return number


def environment(token):
    """gh's environment: with the given token, or with none, so that gh shows the account that is really active."""
    env = {k: v for k, v in os.environ.items() if k not in ("GH_TOKEN", "GITHUB_TOKEN")}
    return {**env, "GH_TOKEN": token} if token else env


def run(args, token=None):
    try:
        done = subprocess.run(["gh", *args], capture_output=True, text=True, encoding="utf-8", timeout=60,
                              env=environment(token))
    except (OSError, subprocess.TimeoutExpired) as error:
        raise BoardError(f"gh did not run: {type(error).__name__}") from None
    if done.returncode:
        raise BoardError(done.stderr.strip() or f"gh {args[0]} failed")
    return done.stdout


def bot_token():
    """The bot's login, after checking that the developer's own account is the active one."""
    accounts = json.loads(run(["auth", "status", "--json", "hosts"]))["hosts"].get("github.com", [])
    active = next((a["login"] for a in accounts if a["active"]), "nobody")
    if active != DEVELOPER:
        raise BoardError(f"the active gh account is {active}, not {DEVELOPER}. Stop and ask the developer to switch it.")
    token = run(["auth", "token", "--user", BOT]).strip()
    if not token:  # gh ignores an empty GH_TOKEN and would quietly write as the developer
        raise BoardError(f"no gh login for {BOT}")
    return token


def query(token, text, **variables):
    args = ["api", "graphql", "-f", f"query={text}"]
    for name, value in variables.items():
        args += ["-F" if isinstance(value, int) else "-f", f"{name}={value}"]
    try:
        return json.loads(run(args, token))["data"]
    except BoardError as error:
        if "resolve to a ProjectV2" in str(error):  # how gh reports a missing board; the_board() explains it
            return {}
        raise


def the_board(data, number):
    board = (data.get("user") or {}).get("projectV2")
    if not board:
        raise BoardError(f"{BOT} cannot see board {number} of {DEVELOPER}. Wrong number, or the bot has no access yet.")
    if not board.get("field"):
        raise BoardError(f"board {number} has no Status field")
    return board


def find_option(board, wanted):
    options = {o["name"].lower(): o for o in board["field"]["options"]}
    option = options.get(wanted.lower())
    if not option:
        raise BoardError(f"no status '{wanted}'. The board has: " + ", ".join(o["name"] for o in options.values()))
    return option


def set_status(token, board, card, option):
    run(["project", "item-edit", "--id", card, "--project-id", board["id"], "--field-id", board["field"]["id"],
         "--single-select-option-id", option["id"]], token)


def move(token, number, issue, wanted):
    data = query(token, FIND_CARD, owner=DEVELOPER, repo=REPO, board=number, issue=issue)
    board = the_board(data, number)
    option = find_option(board, wanted)
    cards = ((data["repository"] or {}).get("issue") or {"projectItems": {"nodes": []}})["projectItems"]["nodes"]
    card = next((c for c in cards if c["project"]["id"] == board["id"]), None)
    if not card:
        raise BoardError(f"issue {issue} has no card on the board. Add one: board.py add {issue}")
    set_status(token, board, card["id"], option)
    before = (card["status"] or {}).get("name", "no status")
    print(f"Issue {issue}: {before} -> {option['name']}")


def add(token, number, issue, wanted):
    data = query(token, FIND_CARD, owner=DEVELOPER, repo=REPO, board=number, issue=issue)
    board = the_board(data, number)
    option = find_option(board, wanted)
    link = f"https://github.com/{DEVELOPER}/{REPO}/issues/{issue}"
    card = json.loads(run(["project", "item-add", str(number), "--owner", DEVELOPER, "--url", link, "--format", "json"],
                          token))
    set_status(token, board, card["id"], option)
    print(f"Issue {issue}: on the board, in {option['name']}")


def check(token, number):
    """Whether the board is as sdlc.md describes it, and the bot may change it. Reads only."""
    board = the_board(query(token, FIND_BOARD, owner=DEVELOPER, board=number), number)
    found = [o["name"] for o in board["field"]["options"]]
    problems = [f"missing column: {name}" for name in STATUSES if name not in found]
    problems += [f"extra column: {name}" for name in found if name not in STATUSES]
    if not problems and found != list(STATUSES):
        problems.append("the columns are in another order. Wanted: " + ", ".join(STATUSES))
    if not board["viewerCanUpdate"]:
        problems.append(f"{BOT} can only read the board. Give it the Write role (board, Settings, Manage access)")
    if problems:
        raise BoardError("not ready.\n  " + "\n  ".join(problems))
    print(f"Board {number} \"{board['title']}\" is ready: {len(found)} columns, and {BOT} can edit it.")


def show(token, number):
    cards, page = [], {"endCursor": None, "hasNextPage": True}
    while page["hasNextPage"]:
        cursor = {"cursor": page["endCursor"]} if page["endCursor"] else {}
        board = the_board(query(token, LIST_CARDS, owner=DEVELOPER, board=number, **cursor), number)
        cards += board["items"]["nodes"]
        page = board["items"]["pageInfo"]
    for status in [o["name"] for o in board["field"]["options"]] + ["no status"]:
        here = [c["content"] for c in cards if (c["status"] or {}).get("name", "no status") == status and c["content"]]
        if here:
            print(status)
        for issue in here:
            people = ", ".join(a["login"] for a in issue["assignees"]["nodes"]) or "nobody"
            print(f"  #{issue['number']} {issue['title']} ({people})")


def main(argv):
    parser = argparse.ArgumentParser(description="Read the Sentinel board or change a card, as OFF-rtk-bot.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("check", help="is the board set up as sdlc.md says, with write access for the bot?")
    adder = commands.add_parser("add", help="give an issue a card")
    adder.add_argument("issue", type=int)
    adder.add_argument("status", nargs="?", default="Todo")
    commands.add_parser("show", help="list every card by status")
    mover = commands.add_parser("move", help="move an issue's card")
    mover.add_argument("issue", type=int)
    mover.add_argument("status", help='for example "In progress"')
    args = parser.parse_args(argv)

    token = ""
    try:
        number = board_number()
        token = bot_token()
        if args.command in ("move", "add"):
            {"move": move, "add": add}[args.command](token, number, args.issue, args.status)
        else:
            {"show": show, "check": check}[args.command](token, number)
    except BoardError as error:
        message = str(error).replace(token, "[token]") if token else str(error)
        print(f"Board: {message}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main(sys.argv[1:]))
