# Tasks: Auditor and dashboard on the local stack

**Input**: issue 4, `specs/001-foundation/spec.md`, `specs/001-foundation/plan.md`, `research.md` in this folder
**Tests**: written first and seen to fail, then committed before the code.

## Phase 1: Tests (all for US1)

- [X] T001 Traces, policy storage and policy search on real Postgres in `auditor/api/tests/test_storage.py` (FR-003, FR-006)
- [X] T002 A new audit record is reviewed without a webhook; order, failures, two auditors, no key in
  `auditor/api/tests/test_reviews.py` (FR-003, FR-006)
- [X] T003 Own login: password, unknown person, guessing, no sign-up, sign-out, 12 hours, new password, page access in
  `auditor/dashboard/tests/login.test.ts` (FR-006, D-019)
- [X] T004 Data only through the server and only for an admin; new records and steps show up in
  `auditor/dashboard/tests/feed.test.ts` (FR-003, FR-006)
- [X] T005 Rights of each login, the review queue, example data in `engine/tests/stack/test_migrations.py` (FR-004, FR-005)
- [X] T006 Both services in the stack, memory, exact versions, an older `.env` in
  `engine/tests/stack/test_stack_files.py` (FR-002, SC-002)

## Phase 2: Implementation

- [X] T007 Review queue and login tables in `db/migrations/`, example data in `db/seed.sql` (T005)
- [X] T008 Auditor: Postgres, policies stored at the start, reviews from the queue in `auditor/api/` (T001, T002)
- [X] T009 Dashboard: server routes, login, polling, password script in `auditor/dashboard/` (T003, T004)
- [X] T010 Images, `compose.yaml`, `.env.example`, `scripts/create-env.sh` (T006)
- [X] T011 Docs and records (issue: "the auditor docs describe the new setup")

## Phase 3: Checks

- [X] T012 The whole stack from an empty database, used by hand in a browser: login, live feed, investigation; memory
- [ ] T013 All tests of `auditor/api`, `auditor/dashboard`, `engine/tests/stack` and the method

## Coverage

| Acceptance criterion | Test task | Implementation task |
|---|---|---|
| The auditor stores traces and searches policies in local Postgres | T001, T002 | T007, T008 |
| Analysts log in through the dashboard's own login | T003 | T007, T009 |
| The dashboard reads through its server, and the live feed still updates | T004, T012 | T009 |
| Both services start with the rest of the stack | T006, T012 | T010 |
| The auditor docs describe the new setup | read against the code | T011 |
