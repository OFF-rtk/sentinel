# Tasks: Answers come back at once after a database outage

**Input**: issue 62, `research.md`, D-068, FR-018 and SC-005 of `specs/002-security-fixes/spec.md`
**Tests**: written first

## Phase 1: Tests
- [x] T001 The reading of the keys doesn't cost a question its answer; 10 users at once after an outage are all answered, in `engine/tests/test_part_down.py`
- [x] T002 The pause alone: who waits, for how long, and that only one tries, in `engine/tests/persistence/test_pause.py` (SC-005)
- [x] T003 `test_others_go_on_while_20_questions_wait` doesn't meet the limit of 20 sessions a second, in `attacks/security/test_part_down.py`

## Phase 2: Code
- [x] T004 Who comes during the one try waits a moment for its result, in `engine/persistence/pause.py`

## Phase 3: Checks
- [x] T005 How long until the first answer after an outage, measured; the attack file 10 times; every suite
- [x] T006 Docs and records
