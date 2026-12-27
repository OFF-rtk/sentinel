# Tasks: Docs match the code

**Input**: issue 6 with its comments, `specs/001-foundation/spec.md` (US5, FR-011), `specs/001-foundation/plan.md`
**Tests**: written first and seen to fail, then committed before the code.
**No trace**: the only behaviour that changes is the version number that the engine reports.

## Phase 1: Tests (US5)

- [X] T001 `/health`, the API description, the navigator, the audit record and the docs give one version number, in
  `engine/tests/test_version.py` (FR-011, D-7)

## Phase 2: Implementation

- [X] T002 The number stands once, in `engine/core/version.py` (T001)
- [X] T003 The engine docs, each compared with the code (D-1, D-3, D-4, D-5, D-8)
- [X] T004 The auditor, dashboard and attacks docs
- [X] T005 A note that the old demo app and its docs are frozen (D-2, D-6)
- [X] T006 The leftovers from the reviews, listed in the comments of issue 6
- [X] T007 Records: D-043, the decisions that merges accepted, the problems, the plan, and how M0 ended

## Phase 3: Checks

- [X] T008 Every command of the READMEs from a fresh clone
- [X] T009 All tests, lint and types on this laptop and on GitHub

## Coverage

| Acceptance criterion | Test task | Implementation task |
|---|---|---|
| The eight known mismatches (D-1 to D-8) are fixed | T001 for D-7; the others are compared by hand, listed one by one in the PR | T002, T003, T005 |
| The engine reports one version number everywhere | T001 | T002 |
| Commands and paths in the READMEs work from a fresh clone | T008 | T003, T004 |
