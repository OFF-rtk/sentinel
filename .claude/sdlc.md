# Way of working: spec-driven, GitHub-driven, solo developer with agents

Adapted from the developer's OpsAgent method (`.claude/sdlc.md` in the OpsAgent repo), which is modelled
on GitHub Spec Kit. Sentinel adds two things OpsAgent doesn't have: **every step leaves records** (decisions, problems,
working style, posts), and **every claim needs a measured number**. GitHub is the source of truth for state.

## The flow
```
Milestone ──► spec ──► clarify ──► checklist ──► plan (+ decisions, diagram) ──► issues
                                                                                   │
                     ┌─────────────────────────────────────────────────────────────┘
                     ▼
   per issue: branch ──► tests first ──► implement ──► eval (before → after) ──► converge ──► draft PR ──► CI
              ──► developer QA ──► approve + merge ──► verify ──► close ──► records + post draft
```

### 1. Milestone
- A GitHub milestone with a one-paragraph goal and a definition of done that can be demonstrated.
- About a week of work. Agents propose; the developer approves before its spec is written.

### 2. Spec: `specs/<NNN-name>/spec.md`
- **What and why only**: no technologies, files or code structure.
- Prioritised user stories with Given/When/Then scenarios (including "must not" outcomes), requirements `FR-###`,
  measurable success criteria `SC-###`, edge cases, assumptions, out of scope.
- At most 3 `[NEEDS CLARIFICATION]` markers; everything else becomes a labelled assumption.
- Self-check in `specs/<NNN>/checklists/requirements.md`.

### 3. Clarify
- Settle each question from evidence first (code cited `path:line`, decisions, knowledge base). Label each answer
  `agent-resolved` (with source), `agent assumption` (with why), or `answered by developer`.
- Ask the developer only what evidence can't settle, **all questions at once**, each with a recommended answer.

### 4. Checklist
- At most 12 items where a gap would get the wrong thing built; the agent checks each against the spec and fixes the spec.

### 5. Plan: `specs/<NNN>/plan.md`
- Components, data flow, contracts, and a diagram in `docs/architecture/` for the developer's approval.
- Every significant choice becomes an entry in `.claude/decisions.md`, with what was rejected and why.
- Before changing existing code, a **trace** of how it behaves today, cited `path:line`.

### 6. Issues
- A whole feature each, about 4–8 per milestone (D-020). Links its `FR-###` / `SC-###`.
  Acceptance criteria a test can check. Labels: `type:feature|fix|chore|docs|eval`, `area:<component>`, `needs-input`.
- Agents create the milestone and issues only after the developer approves the plan.

### 7. Implement
- Branch `<issue-number>-<short-slug>`. **Tests first**: they fail for the right reason, then the code makes them pass.
  Never weaken an approved test; if one looks wrong, stop and ask.
- **Evaluation gate**: once M3 has a baseline, a change to thresholds, models, features, signals or prompts replays
  the same recordings and puts the before → after numbers in the PR (D-024). A drop is either fixed or explained and
  accepted by the developer. Before M3, a change that alters what the engine sees says so in its PR, so M3 can
  measure its effect.

### 8. Converge, 9. Pull request, 10. Review fixes
- As in OpsAgent: compare the diff with the issue, spec and plan; one PR per issue, `Part of #N` (never `Closes`);
  the description teaches what changed, why, what was rejected, what fails without it, how it's tested, how to QA it,
  and 2–4 interview questions about the change. Agents never merge.

## The records (D-004 to D-006)
Each one is written as the work happens, not reconstructed later.

### Decisions: `.claude/decisions.md`
- ID, decision, who decided and when, status (Accepted / Proposed / Open / Superseded), what was rejected, why.

### Problems and fixes: `docs/journal/problems.md`
- Every bug, failed test, wrong assumption, broken tool or bad result. Entry: `P-###`, what we saw, the cause, how we
  found it, the fix (who did what), how we know it's fixed (test, number or commit), and the lesson.
- A problem stays **Open** until its fix is verified. A fix with no test or measurement says so.

### How the developer works: `docs/journal/how-i-work.md`
- Kept in the local workspace, not in this public repo, until the developer confirms it (D-026).
- Observations of the developer's working style, each with the date and what showed it (a request, a correction, a
  review comment). The agent records what it saw; the developer confirms before anything moves into the portfolio.

### Build in public: `docs/journal/posts/`
- When a milestone closes, or a problem is worth telling, the agent drafts a post: a LinkedIn version and an X version
  (a single post or a short thread) in its own folder, `docs/journal/posts/<NNN>-<slug>/`, from
  `docs/journal/posts/TEMPLATE.md`:
  - `post.md`: the LinkedIn and X text, the evidence, the status and, once posted, the links;
  - `media/`: everything attached to the post (charts, diagrams, screenshots, short clips), each made from data or
    code in the repo, with the script or source that made it named in `post.md`.
- Drafts only. The developer edits and posts them; the agent never posts. Once posted, the developer adds the links.
- Posts follow the "no claim without a number" rule and never contain secrets, private URLs or user data.

