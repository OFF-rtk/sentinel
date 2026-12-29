"""PreToolUse guard for Sentinel's agent sessions (core/constitution.md, Article X).

Claude Code passes each Bash or Monitor call as JSON on stdin before running it. Exit code 2 blocks the call and shows
stderr to the agent; exit code 0 lets it through. hooks/hooks.json runs this file through guard.sh, which skips Python
for commands that no rule here covers. A new git rule needs a word in that filter too.

How it decides:
  1. `Shell` splits the text into commands, so text inside quotes, heredocs and comments is not taken for a command,
     and commands inside `$(...)`, `bash -c "..."` and the like are found.
  2. `Folder` follows `cd` and `git -C`, so work in another project is left alone. A folder the guard cannot tell
     counts as Sentinel.
  3. `check_git`, `check_gh` and `check_web` look at each git, gh or curl command.
  4. For gh, only known reads pass freely. Anything else counts as a write and must be made as the GitHub App sentinel-agents-rtk.
  5. When the part that matters is hidden in a variable or a file, the command is blocked, not guessed.
  6. A command that uses the bot's login passes only if the App really gives a token (`bot_signed_in`).

It reads command text and catches mistakes. The protection of `main` on GitHub is the real barrier.
Adapted from the developer's opsagent-sdlc plugin, without its PowerShell half.
"""
import json
import os
import re
import sys

BOT = "sentinel-agents-rtk[bot]"
BOT_EMAIL = "375011951+sentinel-agents-rtk[bot]@users.noreply.github.com"
TOKEN = "~/.config/sentinel-agent/token.sh"  # prints a token of the GitHub App; made by the developer, not in the repo (D-160)
LIVE = "\0"  # stands for a `$variable` or `$(command)` the shell fills in later, so the guard cannot know its text

PUSH = "git push https://x-access-token@github.com/OFF-rtk/sentinel.git HEAD:refs/heads/<issue>-<slug>"

RULES = {
    "merge": ("Agents never merge (CLAUDE.md, hard rules).",
              "Mark the PR ready and report it to the coordinator. The developer QAs and merges (D-020)."),
    "approve": ("Only the developer approves (D-010, D-020).",
                "Post the review as a comment: gh pr review <PR> --comment --body-file <file>"),
    "main": ("Nothing reaches `main` except a pull request (CLAUDE.md, hard rules).",
             f"Push a feature branch and name it: {PUSH}"),
    "force": ("Pushed history is never rewritten (CLAUDE.md, hard rules).",
              "Add a new commit and push normally. If the branch has moved on, fetch it and merge it in."),
    "delete-branch": ("Agents do not delete pushed branches or tags; `v2.1` must stay measurable (D-024).",
                      "Leave it, or give the developer the command to run."),
    "history": ("Pushed history is never rewritten (CLAUDE.md, hard rules). Pushes go to the bot's address, so git "
                "keeps no local record of which commits are already on GitHub: the guard treats all of them as pushed.",
                "Make a new commit, undo with `git revert`, or bring in changes with `git merge`."),
    "git-identity": ("Agents commit as the GitHub App sentinel-agents-rtk and leave the saved git identity unchanged (sdlc.md, Tooling). It is "
                     "the developer's, and worktrees share it.",
                     f"Give the identity with the command: git -c user.name=\"{BOT}\" -c user.email=\"{BOT_EMAIL}\" "
                     "commit ...  The same goes for merge, revert, cherry-pick, am and tag -a."),
    "accounts": ("Agents never change who is signed in to gh, or show a token (CLAUDE.md, hard rules). It affects every "
                 "session and the developer's own terminal.",
                 "Stop and give the developer the command to run. To act as the bot, use "
                 f"GH_TOKEN=$({TOKEN}) gh ..."),
    "app-key": ("Nobody reads, copies or prints the App's key or token (sdlc.md, Tooling). Whoever has it can write to the repo.",
                f"Use the token only as GH_TOKEN=$({TOKEN}) gh ...  To see whether it works: {TOKEN} >/dev/null"),
    "signed-out": ("Every GitHub write is made as the GitHub App sentinel-agents-rtk (D-160). Without a token of the App, gh ignores the empty "
                   "token and acts as the developer.",
                   f"Stop and tell the developer that {TOKEN} gives no token: no internet, or the App's key or installation "
                   "is gone."),
    "settings": ("Agents never change repository settings, visibility, protection, secrets or collaborators, and "
                 "never create repositories (CLAUDE.md, hard rules).",
                 "Give the developer the exact command or the settings page, and why it is needed."),
    "identity": ("Every GitHub write is made as the GitHub App sentinel-agents-rtk, with no exceptions (D-160).",
                 f"GH_TOKEN=$(~/.config/sentinel-agent/token.sh) gh ...  Push: {PUSH}"),
    "unreadable": ("The guard must be able to read what a GitHub command does (constitution, Article X).",
                   "Write the subcommand, address, branch or query out in the command itself, not in a variable, "
                   "a function's \"$@\" or a file."),
}


