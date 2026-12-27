# Tasks: A block stops the attacker, not the owner

**Input**: issue 22, `specs/002-security-fixes/spec.md` (FR-003, 005, 006, 013, 014, 023, SC-001, US1, US3/3), `specs/002-security-fixes/plan.md`
part 5, `research.md`
**Tests**: written first and seen to fail, then committed before the code. Without another file named: `engine/tests/test_blocks.py`.

## Phase 1: A block stops one session (US1)
- [X] T001 [US1] The owner goes on while another session is blocked; a block has a reason, an end and its record (US1/1, US1/4, FR-005)
- [X] T002 [US1] No ban on a user ID is left, and one from the old version has no effect
- [X] T003 [US1] `db/migrations/0008_blocks.sql`: the table, tied to its record; the engine can't change or remove a block
- [X] T004 [US1] Block and record in one statement, before the answer, in `engine/persistence/audit_logger.py` and `engine/core/orchestrator.py`

## Phase 2: One sign never blocks (US1)
- [X] T005 [US1] Clicks without movement, a mouse jump or impossible travel: CHALLENGE at most, however often (US1/2, FR-006)
- [X] T006 [US1] Missing proof adds no strike, and strange typing on a known device never blocks (P-039)
- [X] T007 [US1] Two signs that agree, a robot's line and a forbidden action still block
- [X] T008 [US1] The rules in `engine/core/orchestrator.py`; the jump in `engine/core/processors/mouse.py` (PRIV-18)

## Phase 3: A bad record follows the device (US3)
- [X] T009 [US3] A new session on the same device keeps strikes, and is strict for 24 hours after a block; another device or user isn't touched (US3/3, FR-003)
- [X] T010 [US3] Skipped batches cost half a strike (PRIV-17)
- [X] T011 [US3] Strikes per device in `engine/persistence/session_repository.py`, blocks of the device from Postgres

## Phase 4: Records and limits (US1, US5)
- [X] T012 [US5] Every answer has exactly one record; block and record are saved together or not at all (US5/2, FR-013)
- [X] T013 [US1] A blocked session gets one recorded answer per 10 seconds and no new case; the limit per user can't lock the owner out (US1/3, FR-014)
- [X] T014 [US1] The limits in `engine/persistence/session_repository.py`, the order of the checks in `engine/main.py`

## Phase 5: Records and checks
- [X] T015 The attack tests before and after; `attacks/security/RESULT.md` and `expected-failures.txt`
- [X] T016 Changed decisions listed in `engine/tests/test_same_decisions.py`
- [X] T017 Docs, problems, decision D-065
- [X] T018 Engine tests, types, lint, method tests

## Coverage

| Acceptance criterion | Test task | Implementation task |
|---|---|---|
| The owner is allowed while the other session is blocked | T001 | T003, T004 |
| A keyboard user is never blocked for clicks | T005 | T008 |
| A new session on the same device keeps the record | T009 | T011 |
| Every answer has exactly one record | T012 | T004 |
| Must not: any ban on a user ID remains | T002 | T004 |
