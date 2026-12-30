"""Tests for the guard hook. Commands are passed to it as text; none of them is ever run.

Almost every case calls `guard.check()` directly, because starting Python once per case is slow. The last section
runs the real hook command from hooks.json a few times, the way Claude Code does.
"""
import io
import json
import os
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

import guard

PLUGIN = Path(__file__).resolve().parent.parent
BOT = "GH_TOKEN=$(~/.config/sentinel-agent/token.sh) "
URL = "https://x-access-token@github.com/OFF-rtk/sentinel.git"
REPO = "repos/OFF-rtk/sentinel"
AS_BOT = 'git -c user.name="sentinel-agents-rtk[bot]" -c user.email="375011951+sentinel-agents-rtk[bot]@users.noreply.github.com" '


def rule(command, folder=None):
    """The name of the rule that blocks the command, or None when it is allowed. No folder: the guard cannot tell."""
    block = guard.check(command, folder)
    return block and block.rule


# --- What the bot may never do either -------------------------------------------------------------------------------

BLOCKED_EVEN_AS_BOT = {
    "merge": [
        "gh pr merge 5",
        "gh pr merge 5 --squash --auto",
        "gh pr -R OFF-rtk/sentinel merge 5",
        f"gh api -X PUT {REPO}/pulls/5/merge",
        f"gh api --method=PUT {REPO}/pulls/$N/merge",
        f"gh api {REPO}/merges -f base=main -f head=x",
        "gh api graphql -f query='mutation { mergePullRequest(input: {pullRequestId: \"x\"}) { clientMutationId } }'",
        "gh api graphql -f query='mutation { enablePullRequestAutoMerge(input: {}) { clientMutationId } }'",
    ],
    "approve": [
        "gh pr review 5 --approve",
        "gh pr review 5 -a -b ok",
        f"gh api {REPO}/pulls/5/reviews -f event=APPROVE",
        f"gh api {REPO}/pulls/5/reviews --input review.json",
        "gh api graphql -f query='mutation { addPullRequestReview(input: {event: APPROVE}) { clientMutationId } }'",
    ],
    "main": [
        f"git push {URL} main",
        f"git push {URL} HEAD:main",
        f"git push {URL} HEAD:refs/heads/main",
        f"git push {URL} 3-x 'refs/heads/*:refs/heads/*'",
        f"git push --all {URL}",
        f"git push {URL}",
        f"git push {URL} HEAD",
        f"git -C /srv/sentinel push {URL} main",
        f"gh api -X PATCH {REPO}/git/refs/heads/main -f sha=abc",
        f"gh api -X PUT {REPO}/contents/a.md -f message=x -f content=eA==",
        f"gh api -X PUT {REPO}/contents/a.md -f message=x -f content=eA== -f branch=main",
        "gh api graphql -f query='mutation { createCommitOnBranch(input: {}) { clientMutationId } }'",
    ],
    "force": [
        f"git push --force {URL} 3-x",
        f"git push -f {URL} 3-x",
        f"git push -uf {URL} 3-x",
        f"git push --force-with-lease {URL} 3-x",
        f"git push --force-with-lease=3-x:abc {URL} 3-x",
        f"git push {URL} +3-x",
        f"git push {URL} +HEAD:refs/heads/3-x",
        f"git push --mirror {URL}",
        f"gh api -X PATCH {REPO}/git/refs/heads/3-x -f sha=abc -F force=true",
    ],
    "delete-branch": [
        f"git push {URL} --delete 3-x",
        f"git push {URL} -d 3-x",
        f"git push {URL} :3-x",
        f"gh api -X DELETE {REPO}/git/refs/heads/3-x",
        "gh pr close 5 --delete-branch",
        "gh pr close 5 -d",
        "gh pr close 5 -c done -d",
        "gh release delete v2.1 --cleanup-tag --yes",
        "gh release delete v2.1 -y --cleanup-tag",
    ],
    "history": [
        "git commit --amend -m x",
        "git commit --amend --no-edit",
        'git -c user.name="OFF-rtk-bot" commit --amend',
        "git rebase main",
        "git rebase -i HEAD~3",
        "git pull --rebase",
        "git reset --hard HEAD~1",
        "git reset --soft abc1234",
        "git reset HEAD~2",
        "git filter-branch --all",
        "gh pr update-branch 5 --rebase",
    ],
    "git-identity": [
        "git config user.name OFF-rtk-bot",
        "git config user.email 'a@b.c'",
        "git config --local User.Name x",
        "git config --global user.name x",
        "git config --unset user.name",
        "git config --replace-all user.email x",
        "git config set user.name x",
        "git config unset --local user.email",
        "git -C /srv/sentinel config user.name x",
        "git config --file x.txt user.name x",
        "git config --remove-section user",
        "git config --local --remove-section User",
        "git config remove-section user",
        "git config --rename-section user old",
        "git config rename-section --global user old",
        "git config --rename-section other user",
        "git commit -m x",
        "git commit -am 'x'",
        'git -c user.name="OFF-rtk-bot" commit -m x',
        "git -c user.name=OFF-rtk-bot -c user.email=a@b.c commit -m x",
        "git -c user.name=$N -c user.email=$E commit -m x",
        'git -c user.name="OFF-rtk-bot" -c user.email="371787375+OFF-rtk-bot@users.noreply.github.com" commit -m x',
        AS_BOT + "commit -m x --author='Someone <a@b.c>'",
        "git commit --fixup=amend:HEAD",
        "git merge FETCH_HEAD",
        "git merge --no-ff 3-x",
        "git merge --continue",
        "git pull --no-rebase origin main",
        "git revert HEAD",
        "git revert --continue",
        "git cherry-pick abc1234",
        "git cherry-pick --continue",
        "git am fix.patch",
        "git tag -a v3 -m x",
    ],
    "accounts": [
        "gh auth switch --user OFF-rtk-bot",
        "gh auth login",
        "gh auth logout --user OFF-rtk-bot",
        "gh auth refresh -s project",
        "gh auth setup-git",
        "gh auth status --show-token",
        "gh auth status -t",
    ],
    "settings": [
        "gh repo edit --visibility private",
        "gh repo delete OFF-rtk/sentinel --yes",
        "gh repo deploy-key add key.pub",
        "gh secret set PROJECT_TOKEN",
        "gh secret delete PROJECT_TOKEN",
        "gh variable set X --body y",
        "gh workflow disable ci.yml",
        f"gh api -X PATCH {REPO} -F private=true",
        f"gh api -X DELETE {REPO}",
        "gh api -X PATCH repos/{owner}/{repo} -F has_issues=false",
        f"gh api -X PUT {REPO}/branches/main/protection --input p.json",
        f"gh api -X DELETE /{REPO}/branches/main/protection/required_pull_request_reviews",
        f"gh api {REPO}/rulesets --input r.json",
        f"gh api -X PUT {REPO}/collaborators/someone",
        f"gh api -X PUT {REPO}/actions/secrets/X -f encrypted_value=y",
        f"gh api -X POST {REPO}/hooks -f name=web",
        "gh api graphql -f query='mutation { updateRepository(input: {}) { clientMutationId } }'",
        "gh api graphql -f query='mutation { deleteBranchProtectionRule(input: {}) { clientMutationId } }'",
    ],
}