class Block:
    def __init__(self, rule, what):
        self.rule, self.what, self.hint = rule, what.replace(LIVE, "$"), ""

    def __str__(self):
        why, instead = RULES[self.rule]
        return f"Blocked by the sentinel-sdlc guard: {self.what}\nRule: {why}\nInstead: {instead}{self.hint}"


# --- 1. Splitting command text into commands --------------------------------------------------------------------------

class Word:
    def __init__(self, text, raw):
        self.text, self.raw = text, raw  # raw keeps the quotes and `$(...)` as typed


class Command(list):
    """The words of one command, and what surrounds it."""
    stdin = ""  # the heredoc it is fed
    scope = ()  # the subshells around it: a `cd` inside one ends with it
    before = after = ""  # what separates it from its neighbours, such as `&&`


class Shell:
    """A small reader for Bash text. `commands` fills up with every command found, nested ones too."""

    def __init__(self, text, scope=()):
        self.s, self.i, self.commands, self.scope = text.replace("\r\n", "\n"), 0, [], scope

    def subshell(self, closing):
        outer, self.scope = self.scope, (*self.scope, object())
        self.read(closing)
        self.scope = outer

    def read(self, closing=None):
        """Read commands up to the closing bracket, or to the end of the text."""
        s = self.s
        words, word, begin, skip, heredocs, separator = Command(), None, 0, False, [], ""

        def end_word():
            nonlocal word, skip
            if word is not None:
                if not skip:  # the target of a redirect is not an argument
                    words.append(Word(word, s[begin:self.i]))
                word, skip = None, False

        def end_command(by=""):
            nonlocal words, skip, separator
            end_word()
            skip = False
            if words:
                words.scope, words.before, words.after = self.scope, separator, by
                self.commands.append(words)
            if words or by:
                separator = by
            words = Command()

        while self.i < len(s):
            c, following = s[self.i], s[self.i + 1:self.i + 2]
            if word is None:
                begin = self.i
            if c == closing:
                end_command()
                self.i += 1
                return self.commands
            if c == "\\":
                if following != "\n":  # escape + newline continues the line
                    word = (word or "") + following
                self.i += 2
            elif c == "\n":
                end_command("\n")
                self.i += 1
                for heredoc in heredocs:
                    self.heredoc(*heredoc)
                heredocs = []
            elif c.isspace():
                end_word()
                self.i += 1
            elif c == "#" and word is None:
                self.i = (s.find("\n", self.i) + 1 or len(s) + 1) - 1
            elif c in "'\"":
                word = (word or "") + self.quoted(c)
            elif c == "$" and following == "'":
                self.i += 1
                word = (word or "") + self.quoted("'", escapes=True)
            elif c == "$":
                word = (word or "") + self.dollar()
            elif c == "`":
                word = (word or "") + self.backtick()
            elif c == "(":
                end_command()
                self.i += 1
                self.subshell(")")
            elif c in ";|&":
                by = re.compile(r"&&|\|\||;+|[|&]").match(s, self.i)[0]
                end_command(by)
                self.i += len(by)
            elif c == ")" or (c in "{}" and (word is None or c == "}" and "{" not in word)):
                end_command()
                self.i += 1
            elif c in "<>":
                if word is not None and word.isdigit():  # the 2 of `2>file`
                    word = None
                end_word()
                heredoc = re.compile(r"<<(-?)(?!<)[ \t]*(['\"\\]?)([\w.-]+)\2?").match(s, self.i)
                if heredoc:
                    heredocs.append((heredoc[3], not heredoc[2], words))
                    self.i = heredoc.end()
                else:
                    redirect = re.compile(r"[<>]+\|?(&[\d-]+)?&?").match(s, self.i)
                    skip = not redirect[1]
                    self.i = redirect.end()
            else:
                word = (word or "") + c
                self.i += 1
        end_command()
        return self.commands

    def quoted(self, quote, escapes=False):
        self.i += 1
        out = ""
        while self.i < len(self.s):
            c, following = self.s[self.i], self.s[self.i + 1:self.i + 2]
            if c == quote:
                self.i += 1
                break
            if c == "\\" and (escapes or quote == '"' and following in '$`"\\\n'):
                out += following.strip("\n")
                self.i += 2
            elif c == "$" and quote == '"':
                out += self.dollar()
            elif c == "`" and quote == '"':
                out += self.backtick()
            else:
                out += c
                self.i += 1
        return out

    def dollar(self):
        following = self.s[self.i + 1:self.i + 2]
        self.i += 1
        if following == "(":
            self.i += 1
            self.subshell(")")
        elif not re.match(r"[\w{@*#?!$-]", following):
            return "$"
        return LIVE

    def backtick(self):
        end = re.compile(r"(?:\\.|[^`\\])*", re.S).match(self.s, self.i + 1).end()
        self.commands += Shell(self.s[self.i + 1:end], (*self.scope, object())).read()
        self.i = end + 1
        return LIVE

    def heredoc(self, delimiter, live, command):
        end = re.compile(rf"^\t*{re.escape(delimiter)}$", re.M).search(self.s, self.i)
        if not end:  # not a heredoc after all, such as `1 << 2`: keep reading commands
            return
        command.stdin = self.s[self.i:end.start()]
        if live:
            self.substitutions(command.stdin)
        self.i = end.end()

    def substitutions(self, body):
        """Text the shell fills in is not a command, but a `$(...)` inside it runs."""
        inner = Shell(body, self.scope)
        while inner.i < len(body):
            if body[inner.i] == "\\":
                inner.i += 2
            elif body[inner.i] == "$":
                inner.dollar()
            elif body[inner.i] == "`":
                inner.backtick()
            else:
                inner.i += 1
        self.commands += inner.commands


