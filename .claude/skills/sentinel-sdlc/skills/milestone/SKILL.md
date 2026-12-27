---
name: milestone
description: Proposes the next milestone and, once the developer approves it, writes its spec (what and why, no technology), settles open questions from evidence, and checks the spec against a short checklist. Use when the developer asks what comes next, wants a new milestone, or wants a spec written for one.
---

# milestone: propose it, then write its spec

Rules: `core/constitution.md` (Articles I and II) and `.claude/sdlc.md` (steps 1 to 4). Read both first; where this file
differs, they win. This is the coordinator's work (D-023).

## Inputs
- `docs/remaster-plan.md` (the milestones already agreed, in order), `.claude/knowledge-base.md`, `.claude/decisions.md`,
  `docs/journal/problems.md`, `docs/case-study-draftkings-2022.md`.
- The system spec, once it exists (`docs/architecture-docs.md` names it).
- What earlier milestones left open: Known limits in their PRs, and open issues.

## Outputs
- A milestone the developer approved: a name, a goal in one paragraph, a "done when" that can be shown.
- `specs/<NNN-name>/spec.md` (next free number) and `specs/<NNN-name>/checklists/requirements.md`, committed locally.
- Nothing on GitHub: `plan` creates the milestone with its issues, once the plan is approved.

## Board moves
None. A milestone has no card; its issues get theirs in `plan`.

## Hard stops
- **The developer's approval of the milestone**, in the chat, before its spec is written.
- **A blocking question that no evidence settles.** Ask in the chat: all questions at once, each with a recommended answer.
- **Something that contradicts an Accepted decision**: show both sides. Only the developer reverses a decision.
- **The spec will be public.** An open hole may be named (D-053); a secret, a password that may still work and personal data
  may not. Those stay in the local workspace.

## Steps
1. **Read the inputs.** Start from the next milestone in the remaster plan. If what was learned since says otherwise,
   say so.
2. **Propose one milestone**, in plain words, for a developer who is learning:
   - name, goal, and "done when": each point something they can watch happen;
   - which parts of the remaster plan it covers, and what it leaves for later;
   - why this one next, and what was rejected and why;
   - its size: about a week. Bigger means split it;
   - the post it gives (D-006).

   End with one question: approve it? Change it until they say yes.
3. **After the yes, keep the approved name, goal and "done when"** word for word: they open the spec, and become the
   milestone's text on GitHub later.
4. **Write the spec** from `core/templates/spec.md`. What and why only. Include the "must not" outcomes: a genuine user
   locked out, a cash-out let through, a character typed that is stored.
5. **Settle the questions** (`sdlc.md`, step 3). Look at evidence first. Write each answer under Clarifications with its
   source: `agent-resolved` with a citation, `agent assumption` with a reason, or `answered by developer`.
6. **Check the spec** in `checklists/requirements.md`, from `core/templates/checklist.md`: at most 12 questions, only where a
   gap would get the wrong thing built. Judge each one yourself, cite the spec section, and fix the spec where it fails.
   Always ask: can a test be written from every scenario? Is every success criterion a number someone can measure?
   Does any technology appear?
7. **Commit locally** as the bot (`run` shows how). Tell the developer in a few lines what the spec says, which answers are
   your assumptions, and what is out of scope.
8. **Go straight on to `plan`** unless a hard stop holds you. The spec has no approval of its own: the developer approves
   it together with the plan.
