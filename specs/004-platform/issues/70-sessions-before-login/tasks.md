# Tasks: Sessions before a login can't fill the memory

**Input**: issue 70, `specs/004-platform/` (FR-004, FR-007), PRIV-22, `research.md`
**Tests**: written first

## Phase 1: Measure and test
- [x] T001 The flood on a copy of today's code: time, memory, what others get, with `attacks/security/flood_before_login.py`
- [x] T002 A share for each app, who ends first, who never ends, what a refused visitor hears, another app: `engine/tests/v1/test_room_before_login.py`

## Phase 2: Code
- [ ] T003 The share, counted by Redis: `engine/persistence/before_login.py`, `connection.py`, `session_repository.py`
- [ ] T004 How many apps there are: `engine/persistence/apps.py`, `app_keys.py`
- [ ] T005 The refusal, in the words of `/v1`: `engine/main.py`, `engine/v1/desk.py`

## Phase 3: Checks
- [ ] T006 The flood again, each kind of it; an attack test for the study
- [ ] T007 Every suite on an own stack
- [ ] T008 Docs and records