# --- 2. Which folder a command runs in ---------------------------------------------------------------------------------

REPO = re.compile(r"\bOFF-rtk/sentinel(\.git)?(?![\w.-])", re.I)  # not sentinel-core and the other earlier repos


class Folder:
    """A place a command runs in. `kind`: "sentinel", "other" (another project), "none" (no repository), or
    "unknown", which is guarded like Sentinel."""

    def __init__(self, path):
        self.path = path  # None when the guard cannot tell
        self.kind = self.look() if path else "unknown"

    def to(self, text):
        """The folder after `cd <text>`."""
        text = re.sub(rf"^(~|{LIVE}HOME|{LIVE}{{HOME}})(?=/|$)", lambda _: os.path.expanduser("~"), text)
        if not text or LIVE in text or text[0] in "~-" or not (self.path or os.path.isabs(text)):
            return Folder(None)
        return Folder(os.path.join(self.path or "/", text))

    def look(self):
        here = os.path.realpath(self.path)
        if not os.path.isdir(here):
            return "unknown"
        try:
            while True:
                for git in (os.path.join(here, ".git"), here):
                    if os.path.isfile(git):  # a worktree: the file names the folder that holds its data
                        with open(git, encoding="utf-8") as file:
                            git = os.path.join(here, file.read().partition("gitdir:")[2].strip())
                    if os.path.isfile(os.path.join(git, "HEAD")):
                        return self.project(git)
                if here == os.path.dirname(here):
                    return "none"
                here = os.path.dirname(here)
        except (OSError, UnicodeDecodeError):
            return "unknown"

    @staticmethod
    def project(git):
        shared = os.path.join(git, "commondir")
        if os.path.isfile(shared):
            with open(shared, encoding="utf-8") as file:
                git = os.path.join(git, file.read().strip())
        with open(os.path.join(git, "config"), encoding="utf-8") as file:
            return "sentinel" if REPO.search(file.read()) else "other"


UNKNOWN = Folder(None)


