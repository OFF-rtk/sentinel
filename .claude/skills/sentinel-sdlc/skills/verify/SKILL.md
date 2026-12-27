---
name: verify
description: Prepares the developer's check after a merge. Confirms the merge landed as expected, then gives the exact steps to run, what a pass looks like, and what to do when it fails. Use when a PR has been merged, a card is in Production verification, or the developer asks how to check it.
---

# verify: after the merge

Rules: `core/constitution.md` (Article IX) and `.claude/sdlc.md` (Definition of done). Where this file differs, they win.
The developer does the check and closes the issue; you prepare it and stay for what fails.

## Inputs
- A merged PR and its issue `<N>`; the PR's "After the merge" section.

## Outputs
- Steps the developer can run as they are, in Bash, each with what they should see.
- When it fails: the failure written on the issue, and a proposal for what to do.

## Board moves
QA → Production verification, after the merge. Closing the issue moves it to Done.

## Hard stops
- **Never close the issue.** Closing it is the developer saying "it works where it runs".
- **Never call something verified that only ran on your side.** Your own check is a help, not the verification.
- **A fix is a new issue and a new PR.** Undoing a merge is the developer's choice.
- **A failure that shows a hole** may be named on the issue (D-053). A password that may still work and personal data are
  reported in the chat only.

## Steps
1. **Did the merge land?** The PR is merged and the issue still open:
   ```bash
   gh pr view <PR> --repo OFF-rtk/sentinel --json state,mergedAt,mergeCommit
   gh issue view <N> --repo OFF-rtk/sentinel --json state,assignees
   ```
   Then move the card and assign the developer. If the merge closed the issue, tell the developer; they reopen it.
   ```bash
   GH_TOKEN=$(gh auth token --user OFF-rtk-bot) gh issue edit <N> --repo OFF-rtk/sentinel --add-assignee OFF-rtk --remove-assignee OFF-rtk-bot
   python3 .claude/skills/sentinel-sdlc/scripts/board.py move <N> "Production verification"
   ```
2. **Where it runs**, by what exists today:

   | What changed | Where to check it |
   |---|---|
   | The method (skills, guard, docs) | The main folder after a pull, in a **new** session: hooks load when a session starts |
   | The engine, auditor, dashboard or an app, before M5 | The local stack, started from `main` as the README says |
   | The same, after M5 | The deployed system, once it runs this merge |

3. **Give the steps**, at most 10: which folder, the command, what they should see. The developer is new to Linux. Include
   one thing that must **not** happen. Start with the pull, in the main folder:
   ```bash
   git switch main && git pull --ff-only
   ```
4. **Ask one question**: did it pass?
   - **Yes**: ask the developer to close the issue on GitHub. Check the Definition of done: the records and the post draft.
     Offer the command that removes this issue's worktree, for them to run.
   - **No**: get the exact output, find the cause, add it to `docs/journal/problems.md` in the fix's PR, and write both on
     the issue. Recommend one: a new issue to fix it (normal), or a PR that undoes the merge (when `main` is unusable).
     Create it only on the developer's yes.
   ```bash
   GH_TOKEN=$(gh auth token --user OFF-rtk-bot) gh issue comment <N> --repo OFF-rtk/sentinel --body-file <file>
   ```
