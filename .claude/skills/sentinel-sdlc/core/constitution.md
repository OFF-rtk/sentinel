# Sentinel constitution

The rules every change must keep, whoever makes it. `sdlc.md` says how work moves from milestone to done; this says
what may not be broken on the way. Nothing here is new: each article names the decision or document it comes from.

## Articles

### I. Spec first
Source: `sdlc.md` steps 2 and 6, D-007.

- Each milestone has a spec, which says **what** is needed and **why**. It names no technologies, files or code
  structure; those belong in the plan.
- User stories have a priority and Given/When/Then scenarios, "must not" outcomes included. Requirements are numbered
  `FR-###`; success criteria are numbered `SC-###` and can be measured.
- An issue links the requirements it serves. A new requirement that turns up during the work is confirmed by the
  developer and added to the spec, then the plan, before it is built.

### II. Resolve from evidence, never guess
Source: `CLAUDE.md` hard rules, `sdlc.md` step 3.

- Look for the answer first: the code (cited `path:line`), a decision, the knowledge base, the issue. Record it as
  **agent-resolved**, with its source.
- When nothing settles it and the work can go on, take the recommended answer, label it **agent assumption** with the
  reason, and list it in the PR so the developer can overturn it.
- When nothing settles it and it blocks the work, ask (Article IX). A spec holds at most 3 `[NEEDS CLARIFICATION]`
  markers.
- An agent's judgement is never recorded as the developer's answer.

### III. Trace before plan
Source: `sdlc.md` step 5.

- Before changing existing code, write down how it behaves today, from reading the function itself, not its name.
- Every claim about behaviour cites `path:line`. A claim of completeness ("the only place that...") states the search
  behind it.
- The trace ends with **Not verifiable locally** and **Open questions**; "none" is a valid entry.
- `scripts/check_citations.py` checks the citations. A claim that fails is removed or becomes an open question.

### IV. No claim without a number
Source: `CLAUDE.md` hard rules, D-001, D-012.

- Nothing says that Sentinel stops, detects or is fast unless a measured result in the repo backs it, with the commit it
  was measured on. This covers code comments, docs, PRs, the case study and posts.
- Honest limits are part of every result: what Sentinel did not catch is reported, not hidden.
- A bug is fixed when a test, a number or a commit shows it. Until then its entry stays Open.

### V. Evaluate every change to detection
Source: `sdlc.md` step 7, D-024, D-027.

- From M3 on, a change to thresholds, models, features, signals or prompts replays the same recordings. The PR shows the
  numbers before and after. A drop is fixed, or explained and accepted by the developer.
- Before M3, a change that alters what the engine sees says so in its PR, so that M3 can measure its effect.
- At most 5% of genuine users are challenged and 0.5% blocked.
- `v2.1` stays exactly as imported, so it can always be measured.

### VI. Privacy, and a public repository
Source: D-012, D-026, D-042, D-053, `CLAUDE.md` hard rules.

- Telemetry holds timing and key categories, never the characters typed. It expires, and a profile can be deleted.
  One exception (D-042): characters that match Sentinel's own challenge sentence may be sent. They are checked, never stored.
- Test data is made up or recorded with consent. The demo app never uses a real company's name, branding or look.
- Secrets come from the environment. They are never committed, printed, logged or shown to a model.
- **This repository is public, and a push cannot be taken back.** Write every file, commit, issue and PR for strangers to
  read: no secrets, emails, home folders, work accounts or notes about the developer.
- **An open hole may be named**, with its numbers, in specs, issues, PRs and records (D-053). When it is fixed, the text says so.
  Never with it: a secret, a password that may still work, or personal data. A privacy finding goes to the coordinator only, in
  the session's report.

### VII. Test first (not negotiable)
Source: `sdlc.md` step 7.

- Tests come from the acceptance criteria and are written before the code. Each one is seen to fail for the right
  reason, and is committed, before the code that makes it pass.
- An approved test is never weakened to get it to pass. If a test looks wrong, stop and ask.
- Every criterion has a test, or the PR says why it cannot have one and how it was checked instead.
- Tests and development need no hosted service and no personal account (D-017, D-018).

### VIII. Simplicity
Source: `sdlc.md` step 8, D-008, D-020.

- Make the smallest change that meets the issue. Reuse what exists before adding something new. Nothing speculative.
- The v2.1 request and response formats and the audit log format are frozen contracts: the insides change behind them.
  From M2, connecting apps get a second, versioned contract (D-031).
- An added layer, dependency or abstraction is justified in the plan, or removed.
- An issue is a whole feature with one PR. A PR that carries two unrelated changes is split.

### IX. The developer starts and accepts; agents work in between
Source: `sdlc.md` (Sessions), D-020, D-023.

- The green light is the developer's approval of a milestone's plan. Agents write and review the code. The developer reads
  the explanation, QAs, merges, checks `main` and closes the issue.
- In between, an agent runs every step itself, without asking "shall I continue?". It stops only for:
  1. a blocking question that no evidence settles (Article II);
  2. a conflict with this constitution that cannot be designed away;
  3. a new requirement (Article I);
  4. an approved test that looks wrong (Article VII);
  5. something it cannot reach, run or check itself, such as an account or a production setting;
  6. an action only the developer may take (Article X);
  7. the hand-over.
- To stop, it asks every question at once, each with a recommended answer (the `ask` skill). The agent never quietly skips
  a check: the PR says what was not checked and why.

### X. On GitHub, as the bot, and reversible
Source: `CLAUDE.md` hard rules, `sdlc.md` (Tooling), D-010, D-023.

- State lives on GitHub: the board, issues and PRs. Every GitHub write is made as **sentinel-agents-rtk[bot]**, with no exceptions.
- Agents push feature branches and open PRs. They never merge, approve, push to `main`, force-push, rewrite pushed
  history, or change settings, visibility, protection, secrets or collaborators.
- One issue, one branch, one PR, in its own worktree. Commits keep the attribution lines the environment provides.
- The guard hook (`scripts/guard.py`) catches these mistakes; getting around it breaks this article. Write GitHub commands
  out plainly enough for it to read.

### XI. Leave the record
Source: D-004 to D-006, `sdlc.md` (The records, Definition of done).

- Decisions, problems with their fixes, and every architecture doc the change made wrong are updated in the same PR.
- Facts only. What an agent thinks the developer prefers is not written down as the developer's view.
- Agents draft posts; only the developer posts.

## How each article is held

| Article | Held by |
|---|---|
| III | Script: `check_citations.py` |
| X | Script: the guard hook. GitHub: `main` is protected |
| All others | The agent checks itself before the PR is ready; the reviewer session checks again |

A rule that matters should move from the last row to a script when one can check it.

## Changing this file

- When a template, skill or plan conflicts with this file, this file wins. When it conflicts with an Accepted decision,
  `CLAUDE.md` or `sdlc.md`, they win, and this file is corrected in the same PR.
- It changes only through a PR the developer approves, with a new decision when a rule itself changes.

Adapted from the constitution of the developer's OpsAgent project, whose structure follows GitHub Spec Kit (MIT,
`SPEC-KIT-LICENSE`).

**Version**: 1.2.0 | **Date**: 2026-12-27