def after_cd(command, folder):
    """The folder after a `cd`. Whether one that depends on another command ran is not known."""
    sure = command[0].text in ("cd", "pushd") and command.after in ("&&", ";", "\n", "") and not (
        command.before in ("&&", "||") and command.after != "&&")
    _, target = split([w.text for w in command[1:]])
    return folder.to(target[0]) if sure and len(target) == 1 else UNKNOWN


# --- 3. Finding git, gh and curl, and who gh runs as -------------------------------------------------------------------

BOT_LOGIN = re.compile(re.escape(TOKEN))
BOT_TOKEN = re.compile(rf"\"?\$\(\s*{BOT_LOGIN.pattern}( 2>/dev/null)?\s*\)\"?")
MAY_USE_TOKEN = re.compile(rf"\bGH_TOKEN=\"?\$\(\s*{BOT_LOGIN.pattern}( 2>/dev/null)?\s*\)\"?|{BOT_LOGIN.pattern} *> */dev/null")
KEYWORDS = {"if", "then", "elif", "else", "while", "until", "do", "!", "time", "command", "exec", "builtin", "nohup"}
LAUNCHERS = {"env", "xargs", "timeout", "nice", "ionice", "setsid", "stdbuf", "find", "parallel", "sudo", "systemd-run"}
SHELLS = {"bash", "sh", "zsh", "dash", "eval"}
WEB = {"curl", "wget"}
GIT_VALUED = ("-C", "-c", "--git-dir", "--work-tree", "--namespace")  # options before the subcommand, with a value


def program(word):
    return word.text.rsplit("/", 1)[-1].lower()


def is_bot(value):
    return bool(BOT_TOKEN.fullmatch(value))


def check(text, folder=None, bot=False, named=False):
    """The Block for this command text, or None. `folder`: where it runs, if known. `bot`: GH_TOKEN already holds the
    bot's login. `named`: the text around it names the Sentinel repository."""
    folder = folder if isinstance(folder, Folder) else Folder(folder and str(folder))
    named = named or bool(REPO.search(text))
    folders = {(): folder}
    for command in Shell(text).read():
        scope = next(command.scope[:n] for n in range(len(command.scope), -1, -1) if command.scope[:n] in folders)
        if "cd" in (w.text for w in command[:3]) or command[0].text in ("pushd", "popd"):
            folders[command.scope] = after_cd(command, folders[scope])
        block, bot = check_command(command, folders[scope], bot, named)
        if block:
            return block
    for command in Shell(MAY_USE_TOKEN.sub("ok", text)).read():
        if any(re.search(r"^\S*\.config/sentinel-agent\S*$", word.text) for word in command):
            return Block("app-key", "a command that reaches the folder of the App's key")
    return None


def check_command(command, folder, exported, named):
    """Returns (Block or None, whether GH_TOKEN is the bot's for the commands after this one)."""
    words, bot = list(command), exported
    while words:
        assignment = re.match(r"(\w+)=", words[0].text)
        if assignment and assignment[1] == "GH_TOKEN":
            bot = is_bot(words[0].raw.partition("=")[2])
        elif assignment and assignment[1] in ("GIT_DIR", "GIT_WORK_TREE", "GH_REPO"):
            folder = UNKNOWN
        elif not assignment and words[0].text.lower() not in KEYWORDS:
            break
        words = words[1:]
    if not words:
        return None, exported

    name, args = program(words[0]), [w.text for w in words[1:]]
    if name == "export":
        for word in words[1:]:
            if word.text.startswith("GH_TOKEN="):
                exported = is_bot(word.raw.partition("=")[2])
    elif name == "unset" and "GH_TOKEN" in args:
        exported = False
    elif name in LAUNCHERS:
        for n, word in enumerate(words[1:], 1):
            if word.text.startswith("GH_TOKEN="):
                bot = is_bot(word.raw.partition("=")[2])
            if re.match(r"-C|--chdir|-D$|--working-directory", word.text):
                folder = UNKNOWN
            if program(word) in {"git", "gh", *SHELLS, *WEB}:
                launched = Command(words[n:])
                launched.stdin = command.stdin
                return check_command(launched, folder, bot, named)[0], exported
    elif name in SHELLS:
        start = next((n + 1 for n, a in enumerate(args) if re.fullmatch(r"-[a-z]*c", a)), 0)
        script = " ".join(args[start:]) + "\n" + command.stdin
        return check(script.replace(LIVE, "$"), folder, bot, named), exported
    elif name == "git":
        folder = git_folder(args, folder)
        ours = folder.kind in ("sentinel", "unknown")
        block = check_git(args, commits=ours) if named or ours else None
        if block and folder.kind == "unknown":
            block.hint = ("\nThe guard cannot tell which folder this runs in, so it applies Sentinel's rules. If this is "
                          "another folder, create it first, then use its full path in a separate command.")
        return block, exported
    elif name == "gh":
        return (check_gh(args, bot) if named or gh_is_guarded(args, folder) else None), exported
    elif name in WEB:
        return check_web(name, args), exported
    return None, exported