@pytest.mark.parametrize("want, command", [(r, c) for r, cs in BLOCKED_EVEN_AS_BOT.items() for c in cs])
def test_blocked_even_as_the_bot(want, command):
    assert rule(BOT + command) == want


# --- GitHub writes must be the bot's ---------------------------------------------------------------------------------

BOT_WRITES = [
    "gh issue create --title x --body y",
    "gh issue comment 3 --body hi",
    "gh issue edit 3 --add-assignee OFF-rtk-bot",
    "gh pr create --draft --title x --body-file b.md",
    "gh pr ready 6",
    "gh pr edit 6 --add-reviewer OFF-rtk",
    "gh pr review 6 --comment -b 'please approve or merge'",
    "gh label create x",
    "gh project item-edit --id a --project-id b --field-id c --single-select-option-id d",
    "gh workflow run ci.yml",
    f"gh api {REPO}/issues/3/comments -f body=hi",
    f"gh api -X PATCH {REPO}/issues/comments/$ID -f body=hi",
    f"gh api -X POST {REPO}/milestones -f title=x",
    f"gh api -X PUT {REPO}/contents/a.md -f message=x -f content=eA== -f branch=3-x",
    "gh api graphql -f query='mutation { addComment(input: {}) { clientMutationId } }'",
]
NOT_THE_BOT = [
    "",
    "GH_TOKEN=$(gh auth token) ",
    "GH_TOKEN=$(gh auth token --user OFF-rtk) ",
    "GH_TOKEN=$(gh auth token --user another-account) ",
    "GH_TOKEN=$(gh auth token --user OFF-rtk-bot) ",  # the account before the App
    "GH_TOKEN=$(/tmp/token.sh) ",
    "GH_TOKEN=$(~/.config/sentinel-agent/token.sh; gh auth token) ",
    "GH_TOKEN=$TOKEN ",
    BOT.strip() + "; ",  # without export, gh never sees it
    "GH_TOKEN='$(~/.config/sentinel-agent/token.sh)' ",  # single quotes: the text, not the token
]


