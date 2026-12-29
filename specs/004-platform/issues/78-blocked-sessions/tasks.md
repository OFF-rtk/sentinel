# Tasks: Blocked sessions can't fill an app's memory

**Input**: issue 78, D-133, P-150, the reviews of PR 75, `research.md`
**Tests**: written first

## Phase 1: Tests
- [x] T001 Who ends in which order, and who still never does: `engine/tests/v1/test_room_before_login.py`
- [x] T002 The block goes on without its session: the old number, its end, the device, a lift, the record (same file)
- [x] T003 The page after a lift: `auditor/dashboard/tests/person.test.tsx`
- [x] T004 The flood as an attack test: `attacks/security/test_flood_before_login.py`

## Phase 2: Code
- [x] T005 The order: `engine/persistence/before_login.py`
- [x] T006 A question in an ended blocked session counts for no user: `engine/main.py`
- [x] T007 One sentence after a lift: `PersonStrip.tsx`

## Phase 3: Checks
- [x] T008 The flood at 96 MB with 3 apps, before and after
- [x] T009 The whole engine suite in one run, mypy, ruff, the dashboard's suite, the attack files about blocks and floods
- [x] T010 Docs and records

## Phase 4: The review of PR 82
- [x] T011 Strikes hold nothing, and why that is safe
- [x] T012 A refused report doesn't hold a blocked session, and never counts
- [x] T013 The floods of the review, and the text