def split(args, valued=()):
    """Options and positional arguments. An option in `valued` takes the next word as its value."""
    options, positional, rest = [], [], iter(args)
    for arg in rest:
        if arg == "--":
            positional += rest
        elif arg.startswith("-") and len(arg) > 1:
            options.append(arg)
            if arg in valued:
                next(rest, None)
        else:
            positional.append(arg)
    return options, positional


def has(options, long, letter=None, valued_letters=" "):
    """Whether an option was given in full, shortened (`--forc`) or inside a group of letters (`-uf`)."""
    for option in options:
        if option.startswith("--"):
            name = option.partition("=")[0]
            if len(name) > 3 and long.startswith(name):
                return True
        elif letter and letter in re.split(f"[{valued_letters}]", option[1:])[0]:
            return True
    return False


def git_folder(args, folder):
    """The folder git works in, after the options that come before its subcommand."""
    while args and args[0].startswith("-"):
        if args[0].startswith(("--git-dir", "--work-tree")):
            return UNKNOWN
        if args[0] == "-C":
            folder = folder.to(args[1] if len(args) > 1 else "")
        args = args[2 if args[0] in GIT_VALUED else 1:]
    return folder


def gh_is_guarded(args, folder):
    """In another project's folder, only what reaches beyond that project: GraphQL, new repositories, boards, the account."""
    _, positional = split(args, ("-R", "--repo"))
    group, sub = (positional + ["", ""])[:2]
    hidden = any(before in ("-R", "--repo") and LIVE in arg or arg.startswith(("-R", "--repo=")) and LIVE in arg
                 for before, arg in zip([""] + args, args))
    if folder.kind != "other" or hidden or group in ("project", "gist", "ssh-key", "gpg-key") or (
            (group, sub) == ("repo", "create") or group == "auth" and sub != "token"):
        return True
    in_a_repo = any(re.match(r"(https://api\.github\.com)?/?repos/", arg) for arg in args)
    return group == "api" and ("graphql" in args or not in_a_repo)


# --- git --------------------------------------------------------------------------------------------------------------

def check_git(args, commits=True):
    """`commits`: whether new commits here are Sentinel's, and so must be the bot's."""
    identity = {}
    while args and args[0].startswith("-"):  # options before the subcommand
        if args[0] == "-c" and len(args) > 1:
            name, _, value = args[1].partition("=")
            identity[name.lower()] = value.lower()
        args = args[2 if args[0] in GIT_VALUED else 1:]
    if not args or {"--help", "-h"} & set(args):
        return None
    sub, args = args[0], args[1:]
    if LIVE in sub:
        return Block("unreadable", "git with its subcommand in a variable")
    if sub == "push":
        return check_push(args)
    if sub == "config":
        return check_config(args)

    rewrites = sub in ("filter-branch", "filter-repo")
    if sub == "commit":
        options, _ = split(args, ("-m", "-F", "-C", "-c", "-t", "--message", "--file", "--author", "--date"))
        rewrites = has(options, "--amend")
    elif sub == "rebase":
        rewrites = not {"--abort", "--quit"} & set(args)
    elif sub == "pull":
        rewrites = "--rebase=false" not in args and has(split(args)[0], "--rebase", "r")
    elif sub == "reset":
        before_paths = args[:args.index("--")] if "--" in args else args
        options, target = split(before_paths)
        moves = any(has(options, mode) for mode in ("--hard", "--soft", "--mixed", "--keep", "--merge"))
        rewrites = bool(target) and target[0] not in ("HEAD", "@") and (
            moves or bool(re.search(r"[~^]|@\{|^[0-9a-f]{7,40}$|^origin/", target[0])))
    if rewrites:
        return Block("history", f"git {sub}, which rewrites commits")
    as_bot = (identity.get("user.name"), identity.get("user.email")) == (BOT.lower(), BOT_EMAIL.lower())
    other_author = sub == "commit" and any(
        BOT_EMAIL.lower() not in (value if option == "--author" else option).lower()
        for option, value in zip(args, args[1:] + [""]) if option == "--author" or option.startswith("--author="))
    if commits and makes_a_commit(sub, args) and (other_author or not as_bot):
        return Block("git-identity", f"git {sub} without the bot's name and email")
    return None