@pytest.mark.parametrize("command", BOT_WRITES)
def test_write_as_the_bot_is_allowed(command):
    assert rule(BOT + command) is None
    assert rule("export " + BOT + "&& " + command) is None


@pytest.mark.parametrize("command", BOT_WRITES)
def test_same_write_without_the_bot_is_blocked(command):
    assert rule(command) == "identity"


@pytest.mark.parametrize("prefix", NOT_THE_BOT)
def test_other_identities_are_blocked(prefix):
    assert rule(prefix + "gh issue comment 3 --body hi") == "identity"


def test_the_bot_login_covers_only_its_own_command():
    assert rule(BOT + "gh issue view 3 && gh issue close 3") == "identity"
    assert rule("export " + BOT + "; unset GH_TOKEN; gh issue close 3") == "identity"


def test_an_unknown_gh_command_counts_as_a_write():
    assert rule("gh something-new 3") == "identity"


@pytest.mark.parametrize("remote", ["", "origin", "git@github-offrtk:OFF-rtk/sentinel.git",
                                    "git@github.com:OFF-rtk/sentinel.git", "https://github.com/OFF-rtk/sentinel",
                                    "git@github-offrtk-bot:OFF-rtk/sentinel.git", "https://OFF-rtk@github.com/OFF-rtk/sentinel",
                                    "https://x-access-token@github.com/OFF-rtk/another"])
def test_push_through_another_host_is_blocked(remote):
    assert rule(f"git push {remote} {'3-x' if remote else ''}") == "identity"


@pytest.mark.parametrize("command", [
    f"git push {URL} 3-sentinel-sdlc-core",
    f"git push {URL} HEAD:refs/heads/3-sentinel-sdlc-core",
    f"git push -u {URL} 12-main-menu",
    f"git push -o ci.skip {URL} 3-x",
])
def test_push_of_a_feature_branch_as_the_bot_is_allowed(command):
    assert rule(command) is None


@pytest.mark.parametrize("command", [
    "cat ~/.config/sentinel-agent/key.pem", "~/.config/sentinel-agent/token.sh", "echo $(~/.config/sentinel-agent/token.sh)",
    "T=$(~/.config/sentinel-agent/token.sh)", "cd ~/.config/sentinel-agent && cat key.pem", "cp /home/someone/.config/sentinel-agent/key.pem x",
    "bash -c 'cat $HOME/.config/sentinel-agent/key.pem'", "bash ~/.config/sentinel-agent/token.sh > token.txt",
    BOT + "gh issue view 3; cat ~/.config/sentinel-agent/key.pem"])
def test_the_apps_key_and_token_are_not_read(command):
    assert rule(command) == "app-key"


def test_the_apps_key_may_be_named_and_its_token_tried():
    assert rule('~/.config/sentinel-agent/token.sh >/dev/null && echo "the App gives a token"') is None
    assert rule(AS_BOT + "commit -m 'the key is in ~/.config/sentinel-agent/ on the laptop'") is None


def test_the_filter_lets_the_guard_see_the_apps_key():
    code, said = run_hook(call("Bash", "cat ~/.config/sentinel-agent/key.pem"))
    assert code == 2 and "App's key" in said


def test_no_persons_token_is_read():
    for account in ("", " --user OFF-rtk", " --user OFF-rtk-bot", " -u OFF-rtk-bot"):
        assert rule("gh auth token" + account) == "identity"
    assert rule("gh auth $WHAT") == "unreadable"


WEB_WRITES = [f"{command} https://api.github.com/{REPO}/x" for command in (
    "curl -X PUT", "curl -XPUT", "curl -sX PUT", "curl -sSLXPUT", "curl -fsSX DELETE", "curl --request PATCH", "curl -sd '{}'",
    "curl -sSd@body.json", "curl -sF a=b", "curl -sT file", "curl --json '{}'", "curl -H 'Accept: x' -sX POST",
    "wget --method=PUT", "wget --post-data=x")]
WEB_READS = [f"{command} https://api.github.com/{REPO}/x" for command in (
    "curl", "curl -s", "curl -sSfL", "curl -sX GET", "curl -so data.json", "curl -oXd", "curl -H -d", "curl -sH 'X: -d'",
    "curl -w '%{http_code}'", "curl -sD headers", "wget -qO-", "wget -d")]


