# Implementation Plan: [FEATURE NAME]

**Status**: draft <!-- After the developer's yes: "approved by the developer, YYYY-MM-DD". Other sessions read this line. -->
**Branch**: `[branch]` | **Base commit**: `[sha]` | **Date**: [DATE]
**Spec**: `spec.md` | **Trace brief**: `research.md`

## Summary

[The primary requirement, and the technical approach that follows from the trace brief]

## Technical Context

<!-- From the repository and the trace brief, not from assumption. Mark unknowns NEEDS CLARIFICATION. -->

**Language/Version**: [...]
**Primary Dependencies**: [...]
**Storage**: [... or N/A]
**Testing**: [test framework and how tests run]
**Target Platform**: [...]
**Constraints**: [project rules that limit the design: cost, 16 GB of memory, no hosted services, data handling]
**Scale/Scope**: [...]

## Constitution Check

*Gate: checked before design and again after it. A FAIL needs a Complexity Tracking row or a change.*

| Article | Before design | After design | Note |
|---|---|---|---|
| I. Spec first | | | |
| II. Resolve from evidence | | | |
| III. Trace before plan | | | citation check result |
| IV. No claim without a number | | | |
| V. Evaluate every change to detection | | | |
| VI. Privacy, and a public repository | | | |
| VII. Test first | | | |
| VIII. Simplicity | | | frozen contracts kept (D-008) |
| IX. The developer starts and accepts | | | |
| X. On GitHub, as the bot | | | |
| XI. Leave the record | | | architecture docs this changes |

## Design

<!-- How each requirement is met, reusing existing code paths first (Article VIII). Cite the trace
     brief for the current behaviour being changed. -->

| Requirement | Change | Current behaviour (from research.md) |
|---|---|---|
| FR-001 | [what changes, where] | [claim and citation] |

## Test Approach

<!-- Every acceptance scenario gets at least one test, written first, that fails for the reason the
     spec describes (Article VII). A scenario that cannot be tested automatically says why and how it
     will be checked instead. -->

| Scenario | Test type | Test file | Why it fails before the change |
|---|---|---|---|
| US1/AS1 | [unit, integration, end-to-end] | `[path]` | [...] |

## Project Structure

### Documentation (this milestone)

```text
specs/[NNN-name]/
├── spec.md          specify, clarify
├── checklists/      checklist (agent-ticked, citing the spec)
├── research.md      plan, phase 0: trace brief
├── plan.md          plan, phase 1
├── data-model.md    plan, only if relevant
├── contracts/       plan, only if relevant
├── quickstart.md    plan, only if relevant
└── issues/<issue>-<slug>/
    ├── research.md  run: trace brief, when existing code changes
    └── tasks.md     run: tasks (append-only)
```

### Source Code (files this change touches)

```text
[real paths only: files created or edited, and tests]
```

## Issues

<!-- The first issue puts this plan, the spec, the decisions and the diagram on `main`; the others depend on it.
     Whole features, 4 to 8 per milestone (D-020). These texts become public: an open hole may be named, secrets and
     personal data may not (D-053). -->

| # | Issue | Serves | Depends on | Size |
|---|---|---|---|---|
| 1 | Record the spec and plan on `main` | - | - | docs only |

### [N]. [Issue title]

- **What**: [what and why]
- **Acceptance**: [criteria a test can check, one "must not" among them]
- **After the merge**: [what the developer checks after the merge]
- **Labels**: `type:[...]`, `area:[...]`

## Risks

- [What could break, who it affects, how the tests or checks catch it]

## Complexity Tracking

> Fill only when the Constitution Check has a FAIL that is justified.

| Exception | Why needed | Simpler alternative rejected because |
|---|---|---|
| | | |