def makes_a_commit(sub, args):
    """Whether this git command records a name and email that a push would publish."""
    options, _ = split(args, ("-m", "-F", "-u", "--message", "--file"))
    if sub in ("commit", "commit-tree"):
        return "--dry-run" not in options
    if sub == "am":
        return not {"--abort", "--quit"} & set(options)
    if sub == "merge":
        return not {"--abort", "--quit", "--ff-only", "--squash", "--no-commit"} & set(options)
    if sub == "pull":  # a plain pull only moves forward: git stops when it would need a merge commit
        return bool({"--no-ff", "--no-rebase", "--rebase=false"} & set(options))
    if sub in ("revert", "cherry-pick"):
        return not {"--abort", "--quit"} & set(options) and not has(options, "--no-commit", "n", "mSX")
    if sub == "tag":
        return any(has(options, long, letter, "mFun") for long, letter in (("--annotate", "a"), ("--sign", "s"))) or any(
            has(options, long) or any(o.startswith(short) for o in options)
            for long, short in (("--message", "-m"), ("--file", "-F"), ("--local-user", "-u")))
    return False


def check_config(args):
    options, words = split(args, ("-f", "--file", "--blob", "--type", "--default", "--comment", "--value"))
    verbs = ("get", "set", "unset", "list", "edit", "remove-section", "rename-section")
    verb = words.pop(0) if words and words[0] in verbs else None
    if verb in verbs[-2:] or has(options, "--remove-section") or has(options, "--rename-section"):
        if "user" in [w.lower() for w in words]:  # the section that holds both the name and the email
            return Block("git-identity", "git config that removes or renames the user section")
        return None
    changes = verb in ("set", "unset") or has(options, "--unset") or has(options, "--unset-all") or (
        not verb and len(words) > 1 and not any(o.startswith("--get") for o in options))  # git config <name> <value>
    if changes and words and words[0].lower() in ("user.name", "user.email"):
        return Block("git-identity", f"git config that changes {words[0].lower()}")
    return None


def check_push(args):
    options, positional = split(args, ("-o", "--push-option", "--repo", "--receive-pack", "--exec"))
    remote, refs = (positional or [""])[0], positional[1:]
    if re.match(r"\.{0,2}/|file:", remote):
        return None  # a repository on this computer, not GitHub
    if (any(o.startswith("--fo") and not o.startswith("--fol") for o in options) or has(options, "--mirror", "f", "o")
            or any(r.startswith("+") for r in refs)):
        return Block("force", "git push that overwrites pushed commits")
    if has(options, "--delete", "d", "o") or has(options, "--prune") or any(r.startswith(":") for r in refs):
        return Block("delete-branch", "git push that deletes a branch")
    targets = [re.sub(r"^(refs/)?heads/", "", r.rpartition(":")[2]) for r in refs]
    if has(options, "--all") or has(options, "--branches") or any(t == "main" or "*" in t for t in targets):
        return Block("main", "git push to main")
    if not re.fullmatch(r"https://x-access-token@github\.com/OFF-rtk/sentinel(\.git)?/?", remote, re.I):
        return Block("identity", "git push that does not go through the bot's address")
    if any(LIVE in t for t in targets):
        return Block("unreadable", "git push with its branch in a variable")
    if not targets or {"HEAD", "@"} & set(targets):
        return Block("main", "git push that does not name its branch, so it could be main")
    return None


# --- gh ---------------------------------------------------------------------------------------------------------------

CURL_VALUED = "AbcCdDeEFhHKmoPQrtTuUwxXyYz"  # the short options that take a value
LOCAL_GROUPS = {"auth", "config", "alias", "extension", "ext", "completion", "help", "version", "status", "search",
                "browse", "co"}
READS = {"list", "ls", "view", "status", "diff", "checks", "checkout", "clone", "download", "watch", "verify",
         "verify-asset", "get", "check", "field-list", "item-list", "set-default"}