@pytest.mark.parametrize("command", WEB_WRITES)
def test_web_writes_are_found(command):
    assert rule(command) == "identity"


@pytest.mark.parametrize("command", WEB_READS)
def test_web_reads_pass(command):
    assert rule(command) is None


def test_direct_calls_to_the_github_api():
    api = f"https://api.github.com/{REPO}"
    assert rule(f"curl -X PUT {api}/pulls/5/merge") == "identity"
    assert rule(f"curl -d '{{}}' {api}/issues") == "identity"
    assert rule(f"curl -s {api}/issues") is None


# --- Ordinary work stays allowed --------------------------------------------------------------------------------------

@pytest.mark.parametrize("command", [
    "gh issue view 3 --comments",
    "gh pr list --state all",
    "gh pr view 5 --json body",
    "gh pr checks 5",
    "gh pr diff 5 | grep merge",
    "gh pr merge --help",
    "gh repo view OFF-rtk/sentinel",
    "gh secret list",
    "gh project item-list 1 --owner OFF-rtk --format json",
    "gh auth status",
    "gh run view 1 --log-failed",
    f"gh api {REPO}/pulls/5/merge",
    f"gh api {REPO}/branches/main/protection",
    f"gh api -X GET {REPO}/issues -f state=open",
    "gh api graphql -f query='{ viewer { login } }'",
    "gh api graphql -F n=3 -f query='query($n: Int!) { repository(owner: \"o\", name: \"r\") { issue(number: $n) { id } } }'",
    "git status",
    "git log --oneline -5 main",
    "git fetch origin && git switch -c 3-x origin/main",
    AS_BOT + 'commit -m "Block git push --force and gh pr merge"',
    AS_BOT + "commit -m 'x; gh pr merge 5'",
    "git reset HEAD guard.py",
    "git reset --hard",
    "git rebase --abort",
    "git pull --ff-only",
    "git push /tmp/throwaway.git main",
    "git stash push -u -m wip",
    "git config --get push.default",
    "git config user.name",
    "git config --get user.email",
    "git config --get user.name OFF",
    "git config get user.name",
    "git config --list --show-origin",
    "git config core.autocrlf input",
    "git config --remove-section branch.user",
    "git config rename-section branch.a branch.b",
    "git config set init.defaultBranch main",
    AS_BOT + "commit -m 'git config user.name x'",
    "echo gh pr merge 5",
    "grep -rn 'gh pr merge' .claude",
    "uv run --with pytest pytest .claude/skills/sentinel-sdlc/tests",
    "python .claude/skills/sentinel-sdlc/scripts/board.py move 3 QA",
    "npm test",
    "# gh pr merge 5",
    "git merge-base --is-ancestor d0cde85 HEAD",
    "git merge --ff-only FETCH_HEAD",
    "git merge --abort",
    "git merge --squash 3-x",
    AS_BOT + "merge --no-edit FETCH_HEAD",
    AS_BOT + "revert --no-edit HEAD",
    AS_BOT + "cherry-pick -x abc1234",
    AS_BOT + "commit -m x --author='sentinel-agents-rtk[bot] <375011951+sentinel-agents-rtk[bot]@users.noreply.github.com>'",
    "git cherry-pick --abort",
    "git revert -n HEAD",
    "git commit --dry-run",
    "git switch main && git pull",
    "git log --grep commit --merges",
    "git tag v3",
    "git tag -n1 --merged main",
    "gh pr close 5 --help",
    "git worktree add .claude/worktrees/9-x -b 9-x origin/main",
    "git diff origin/main...HEAD --stat",
    "git switch --detach FETCH_HEAD",
    "git tag --list 'v2*' && git show v2.1:engine/main.py | head",
    "docker compose up -d --wait postgres redis",
    "claude --bg -w 9-x -n '#9 Title' 'Take issue 9. Never run gh pr merge or git push --force.'",
    "cd engine && uv run --with pytest pytest -q tests/unit",
    "sudo -n true",
])
def test_ordinary_commands_are_allowed(command):
    assert rule(command) is None


