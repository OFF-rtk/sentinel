# Tasks: Every app has its own keys and data

**Input**: issue 44, `specs/004-platform/` (US1, FR-001 to FR-004, SC-001, SC-002, SC-007), `research.md`
**Tests**: written first and seen to fail

## Phase 1: Tests
- [x] T001 [US1] Two apps, one user name: every address, everything kept, in `engine/tests/test_apps.py` (US1.4, US1.7, SC-001)
- [x] T002 [US1] The second check alone: the engine's own statements asking for the other app, no app set, a connection that served another app, for each login, in `engine/tests/stack/test_app_rules.py` (FR-003, SC-001)
- [x] T003 [US1] Keys: a new one beside the old, revoked within 60 seconds, Postgres away, strangers, no readable key anywhere, in `engine/tests/test_apps.py` (US1.6, SC-002, FR-001, FR-002)
- [x] T004 [US1] Limits per app, new sessions too, and an app that hangs, in `engine/tests/test_apps.py` (US1.5, FR-004)
- [x] T005 A lifted block no longer counts, in `engine/tests/test_apps.py` (FR-016, the engine's part)
- [x] T006 A database that M1 filled, updated and updated again, in `engine/tests/test_update.py`
- [x] T007 [US1] The command, in `engine/tests/stack/test_app_command.py` (US1.1)
- [x] T008 [US1] The auditor takes the app from the queue and counts per app, in `auditor/api/tests/test_apps.py`; the dashboard shows both apps, in `auditor/dashboard/tests/apps.test.ts` and `apps.test.tsx`

## Phase 2: Code, one commit each
- [x] T009 Migration: `db/migrations/0013_apps.sql`, `db/migrations/0014_app_on_every_row.sql`, `db/migrate.py`, `db/seed.sql`, `compose.yaml`
- [x] T010 Engine: `engine/persistence/`, `engine/main.py`
- [x] T011 Auditor: `auditor/api/`
- [x] T012 Dashboard: `auditor/dashboard/`
- [x] T013 The command: `db/apps.py`

## Phase 3: Checks
- [x] T014 What the second check costs per question, before and after, by `engine/tests/replay/question_cost.py`
- [ ] T015 The study's helpers know the new names; a test with two apps, in `attacks/security/`; the whole study
- [ ] T016 Docs and records; the whole engine suite in one run; auditor, dashboard and method tests

## Coverage
| Acceptance criterion | Test | Code |
|---|---|---|
| Two apps with the same user name share nothing, also with our own filter switched off | T001, T002 | T009 to T012 |
| A new key works before the old one is revoked; a revoked one stops within 60 seconds | T003 | T010, T013 |
| A block marked as lifted no longer counts | T005 | T009, T010 |
| An app at its limit doesn't slow the other; the number of sessions an app starts is limited | T004 | T010 |
| The old formats answer as before | `engine/tests/test_same_decisions.py`, unchanged | T010 |
| The cost of the second check is measured | T014 | - |
| Must not: a readable key in the database or a log | T003, T007 | T009, T010, T013 |
| An existing stack survives | T006 | T009 |
