# Tasks: Spec, plan and decisions of M2a on main

**Input**: issue 43, `specs/004-platform/`
**Tests**: documents only, so no new test. Each criterion is checked as the last column says. The merge joins two chains of code for the first time, so all their tests run on the result.

## Phase 1: The merge
- [X] T001 Merge `25-part-down` (engine: issues 19 to 25) and `37-quiet-records` (auditor: issues 26, 27, 37)
- [X] T002 No entry of `.claude/decisions.md` and `docs/journal/problems.md` is lost or twice: the headings of both sides compared with the result
- [X] T003 Merge the draft of M2a: only its five files are new

## Phase 2: Documents
- [X] T004 Trace M1 as built in `specs/004-platform/research.md`; citations checked by the script, and each line read
- [X] T005 Correct `spec.md`, `plan.md`, the checklist and D-080 to D-090
- [X] T006 Say what the developer has and hasn't confirmed, and which issue waits for which decision
- [X] T007 Correct the system design and system spec only where nothing open is touched
- [X] T008 Records: P-092, the missing rows in the index of decisions

## Phase 3: Checks
- [X] T009 All tests of the engine, the auditor, the dashboard and the method on the merged code
- [X] T010 The diff searched for secrets, emails and home folders

## Coverage
| Acceptance criterion | Checked by |
|---|---|
| The plan says exactly what the developer has and hasn't confirmed | T006, by reading |
| D-080, D-081 and D-083 stay open and are written as open, and so do D-085 and D-086, which also differ from the design | T006: all of them are Proposed in `.claude/decisions.md`, with their options in the plan |
| Design and system spec unchanged where a decision is open | T007: the diff of both files has no line about the way of behaviour, Postgres outages, the admin screen or analysts |
| Checks are green | T009, and the checks on GitHub |
| Must not: an open decision is written down as accepted | T006 |