# --- Only Sentinel is guarded -------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def repos(tmp_path_factory):
    """Real folders: a Sentinel checkout, a worktree of it, another project, and a folder that is no repository."""
    root = tmp_path_factory.mktemp("folders")

    def git(*args):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args], check=True,
                       capture_output=True)

    for name, url in (("sentinel", "https://github.com/OFF-rtk/sentinel.git"),
                      ("other", "git@github.com:OFF-rtk/sentinel-core.git")):
        git("init", "-q", "-b", "main", str(root / name))
        git("-C", str(root / name), "remote", "add", "origin", url)
    (root / "sentinel/engine").mkdir()
    (root / "other/src").mkdir()
    (root / "plain").mkdir()
    git("-C", str(root / "sentinel"), "commit", "-q", "--allow-empty", "-m", "x")
    git("-C", str(root / "sentinel"), "worktree", "add", "-q", str(root / "tree"))
    git("clone", "-q", "--bare", str(root / "sentinel"), str(root / "bare.git"))
    git("-C", str(root / "bare.git"), "remote", "set-url", "origin", "https://github.com/OFF-rtk/sentinel")
    return SimpleNamespace(root=root, sentinel=root / "sentinel", tree=root / "tree", other=root / "other",
                           plain=root / "plain", bare=root / "bare.git")


@pytest.mark.parametrize("command, want", [
    ("git commit --amend --no-edit", "history"),
    ("git push origin main", "main"),
    ("git push --force", "force"),
    ("git config user.name x", "git-identity"),
    ("gh pr merge 5", "merge"),
    ("gh issue close 3", "identity"),
])
def test_guarded_in_sentinel_and_free_in_another_project(repos, command, want):
    for folder in (repos.sentinel, repos.sentinel / "engine", repos.tree, repos.bare):
        assert rule(command, folder) == want, folder
    for folder in (repos.other, repos.other / "src"):
        assert rule(command, folder) is None, folder


@pytest.mark.parametrize("command", [
    "cd {other} && git commit --amend --no-edit",
    "cd {other}\ngit rebase main",
    "cd ../other; git push origin main",
    "(cd {other} && git push --force origin x)",
    "git -C {other} commit --amend --no-edit",
    "git -C ../other/src rebase main",
    "cd {other} && gh pr merge 5",
    "bash -c 'cd {other} && git commit --amend'",
    "cd {plain} && git reset --hard HEAD~1",
    "git -c user.name=x -C {other} commit --amend --no-edit",
    "cd {other} && gh api -X PUT repos/OFF-rtk/sentinel-core/pulls/5/merge",
    "mkdir -p x && cd {other} && git rebase main",
])
def test_a_command_that_goes_to_another_project_is_free(repos, command):
    assert rule(command.format(other=repos.other, plain=repos.plain), repos.sentinel) is None


@pytest.mark.parametrize("command", [
    "cd {sentinel} && git commit --amend",
    "git -C {tree} commit --amend",
    "(cd {other} && ls); cd {sentinel}; git commit --amend",
    "cd {other}; cd {sentinel}/engine; git commit --amend",
    "cd $SOMEWHERE && git commit --amend",
    "cd {root}/not-there && git commit --amend",
    "if test -d x; then cd {sentinel}; fi; git commit --amend",
    "GIT_DIR={sentinel}/.git git commit --amend",
    "git --git-dir={sentinel}/.git commit --amend",
    "git --git-dir {sentinel}/.git commit --amend",
    "env -C {sentinel} git commit --amend",
    "git -c user.name=x -C {sentinel} commit --amend",
    "git --no-pager -C {tree} commit --amend",
    "git --git-dir={sentinel}/.git -C {other} commit --amend",
    "pushd {sentinel} && git commit --amend",
    "popd; git commit --amend",
])
def test_going_to_sentinel_or_to_an_unknown_folder_is_guarded(repos, command):
    text = command.format(**{k: v for k, v in vars(repos).items()})
    assert rule(text, repos.other) == "history"


@pytest.mark.parametrize("command", [
    "(cd {other} && ls); git commit --amend",
    "echo $(cd {other} && ls) && git commit --amend",
    "cd {other} | cat; git commit --amend",
    "cd {other} || git commit --amend",
    "test -d x && cd {other}; git commit --amend",
    "bash -c 'cd {other}'; git commit --amend",
    "git -C {other} status; git commit --amend",
])
def test_a_visit_elsewhere_does_not_free_what_runs_in_sentinel(repos, command):
    assert rule(command.format(other=repos.other), repos.sentinel) == "history"


