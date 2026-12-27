# Tasks: Checks on every pull request

**Input**: issue 5, `specs/001-foundation/spec.md` (US2, FR-008, SC-003), `specs/001-foundation/plan.md`
**Tests**: written first and seen to fail, then committed before the workflow.
**No trace**: no behaviour of existing code changes. Lint and type fixes touch unused imports, needless `f` prefixes,
annotations, comments, a check for `None` in `core/processors/context.py` that was already implied, and the start values
in `main.py`. `engine/tests/test_same_decisions.py` shows that decisions stay the same.

## Phase 1: Tests (US2)

- [X] T001 The workflow runs on every PR, with stable names, no secrets, read-only rights, fixed versions, and nothing
  that hides a failure, in `engine/tests/stack/test_checks.py` (FR-008, SC-003)

## Phase 2: Implementation

- [X] T002 `.github/workflows/checks.yml`; the old `engine/.github/` goes (T001)
- [X] T003 Lint rules in `ruff.toml`; the code follows them (FR-008)
- [X] T004 Type rules in `engine/mypy.ini`; the code follows them (FR-008)
- [X] T005 Docs and records

## Phase 3: Checks

- [X] T006 One commit on the PR breaks a test, a lint rule and a type on purpose: every check turns red. The next commit
  takes it back (US2, first scenario)
- [X] T007 All tests, lint and types on this laptop and on GitHub

## Coverage

| Acceptance criterion | Test task | Implementation task |
|---|---|---|
| Unit and integration tests run on every PR, with Postgres and Redis containers | T001, T007 | T002 |
| Lint and type checks run on every PR | T001, T007 | T002, T003, T004 |
| The workflow uses no repository secrets | T001 | T002 |
| A deliberately failing test turns the PR red | T006 | T002 |
| The developer has made the checks required on main | only the developer can; steps in the PR | - |
