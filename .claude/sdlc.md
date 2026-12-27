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
- One reviewable change each (about 30 minutes to review when it has product code). Links its `FR-###` / `SC-###`.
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
| Coordinator | the developer | milestones, specs, plans, issues; starts and briefs the other sessions; reports what is ready | never |
| `#<issue> <title>` | coordinator, `claude --bg -w <branch> -n ...` | one issue: tests first, code, records, draft PR, checks | PR ready for review (resumes for fixes) |
| `Review #<pr> <title>` | coordinator, when a PR is ready | reviews the PR, posts the review on GitHub as the bot, reports to the coordinator | review posted |
| Posts | the developer | discusses and edits post drafts in `docs/journal/posts/` | when the developer closes it |

At most 2 developer sessions and 1 reviewer at once. The coordinator messages a running session with `SendMessage`,
and asks to be told when it goes idle instead of polling.

## Tooling
OpsAgent's method runs through its `opsagent-sdlc` plugin (skills, guard hook, board helper, citation check).
Building a `sentinel-sdlc` version from it is milestone 0's work, once D-008 and D-009 decide where the code lives.
Until then, this file is followed by hand.