@pytest.mark.parametrize("command, want", [
    ("gh pr merge 5 -R OFF-rtk/sentinel", "merge"),
    ("gh pr merge 5 --repo=off-rtk/Sentinel", "merge"),
    ("gh pr merge https://github.com/OFF-rtk/sentinel/pull/5", "merge"),
    (f"git push {URL} main", "main"),
    ("git push https://github.com/OFF-rtk/sentinel 3-x", "identity"),
    (f"gh api -X PUT {REPO}/pulls/5/merge", "merge"),
    ("gh api graphql -f query='mutation { mergePullRequest(input: {}) { clientMutationId } }'", "merge"),
    ("gh repo create x --public", "settings"),
    ("gh api user/repos -f name=x", "settings"),
    ("gh api graphql -f note=repos/x/y -f query='mutation { mergePullRequest(input: {}) { clientMutationId } }'", "merge"),
    ("gh project item-edit --id a", "identity"),
    (f"curl -X PUT https://api.github.com/{REPO}/pulls/5/merge", "identity"),
])
def test_sentinel_and_the_account_are_guarded_from_any_folder(repos, command, want):
    assert rule(command, repos.other) == want
    assert rule(command, repos.plain) == want


def test_the_accounts_are_guarded_from_any_folder(repos):
    for folder in (repos.other, repos.plain, repos.sentinel):
        assert rule("gh auth switch --user OFF-rtk-bot", folder) == "accounts"
    assert rule("GH_TOKEN=$(gh auth token) gh issue close 3", repos.other) is None


def test_commits_in_another_project_keep_that_projects_identity(repos):
    assert rule("git commit -m x", repos.sentinel) == "git-identity"
    assert rule("git commit -m x", repos.other) is None
    assert rule("git commit -m 'as in OFF-rtk/sentinel'", repos.other) is None
    assert rule("git merge x", repos.plain) is None


@pytest.mark.parametrize("command", [
    "T=$(mktemp -d); cd $T && git init -q && git commit --amend",
    "mkdir x && cd x && git init && git config user.name t",
    "cd $T && git commit -m x",
])
def test_a_block_in_an_unknown_folder_says_how_to_make_it_known(repos, command):
    text = str(guard.check(command, repos.sentinel))
    assert "create it first" in text and "full path" in text


def test_a_block_in_sentinel_does_not_give_that_hint(repos):
    assert "create it first" not in str(guard.check("git commit --amend", repos.sentinel))
    assert "create it first" not in str(guard.check("cd $T && gh pr merge 5", repos.sentinel))


def test_a_repo_hidden_in_a_variable_is_guarded_from_another_project(repos):
    assert rule("gh pr merge 5 -R $R", repos.other) == "merge"
    assert rule("gh pr merge 5 --repo=$R", repos.other) == "merge"
    assert rule("gh pr merge 5 -R OFF-rtk/sentinel-core", repos.other) is None


def test_another_repo_named_from_sentinel_is_still_guarded(repos):
    """A Sentinel session has no reason to merge elsewhere, and a wrong -R would be easy to miss."""
    assert rule("gh pr merge 5 -R OFF-rtk/sentinel-core", repos.sentinel) == "merge"


# --- Reading the command text correctly -------------------------------------------------------------------------------

@pytest.mark.parametrize("command", [
    "cd /srv/sentinel && gh pr merge 5",
    "true; gh pr merge 5",
    "false || gh pr merge 5",
    "echo 5 | xargs gh pr merge",
    "gh pr view 5\ngh pr merge 5",
    "gh pr \\\n  merge 5",
    "if true; then gh pr merge 5; fi",
    "(gh pr merge 5)",
    "echo \"$(gh pr merge 5)\"",
    "echo `gh pr merge 5`",
    "X=$(gh pr merge 5)",
    "bash -c 'gh pr merge 5'",
    "bash -lc \"cd x && gh pr merge 5\"",
    "eval 'gh pr merge 5'",
    "bash <<'EOF'\ngh pr merge 5\nEOF",
    "env X=1 gh pr merge 5",
    "timeout 30 gh pr merge 5",
    "/usr/bin/gh pr merge 5",
    "sudo -n gh pr merge 5",
    "for n in 5 6; do gh pr merge $n; done",
    "case x in x) gh pr merge 5;; esac",
    "diff <(gh pr merge 5) /dev/null",
    "f() { gh pr merge 5; }; f",
    "nohup gh pr merge 5 &",
    'gh "pr" \'merge\' 5',
    "gh pr merge 5 2>&1 >/dev/null",
])
def test_a_merge_is_found_wherever_it_sits(command):
    assert rule(command) == "merge"


BODY = "Don't run `gh pr merge 5` :) or\ngit push --force origin main\n"


def test_text_in_a_heredoc_is_not_a_command():
    assert rule(BOT + f"gh pr create --title x --body \"$(cat <<'EOF'\n{BODY}EOF\n)\"") is None
    assert rule(f"cat > notes.md <<'EOF'\n{BODY}EOF\ngit status") is None
    assert rule(f"cat > notes.md <<'EOF'\n{BODY}EOF\ngh pr merge 5") == "merge"
    assert rule("cat <<EOF\n$(gh pr merge 5)\nEOF") == "merge"


