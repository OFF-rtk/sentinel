# Tasks: Measure the old and the new review

**Input**: issue 28, `specs/003-auditor-ai/spec.md` (FR-001 to 003, SC-001 to 003), `plan.md` (part 3)
**Tests**: written first and seen to fail, then committed before the tool's change and the cases.
No trace: neither the auditor nor the engine is changed.

## Phase 1: Tests
- [ ] T001 At least 30 held-out cases, about half let through, in records that the engine could have written, in `eval/auditor/tests/test_held_out.py` (FR-001, FR-003)
- [ ] T002 The held-out cases stand apart in every part of the report, in `test_report.py` (US1.1, SC-001)
- [ ] T003 A refused answer doesn't hide the cost of the others, and refused and cut-off answers are counted per model, in `test_report.py` (SC-003)
- [ ] T004 One command runs both sets, in `test_measure.py` (FR-002)

## Phase 2: Implementation
- [ ] T005 The held-out cases, by hand, without a look at the prompts or the search: `eval/auditor/held-out/`
- [ ] T006 `cases.py`, `measure.py`, `report.py`
- [ ] T007 The developer's page: key, cost, time, commands, labels, what the result can show
- [ ] T008 Docs and records

## Phase 3: Checks
- [ ] T009 The simple rules on the held-out cases, once and after they are finished; no case changed because of it
- [ ] T010 All tests, lint, types; the command by hand with fixed answers
- [ ] T011 The diff searched for secrets, emails and home folders

## Phase 4: Waits for the developer
- [ ] T012 Labels checked by the developer
- [ ] T013 Both versions measured with the developer's key, the report committed with its numbers (SC-001 to SC-003)

## Coverage
| Acceptance criterion | Test task | Done by |
|---|---|---|
| Agreement with confirmed labels, cost and time for both | T002, T003 | T013, waits for T012 and the key |
| How many hidden instructions changed the recommendation | T001, T002 | T013 |
| Every miss is listed | T002 | T013 |
| Must not: a number without its version and number of cases | T002 | T006 |