def check_gh(args, bot):
    options, positional = split(args, ("-R", "--repo"))
    if not positional or {"--help", "-h"} & set(options):
        return None
    group, sub, third = (positional + ["", ""])[:3]
    if group == "api":
        return check_api(args[args.index("api") + 1:], bot)
    if LIVE in group or (LIVE in sub and group not in LOCAL_GROUPS - {"auth"}):
        return Block("unreadable", "gh with its subcommand in a variable")
    what = f"gh {group} {sub}".strip()
    if group == "auth":
        return check_auth(sub, args, options)
    if (group, sub) == ("pr", "merge"):
        return Block("merge", what)
    if (group, sub) == ("pr", "review") and has(options, "--approve", "a", "bFR"):
        return Block("approve", what + " --approve")
    if ((group, sub) == ("pr", "close") and has(options, "--delete-branch", "d", "cR")
            or (group, sub) == ("release", "delete") and has(options, "--cleanup-tag")):
        return Block("delete-branch", what + ", which also deletes the branch or tag")
    if (group, sub) == ("pr", "update-branch") and has(options, "--rebase"):
        return Block("history", what + " --rebase")
    if group in LOCAL_GROUPS or not sub or sub in READS or (group == "repo" and third in ("list", "view")):
        return None
    if group in ("repo", "secret", "variable") or (group == "workflow" and sub in ("enable", "disable")):
        return Block("settings", what)
    return None if bot else Block("identity", what)


def check_auth(sub, args, options):
    if sub == "token":
        return Block("identity", "gh auth token, which shows a person's login")
    if sub in ("login", "logout", "refresh", "switch", "setup-git") or (
            sub == "status" and has(options, "--show-token", "t", "h")):
        return Block("accounts", f"gh auth {sub}")
    return None


API_LONG = {"--method": "X", "--field": "F", "--raw-field": "f", "--input": "input", "--header": "H", "--jq": "q",
            "--template": "t", "--preview": "p", "--hostname": "host", "--cache": "cache"}
API_SETTINGS = {"branches", "collaborators", "invitations", "hooks", "keys", "rulesets", "environments", "pages",
                "topics", "vulnerability-alerts", "automated-security-fixes", "private-vulnerability-reporting",
                "interaction-limits", "transfer", "autolinks", "properties", "generate", "forks", "dependabot",
                "codespaces", "code-scanning", "immutable-releases"}
MAY_BE_VARIABLE = {"issues", "pulls", "comments", "reviews", "labels", "milestones", "runs", "jobs", "contents"}
GRAPHQL_RULES = [
    ("merge", r"mergePullRequest|enablePullRequestAutoMerge|enqueuePullRequest|mergeBranch"),
    ("approve", r"PullRequestReview\b[\s\S]*\bAPPROVE\b|\bAPPROVE\b[\s\S]*PullRequestReview\b"),
    ("main", r"createCommitOnBranch|(create|update|delete)Refs?\b"),
    ("settings", r"BranchProtectionRule|Ruleset|(create|clone|update|delete|archive|unarchive|transfer)\w*Repository"
                 r"|DeployKey|Environment\b"),
]


