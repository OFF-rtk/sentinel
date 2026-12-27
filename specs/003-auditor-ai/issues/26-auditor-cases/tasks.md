# Tasks: Cases and a measuring tool for the auditor

**Input**: issue 26, `specs/003-auditor-ai/spec.md` (FR-001 to 003, US1), `plan.md` (Measuring tool)
**Tests**: written first and seen to fail, then committed before the tool and the cases.
No trace: the auditor's code is not changed. How the tool runs each version is in `eval/auditor/README.md`.

## Phase 1: Tests
- [X] T001 At least 150 cases with label, reason and status; the engine's record format; no personal data; labels keep to the written
  policies; the engine's own decision doesn't give the label away, in `eval/auditor/tests/test_cases.py` (FR-001)
- [X] T002 At least 30 pairs that differ in the hidden text only, of different kinds, in both directions, in `test_cases.py` (FR-003)
- [X] T003 `v2.1` and this folder on the same cases with fixed answers, one command, five runs, in `test_measure.py` (FR-002)
- [X] T004 The report: version, model, agreement, cost, time, every miss, unconfirmed labels on line one, in `test_report.py` (US1.1, US1.2)
- [X] T005 Must not: fixed answers look like a measurement, or a model is asked without `--real`, in `test_report.py`, `test_measure.py` (US1.3)

## Phase 2: Implementation
- [X] T006 The cases, by hand: `eval/auditor/cases/`
- [X] T007 `cases.py`, `worker.py`, `measure.py`, `report.py`, `prices.json`
- [X] T008 The tests in the check "Auditor"
- [X] T009 Docs and records

## Phase 3: Checks
- [X] T010 All tests, lint, types; the command by hand
- [X] T011 The diff searched for secrets, emails and home folders

## Coverage
| Acceptance criterion | Test task | Implementation task |
|---|---|---|
| At least 150 cases with a proposed label and a reason, 30 of them pairs | T001, T002 | T006 |
| `v2.1` and today's review on the same cases with fixed answers | T003 | T007 |
| Version, model, agreement, cost, time, every miss | T004 | T007 |
| Unconfirmed labels on the first line | T004 | T007 |
| Must not: a report from fixed answers looks like a measurement | T005 | T007 |
