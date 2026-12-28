# Tasks: A repeated proof clears only older strikes

**Input**: issue 68, D-099, the reviews of PR 64, `research.md`
**Tests**: written first

## Phase 1: Tests, in `engine/tests/v1/test_older_strikes.py`
- [x] T001 A repeated report clears only strikes from before its first try, wherever that try ended: every call to Redis and Postgres, a busy session, the limit, a block, no room for a note
- [x] T002 A report repeated in time works as now; so does a first report that waited for a batch
- [x] T003 What happens in between: fading, a newer proof, a lift, a repeat that fails, copies that cross
- [x] T004 The same rule for the strictness of the device

## Phase 2: Code
- [x] T005 The session counts all strikes it ever got: `engine/persistence/session_repository.py`, `engine/core/orchestrator.py`
- [x] T006 The note holds that count, and a repeat compares: `session_repository.py`, `engine/v1/desk.py`
- [x] T007 Each part of a device's strictness knows when it was made: `session_repository.py`

## Phase 3: Checks
- [ ] T008 The whole engine suite in one run, mypy, ruff, the attack files about lifts, proofs and blocks
- [x] T009 Docs and records
