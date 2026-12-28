# Tasks: Data has an end, and a user can be deleted

**Input**: issue 55, `specs/004-platform/` (US4, FR-014, FR-015, SC-005, plan issue 5), D-087, D-089, P-107, `research.md`
**Tests**: written first

## Phase 1: Tests
- [ ] T001 [US4] A user with everything, deleted: Postgres, Redis, the log of a real process; another app's user of the same name; what crosses; a block, in `engine/tests/v1/test_deletion.py` (US4.3, US4.4, SC-005)
- [ ] T002 [US4] A table or a Redis name that comes later is not forgotten, in `engine/tests/v1/test_deletion.py`
- [ ] T003 [US4] Rows older than their time, a record with a block too, in `engine/tests/stack/test_old_data.py` (US4.2, SC-005)
- [ ] T004 Signed models, and one read per question, in `engine/tests/persistence/test_signed_models.py` (FR-015)
- [ ] T005 Waiting records have an end, in `auditor/api/tests/test_too_many.py` and `auditor/dashboard/tests/case.test.tsx` (P-107)

## Phase 2: Code
- [ ] T006 `db/migrations/0020_data_has_an_end.sql`, `db/seed.sql`
- [ ] T007 The engine: `engine/persistence/`, `engine/v1/`, `engine/core/orchestrator.py`, `engine/main.py`
- [ ] T008 The key: `compose.yaml`, `.env.example`, `scripts/create-env.sh`
- [ ] T009 The auditor's limit and the dashboard's words

## Phase 3: Checks
- [ ] T010 Every suite on an own stack; a check by hand
- [ ] T011 Docs and records
