# Tasks: A person can judge a case and lift a block

**Input**: issue 54, `specs/004-platform/` (US5, FR-016, SC-008, plan issue 4), P-092, D-086, `research.md`
**Tests**: written first

## Phase 1: Tests
- [x] T001 [US5] After a lift, for each of the three reasons: the session, the device, the proof, the kept answer, learning; what must stay; the moments that cross; a part that is away; `/v1`, in `engine/tests/test_lifts.py` (US5.2, US5.4, P-092)
- [x] T002 [US5] Rights: who sees a block, who can lift one, in `engine/tests/stack/test_app_rules.py`, `engine/tests/stack/test_migrations.py`; two apps, in `engine/tests/test_apps.py` (FR-003, D-086)
- [x] T003 [US5] Verdict, lift, looks: who, when, why, only once, only an admin, only from our page, in `auditor/dashboard/tests/verdict.test.ts` (FR-016, SC-008)
- [x] T004 [US5] The page, in `auditor/dashboard/tests/person.test.tsx`

## Phase 2: Code
- [x] T005 `db/migrations/0017_lifts.sql`: the tables, the function, the rights
- [x] T006 The engine forgets what led to a lifted block: `engine/persistence/`, `engine/core/orchestrator.py`, `engine/main.py`
- [x] T007 The dashboard: routes, then the page: `auditor/dashboard/`

## Phase 3: Checks
- [ ] T008 Every suite on an own stack; Firefox and Chromium without a window
- [ ] T009 Attack test in `attacks/security/`, its result in `RESULT.md`
- [ ] T010 Docs and records
