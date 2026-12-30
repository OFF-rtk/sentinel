---
name: plan
description: Turns a milestone's spec into a design the developer can approve - the plan, its decisions with what was rejected, a diagram, and the full text of every issue - and, after the approval, creates the milestone and its issues on GitHub. Use when a milestone's spec is ready, or the developer asks for a plan, a design or the issues of a milestone.
---

# plan: the design, up to the developer's approval

Rules: `core/constitution.md` and `.claude/sdlc.md` (steps 5 and 6). Read both first; where this file differs, they win.
This is the coordinator's work (D-023).

## Inputs
- `specs/<NNN-name>/spec.md` with no open question that blocks the design.
- `.claude/decisions.md` and `docs/architecture-docs.md`: what is already decided is used, not decided again.

## Outputs
- `specs/<NNN-name>/plan.md`, and `research.md` beside it when the design rests on existing code.
- New entries in `.claude/decisions.md`; a diagram when components or connections change.
- After the approval: the GitHub milestone, and in it one issue per part, in Todo.

## Board moves
No card → Todo, for each new issue.

## Hard stops
- **The developer's approval.** Nothing is created on GitHub or started before it.
- **A paid service, a new account, or a reversed decision**: a separate question, even inside an approved plan.
- **Issue texts are public.** An open hole may be named, with its numbers (D-053). A secret, a password that may still work and
  personal data may not: they go to the session in the brief, never on GitHub.

## Steps
1. **Trace** the code the design builds on, as in `run` step 1.
2. **Design** from `core/templates/plan.md`: components, how data flows, what each part promises the others, how each
   scenario is tested. The smallest design that meets the spec, behind the frozen contracts (D-008). Fill in the
   constitution check before and after.
3. **Decisions.** Each significant choice gets the next free number: what was chosen, why, and what was rejected and why.
   Status **Proposed**. For anything that may have changed (a price, a limit, a library's behaviour), read the current
   source and note the date.
4. **Diagram**: Mermaid source and a rendered picture, where `docs/architecture-docs.md` lists the system diagram.
5. **Issues**, in the plan's Issues section: a table, then each issue's text:
   - what and why, and the `FR-###` / `SC-###` it serves;
   - acceptance criteria a test can check, one "must not" among them;
   - what the developer will check after the merge;
   - labels `type:...` and `area:...`;
   - from M3 on, for a detection change: the numbers it must report (D-024).

   Each issue is a whole feature, 4 to 8 per milestone (D-020). **The first issue puts the spec, plan and decisions on
   `main`**, and names the local branch they wait on; all others depend on it, because their sessions start from `main`.
6. **Check yourself**: every requirement and criterion has an issue; no issue lacks one; no two issues that can run
   together change the same files; the plan contradicts no Accepted decision. Fix what fails.
7. **Present it** for a developer who is learning: what will be built in plain words, the diagram, each decision with your
   recommendation and what was rejected, the issues in order, and your assumptions. One question, at the end.
   Do they approve the plan?
8. **After the yes**, write the approval at the top of the plan, as `**Status**: approved by the developer, <date>`. Set its
   decisions to **Accepted**. Commit all of it locally as the bot (`run` shows how).
9. **Create the milestone, then its issues.** First check the approval in the committed plan. No such status line: stop.
   ```bash
   git show <branch>:specs/<NNN-name>/plan.md
   ```
   The milestone:
   ```bash
   GH_TOKEN=$(~/.config/sentinel-agent/token.sh) gh api repos/OFF-rtk/sentinel/milestones -f title="<name>" -f description="<goal and done when>"
   ```
   Then each issue, with its text in a file (a missing label is created first):
   ```bash
   GH_TOKEN=$(~/.config/sentinel-agent/token.sh) gh label create "<label>" --repo OFF-rtk/sentinel --description "<meaning>"
   GH_TOKEN=$(~/.config/sentinel-agent/token.sh) gh issue create --repo OFF-rtk/sentinel --title "<title>" --milestone "<name>" --label "<labels>" --body-file <file>
   python3 .claude/skills/sentinel-sdlc/scripts/board.py add <N>
   ```
   At the end, `board.py show` must list every new issue under Todo. Then write the real issue numbers into the plan.
10. **Go on to `sync`**, which starts the first issue.