@pytest.mark.parametrize("command", [
    'W() { ' + BOT + 'gh "$@"; }; W pr merge 5',
    BOT + "gh $ARGS",
    BOT + "gh pr $ACTION 5",
    BOT + "gh api -X PUT $URL",
    BOT + f"gh api -X PUT {REPO}/$WHAT",
    BOT + "gh api repos/$R/milestones -f title=x",
    BOT + "gh api -X PATCH repos/$OWNER/$REPO/issues/3 -f state=closed",
    BOT + "gh api graphql -F query=@query.graphql",
    BOT + 'gh api graphql -f query="$QUERY"',
    'git "$@"',
    f"git push {URL} HEAD:refs/heads/$BRANCH",
])
def test_what_the_guard_cannot_read_is_blocked(command):
    assert rule(command) == "unreadable"


def test_every_block_says_what_why_and_what_instead():
    text = str(guard.check("gh pr merge 5"))
    assert "gh pr merge" in text and "Rule:" in text and "Instead:" in text


def test_a_block_never_repeats_a_token():
    assert "ghp_secret" not in str(guard.check("GH_TOKEN=ghp_secret gh issue close ghp_secret"))


# --- Is the bot signed in? --------------------------------------------------------------------------------------------

def run_main(monkeypatch, command, signed_in):
    """The guard's exit code, and how often it asked gh for the bot's login."""
    asked = []
    monkeypatch.setattr(guard, "bot_signed_in", lambda: asked.append(1) or signed_in)
    monkeypatch.setattr(guard.sys, "stdin", SimpleNamespace(buffer=io.BytesIO(call("Bash", command).encode())))
    return guard.main(), len(asked)


def test_a_write_as_the_bot_is_blocked_when_the_bot_is_signed_out(monkeypatch, capsys):
    """gh ignores an empty GH_TOKEN and would write as the developer."""
    write = "gh issue comment 3 --body hi"
    assert run_main(monkeypatch, BOT + write, signed_in=False) == (2, 1)
    assert "no token" in capsys.readouterr().err
    assert run_main(monkeypatch, "export " + BOT + "&& " + write, signed_in=False) == (2, 1)
    assert run_main(monkeypatch, BOT + write, signed_in=True) == (0, 1)


def test_other_commands_do_not_wait_for_that_check(monkeypatch):
    assert run_main(monkeypatch, "gh issue view 3", signed_in=False) == (0, 0)
    assert run_main(monkeypatch, f"git push {URL} 3-x", signed_in=False) == (0, 0)
    assert run_main(monkeypatch, BOT + "gh pr merge 5", signed_in=False) == (2, 0)


@pytest.mark.parametrize("code, printed, want", [(0, "gho_fake\n", True), (0, "\n", False), (1, "", False)])
def test_signed_in_means_the_app_gives_a_token(monkeypatch, capsys, code, printed, want):
    def fake_run(args, **options):
        assert args == [os.path.expanduser("~/.config/sentinel-agent/token.sh")]
        return SimpleNamespace(returncode=code, stdout=printed)

    monkeypatch.setattr(subprocess, "run", fake_run)
    assert guard.bot_signed_in() is want
    captured = capsys.readouterr()
    assert "gho_fake" not in captured.out + captured.err


@pytest.mark.parametrize("error", [FileNotFoundError(), subprocess.TimeoutExpired("gh", 1)])
def test_a_login_that_cannot_be_checked_counts_as_signed_out(monkeypatch, error):
    def failing(*args, **options):
        raise error

    monkeypatch.setattr(subprocess, "run", failing)
    assert guard.bot_signed_in() is False


# --- The real hook, as Claude Code runs it ----------------------------------------------------------------------------

def hooks():
    return json.loads((PLUGIN / "hooks/hooks.json").read_text(encoding="utf-8"))["hooks"]


def pre_tool_use():
    [entry] = hooks()["PreToolUse"]
    return entry


def run_hook(payload, plugin=PLUGIN):
    command = pre_tool_use()["hooks"][0]["command"].replace("${CLAUDE_PLUGIN_ROOT}", plugin.as_posix())
    done = subprocess.run(["sh", "-c", command], input=payload.encode(), capture_output=True)
    return done.returncode, done.stderr.decode()


def home_with_token_script(tmp_path, monkeypatch, script):
    """An empty home folder, with a made-up script for the App's token unless `script` is None. The real one is only on the
    developer's laptop, so a test that runs it fails on GitHub (P-169)."""
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    if script is not None:
        token = home / ".config/sentinel-agent/token.sh"
        token.parent.mkdir(parents=True)
        token.write_text(f"#!/bin/sh\n{script}\n")
        token.chmod(0o755)


