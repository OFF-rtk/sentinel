# Tasks: Admin screens for apps, keys and settings

**Input**: issue 58, `specs/004-platform/` (US1, US2, FR-001, FR-005), system spec FR-033, D-083, D-085, D-086, `research.md`
**Tests**: written first

## Phase 1: Tests
- [x] T001 [US1] Each change through its route: a key shown once and stored nowhere, wrong values refused with a reason, who and when, only an admin, only from our page, and the database's own check of the login, in `auditor/dashboard/tests/admin.test.ts` (FR-001)
- [x] T002 [US1] The pages, as somebody uses them, in `auditor/dashboard/tests/admin-page.test.tsx`
- [x] T003 [US1] The command's changes are written down too, in `engine/tests/stack/test_app_command.py`; no other service may call the new functions, in `engine/tests/stack/test_app_rules.py`

## Phase 2: Code
- [x] T004 `db/migrations/0019_admin_screens.sql`: the admin's check in one place, who changed what, one function for each change
- [x] T005 The routes and `lib/`, in `auditor/dashboard/`
- [x] T006 The pages, in `auditor/dashboard/`

## Phase 3: Checks
- [x] T007 Every suite on an own stack; Firefox and Chromium without a window, by keyboard; a real key against a real engine, revoked
- [x] T008 Docs and records
