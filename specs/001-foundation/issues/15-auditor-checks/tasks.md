# Tasks: Checks for the auditor and dashboard

**Input**: issue 15, `specs/001-foundation/spec.md` (US2, FR-008, SC-003), `specs/001-foundation/plan.md`
**Tests**: written first and seen to fail, then committed before the workflow.
**No trace**: nothing changes how the auditor reviews or what the dashboard shows. The PR lists every edit to existing code.

## Phase 1: Tests (US2)

- [X] T001 The two checks run on every PR and can't be skipped; they run all tests, lint and types; no key of an AI provider;
  the versions are those of the images, in `engine/tests/stack/test_checks.py` (FR-008, SC-003)

## Phase 2: Implementation

- [X] T002 The jobs in `.github/workflows/checks.yml` are on, with their downloads kept between runs (T001)
- [X] T003 The dashboard's tests run on a new Postgres, in `auditor/dashboard/tests/database.ts` (SC-003)
- [X] T004 `auditor` is linted (`ruff.toml`); the code follows the rules (FR-008)
- [X] T005 Type rules in `auditor/api/mypy.ini`; the code follows them (FR-008)
- [X] T006 The dashboard's 5 ESLint errors (FR-008)
- [X] T007 Docs and records, with the two points from the review of PR 14

## Phase 3: Checks

- [ ] T008 One commit on the PR breaks a test in each part on purpose: both checks turn red. The next commit takes it back
  (US2, first scenario)
- [ ] T009 All tests, lint and types on this laptop and on GitHub
- [X] T010 The changed pages used by hand in Firefox and Chromium

## Coverage

| Acceptance criterion | Test task | Implementation task |
|---|---|---|
| Both checks run on every PR, and `auditor` is no longer left out in `ruff.toml` | T001, T009 | T002, T004 |
| The auditor's tests, lint and type check run and pass | T001, T009 | T002, T004, T005 |
| The dashboard's tests, lint and type check run and pass | T001, T009 | T002, T003, T006 |
| Findings are fixed without changing how the auditor reviews; what is ignored is listed | its 16 tests; every edit is listed in the PR | T004, T005, T006 |
| No repository secrets and no AI provider key | T001 | T002 |
| A deliberately failing test turns each of the two checks red | T008 | T002 |
| The developer has made both checks required on `main` | only the developer can; steps in the PR | - |