def check_api(args, bot):
    method, fields, from_file, endpoint = "", {}, False, ""
    rest = iter(args)
    for arg in rest:
        if arg.startswith("--"):
            name, given, value = arg.partition("=")
            key = API_LONG.get(name)
            value = value if given or not key else next(rest, "")
        elif arg.startswith("-") and len(arg) > 1:
            key = arg[1] if arg[1] in "XFfHqtp" else None
            value = arg[2:].lstrip("=") or (next(rest, "") if key else "")
        else:
            endpoint = endpoint or arg
            continue
        if key == "X":
            method = value.upper()
        elif key in ("F", "f"):
            name, _, content = value.partition("=")
            hidden = LIVE in content or (key == "F" and content.startswith("@"))
            fields[name] = LIVE if hidden else content
        from_file = from_file or key == "input"

    what = f"gh api {method or 'POST'} {endpoint}"
    if endpoint == "graphql":
        query = fields.get("query", LIVE)
        if from_file or query == LIVE:
            return Block("unreadable", "gh api graphql with its query in a variable or a file")
        if not re.search(r"\bmutation\b", query):
            return None
        everything = " ".join(fields.values())
        for rule, pattern in GRAPHQL_RULES:
            if re.search(pattern, everything):
                return Block(rule, "gh api graphql with a mutation that breaks this rule")
        return None if bot else Block("identity", "gh api graphql with a mutation")

    if (method or ("POST" if fields or from_file else "GET")) in ("GET", "HEAD"):
        return None
    parts = re.sub(r"^(https://api\.github\.com)?/|\?.*$", "", endpoint).strip("/").split("/")
    in_repo = parts[0] == "repos"
    path = parts[3:] if in_repo else parts
    tail = "/".join(path)
    if in_repo and LIVE in "/".join(parts[1:3]):  # `repos/$R/...` also hides how many parts the name has
        return Block("unreadable", "gh api with its repository in a variable")
    if in_repo and (re.fullmatch(r"pulls/[^/]+/merge", tail) or path[:1] in (["merges"], ["merge-upstream"])):
        return Block("merge", what)
    if in_repo and re.fullmatch(r"pulls/[^/]+/reviews(/[^/]+/events)?", tail) and (
            from_file or fields.get("event") in ("APPROVE", LIVE)):
        return Block("approve", what)
    if LIVE in method or any(LIVE in part and before not in MAY_BE_VARIABLE for before, part in zip([""] + path, path)):
        return Block("unreadable", "gh api with part of its address in a variable")
    if not in_repo:
        if path[-1] == "repos":
            return Block("settings", what)
        return None if bot else Block("identity", what)
    if path[:2] == ["git", "refs"] and len(path) > 2:
        if tail == "git/refs/heads/main":
            return Block("main", what)
        if method == "DELETE":
            return Block("delete-branch", what)
        if from_file or fields.get("force", "false") != "false":
            return Block("force", what)
    if path[:1] == ["contents"] and (from_file or fields.get("branch", "main") in ("main", "refs/heads/main", LIVE)):
        return Block("main", what + " (without another branch, it commits to main)")
    if (not path or path[0] in API_SETTINGS or re.match(r"actions/(secrets|variables|permissions)", tail)
            or re.fullmatch(r"actions/workflows/[^/]+/(enable|disable)", tail)):
        return Block("settings", what)
    return None if bot else Block("identity", what)


def check_web(name, args):
    """Calls to GitHub's API without gh. They cannot be shown to be the bot's, so only reads pass."""
    if "api.github.com" not in " ".join(args).lower():
        return None
    rest = iter(args)
    for arg in rest:
        method, sends = "", False
        if arg.startswith("--"):
            option, given, value = arg.partition("=")
            if option in ("--request", "--method"):
                method = value if given else next(rest, "")
            sends = bool(re.match(r"--(data|form|json|upload|post|body)", arg))
        elif arg.startswith("-") and name == "curl":  # `-sX PUT`: letters in a group, the last one with its value
            letters = re.split(f"(?<=[{CURL_VALUED}])", arg[1:], maxsplit=1)
            last, value = letters[0][-1:], "".join(letters[1:])
            if last and last in CURL_VALUED:
                value = value or next(rest, "")
            method, sends = value if last == "X" else "", last in tuple("dFT")
        if sends or method.upper() not in ("", "GET", "HEAD"):
            return Block("identity", f"{name} that writes to api.github.com")
    return None


def bot_signed_in():
    """Whether the App gives a token. It is kept for 50 minutes; only then does this call GitHub."""
    import subprocess  # only needed here, and it slows the start of every other check
    try:
        done = subprocess.run([os.path.expanduser(TOKEN)], capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return done.returncode == 0 and bool(done.stdout.strip())


def main():
    try:
        call = json.loads(sys.stdin.buffer.read().decode("utf-8"))
        command = call["tool_input"].get("command") or ""
        block = check(command, call.get("cwd"))
        if not block and BOT_LOGIN.search(command) and not bot_signed_in():
            block = Block("signed-out", "a command as the App, which gives no token")
    except Exception as error:  # guard.sh only sends commands a rule may cover, so do not wave it through
        block = (f"Blocked by the sentinel-sdlc guard: it could not read this command ({type(error).__name__}).\n"
                 "Instead: write the command more simply. If that does not help, tell the developer.")
    if not block:
        return 0
    print(str(block).encode("ascii", "replace").decode(), file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
