# Tasks: A part that is down is not a way in

**Input**: issue 25, `specs/002-security-fixes/spec.md` (FR-017, FR-018, FR-023, SC-001, SC-005, US7), `specs/002-security-fixes/plan.md` part 8,
`research.md`, D-059, and the open points of issues 20 to 23 (refused writes, a full Redis, order of batches, a proof during a question)
**Tests**: written first and seen to fail, then committed before the code. Without another file named: `engine/tests/test_part_down.py`.

## Phase 1: A failed read or write is an error (US7/1, US7/3)
- [x] T001 [US7] Each call to Redis and to Postgres fails once, or from then on, before or after it did its work: a question, a batch, a proof
- [x] T002 [US7] Each read a decision rests on fails alone: CHALLENGE with one record; without the block or the record 503
- [x] T003 [US7] A Redis that refuses writes: nothing is answered with OK, nobody is allowed
- [x] T004 [US7] A failed read of a model never replaces it (`engine/tests/persistence/test_storage.py`)
- [x] T005 [US7] The errors in `engine/persistence/*.py`, the order in `engine/core/orchestrator.py`, CHALLENGE and 503 in `engine/main.py`

## Phase 2: Two at once (FR-018)
- [x] T006 Two batches, two questions, a batch and a question, a proof and a question, two sessions learning: nothing accepted is lost
- [x] T007 A lock whose owner died ends by itself; a lock that was lost writes nothing
- [x] T008 One lock per session in `engine/persistence/session_repository.py`

## Phase 3: One slow part doesn't hold up the others (US7/2, SC-005)
- [x] T009 [US7] Redis or Postgres hangs: the question ends in a named time, others are answered within 1 second, also behind a crowd
- [x] T010 [US7] Handlers side by side, the time limits and the pause in `engine/persistence/connection.py` and `database.py`

## Phase 4: One account can't fill Redis
- [x] T011 A limit on the sessions of a user that locks nobody out

## Phase 5: Records and checks
- [ ] T012 The attack tests before and after; the whole study once on the last commit; all 33 holes in `attacks/security/RESULT.md`
- [x] T013 Docs, problems from P-081, decision D-068
- [ ] T014 Engine tests in one run, types, lint, method tests

## Coverage

| Acceptance criterion | Test task | Implementation task |
|---|---|---|
| Redis stopped: CHALLENGE, never ALLOW | T001, T002, T012 | T005 |
| Postgres stopped: 503 | T001, T009, T012 | T005 |
| Others answered within 1 second while one waits | T009, T012 | T010 |
| Two requests at once lose nothing | T006, T007 | T008 |
| Must not: a stopped part gives an ALLOW | T001, T002, T003 | T005 |