## Definition of done for an issue
1. PR merged by the developer and verified.
2. Decisions made along the way are in `decisions.md`.
3. Anything that went wrong is in `problems.md`, with its fix.
4. New observations are in `how-i-work.md`.
5. If it changed what Sentinel can show against the 2022 attack, the case study's Results and Log are updated.
6. Every architecture doc the change made wrong is updated in the same PR (`docs/architecture-docs.md`); the PR
   description lists them, or says "no architecture docs affected" and why. A stale doc is a review failure.
7. If it closes a milestone or makes a good story, a post draft exists.

## Sessions (D-023)
| Session | Started by | Does | Ends |
|---|---|---|---|
| Coordinator | the developer, in the repo's main folder (`sentinel/`), so that the skills and the guard load | milestones, specs, plans, issues; starts and briefs the other sessions; reports what is ready | never |
| `#<issue> <title>` | coordinator, `claude --bg -w <branch> -n ...` | one issue: tests first, code, records, draft PR, checks | PR ready for review (resumes for fixes) |
| `Review #<pr> <title>` | coordinator, when a PR is ready | reviews the PR, posts the review on GitHub as the bot, reports to the coordinator | review posted |
| Posts | the developer | discusses and edits post drafts in `docs/journal/posts/` | when the developer closes it |

At most 2 developer sessions and 1 reviewer at once. The coordinator messages a running session with `SendMessage`,
and asks to be told when it goes idle instead of polling.

## Tooling
The method runs through the `sentinel-sdlc` plugin in `.claude/skills/sentinel-sdlc/`, adapted from OpsAgent's (D-028).
The skills say how; this file says what, and wins when they differ. Tests: `tests/` in that folder.

| Part | What it does |
|---|---|
| `/sentinel-sdlc:milestone`, `plan`, `sync` | The coordinator's: steps 1 to 4, steps 5 and 6, and reading GitHub to start or brief sessions |
| `/sentinel-sdlc:start`, `run`, `ask`, `fix` | A developer session's: take the issue, steps 7 to 9, questions, step 10 |
| `/sentinel-sdlc:review` | The reviewer session's. A privacy finding goes to the coordinator, never on GitHub; an open hole may be named (D-053) |
| `/sentinel-sdlc:verify` | The developer's check after the merge |
| `core/` | The constitution (the rules no change may break) and the templates |
| `scripts/guard.py` | Runs before every shell command of a Claude Code session. Blocks merging, approving, pushing to `main`, force-pushing, rewriting history, settings, changing who is signed in to `gh`, and commits or GitHub writes as anyone but the bot. Work in another project's folder is left alone |
| `scripts/check_citations.py` | Checks that every `path:line` in a trace exists |
| `scripts/board.py` | Reads the board and moves cards, as the bot |

- **When it applies**: a session loads the plugin when it starts, from the folder it starts in. So a change works after
  the merge, a pull, and a **new** session opened in this repo's main folder or one of its worktrees. A session opened in
  a parent folder has neither the skills nor the guard, and nothing warns about it. An ordinary terminal is never affected.
- **Identity**: agents write as sentinel-agents-rtk[bot] (the GitHub App, D-160). `GH_TOKEN=$(~/.config/sentinel-agent/token.sh) gh ...`; commits with
  `git -c user.name=... -c user.email=...`, never `git config`; pushes to `https://x-access-token@github.com/OFF-rtk/sentinel.git`.

- **The App's files** are only on the developer's laptop, in `~/.config/sentinel-agent/`: its key, `token.sh` (a token for an hour) and
  `credential.sh` (for git). `.git/config` names the last one for `https://x-access-token@github.com`, after an empty entry, so that git can't
  fall back to the developer's login. Never print, copy or commit them.
- **Few writes** (P-168): one comment instead of three, new issues and PRs one at a time with some minutes between them, never many at once, and long
  reviews as a file with a short comment.

### The board
**The developer moves the cards** (D-160): an App can't see a project of a personal account, and OFF-rtk-bot is hidden. New issues come onto the board by
themselves (GitHub's auto-add), and a closed one moves to Done. Agents skip every card move, name the card and its new column whenever something changes, and
use the labels `in-progress` and `needs-input`. The table says what each column means; the last column holds again once agents can see the board.

A GitHub Project of OFF-rtk, every issue on it. Its number is `board_number` in
`.claude/skills/sentinel-sdlc/config.json` (2, "Sentinel"). `board.py check` tells whether the board is set up right.

| Status | Meaning | Moved there by |
|---|---|---|
| Todo | Issue written, in a milestone | coordinator |
| In progress | A developer session is working on it, or on review points | developer session |
| Needs input | A question waits for the developer; label `needs-input` | developer session |
| Testing | Draft PR open: checks, then the agent review | developer session |
| QA | Reviewed, nothing left to fix; the developer QAs and merges | coordinator |
| Production verification | Merged; the developer checks it where it runs (`main` on the laptop until M5) | coordinator |
| Done | The developer confirmed it and closed the issue | the board, on close |