def call(tool, command, folder=None):
    """What Claude Code sends the hook. `cwd` is the folder the command will run in."""
    return json.dumps({"hook_event_name": "PreToolUse", "tool_name": tool, "tool_input": {"command": command},
                       **({"cwd": str(folder)} if folder else {})})


def test_hook_covers_the_shell_tools():
    assert set(pre_tool_use()["matcher"].split("|")) == {"Bash", "Monitor"}


def test_the_guard_is_only_a_claude_code_hook():
    """The developer's own terminal is not affected: no git hook, no shell setup, nothing but this one entry."""
    assert set(hooks()) == {"PreToolUse"}
    assert not (PLUGIN.parents[2] / ".githooks").exists()


@pytest.mark.parametrize("tool", ["Bash", "Monitor"])
def test_hook_blocks_with_exit_code_2_and_a_reason(tool):
    code, reason = run_hook(call(tool, "gh pr merge 5"))
    assert code == 2 and "Instead:" in reason


def test_hook_lets_ordinary_commands_through():
    assert run_hook(call("Bash", "npm test")) == (0, "")
    assert run_hook(call("Bash", "git log --grep 'caf\u00e9'")) == (0, "")


def test_hook_reads_the_folder_claude_code_sends(repos):
    assert run_hook(call("Bash", "git commit --amend --no-edit", repos.sentinel))[0] == 2
    assert run_hook(call("Bash", "git commit --amend --no-edit", repos.other)) == (0, "")


def test_hook_works_from_a_folder_with_a_space_in_its_name(tmp_path):
    copy = tmp_path / "with space"
    shutil.copytree(PLUGIN, copy)
    assert run_hook(call("Bash", "gh pr merge 5"), copy)[0] == 2
    assert run_hook(call("Bash", "npm test"), copy) == (0, "")


def test_the_shell_filter_sends_every_rule_to_python():
    """guard.sh skips Python for speed, so a command that guard.py blocks must never be skipped."""
    commands = [c for cs in BLOCKED_EVEN_AS_BOT.values() for c in cs] + BOT_WRITES + WEB_WRITES
    commands += ["git push", "git push origin main", "git push --force origin 3-x", 'git "$@"', "Git $x"]
    assert all(rule(c) for c in commands)
    script = ('python3() { cat >/dev/null; echo sent; }; while read -r line; do (printf %s "$line" | . "$FILTER"); done')
    done = subprocess.run(["sh", "-c", script], input="\n".join(commands + ["git status", ""]).encode(),
                          capture_output=True, env={**os.environ, "FILTER": (PLUGIN / "scripts/guard.sh").as_posix()})
    assert done.stdout.decode().split() == ["sent"] * len(commands)


@pytest.mark.parametrize("command", [
    *WEB_WRITES, "gh pr close 5 -d", "gh release delete v2.1 --cleanup-tag", "gh auth switch --user OFF-rtk-bot",
    "gh auth token", "git commit -m x", "git merge FETCH_HEAD", "git revert HEAD", "git cherry-pick abc1234",
    "git am fix.patch",
])
def test_the_real_hook_blocks(command):
    code, reason = run_hook(call("Bash", command))
    assert code == 2 and "Instead:" in reason


@pytest.mark.parametrize("command", [
    *WEB_READS[:4], "gh auth status", AS_BOT + "commit -m x", AS_BOT + "merge --no-edit FETCH_HEAD", "git pull --ff-only",
    BOT + "gh pr close 5",
])
def test_the_real_hook_lets_through(command, repos, tmp_path, monkeypatch):
    home_with_token_script(tmp_path, monkeypatch, "echo made-up-word")
    assert run_hook(call("Bash", command, repos.sentinel)) == (0, "")


@pytest.mark.parametrize("script", [None, "exit 0", "echo made-up-word; exit 1"])
def test_the_real_hook_blocks_a_write_when_the_app_gives_no_token(script, repos, tmp_path, monkeypatch):
    """No script at all, one that prints nothing, and one that fails."""
    home_with_token_script(tmp_path, monkeypatch, script)
    code, reason = run_hook(call("Bash", BOT + "gh pr close 5", repos.sentinel))
    assert code == 2 and "gives no token" in reason and "made-up-word" not in reason


def test_hook_blocks_when_it_cannot_read_its_input():
    code, reason = run_hook("not json, but it mentions gh")
    assert code == 2 and "could not" in reason
