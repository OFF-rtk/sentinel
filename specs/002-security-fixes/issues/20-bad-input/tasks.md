# Tasks: Bad input is refused, typed text stays private

**Input**: issue 20, `specs/002-security-fixes/spec.md` (FR-012, 015, 016, 023, SC-001, SC-006, US5, US6), `specs/002-security-fixes/plan.md`
part 3, `research.md`
**Tests**: written first and seen to fail, then committed before the code.

## Phase 1: Bad input changes nothing (US5)

- [X] T001 [US5] Each bad value, broken body and too large body gets 422 or 413 within a second, stores nothing, and a normal request beside it
  works, in `engine/tests/test_bad_input.py` (US5/1, FR-012)
- [X] T002 [US5] What a normal client of `v2.1` sends is still accepted, in `engine/tests/test_bad_input.py` (D-008)
- [ ] T003 [US5] Limits in `engine/core/schemas/inputs.py`; the size of the body and the answers in `engine/main.py`

## Phase 2: The engine's clock, and complete key presses (US5)

- [X] T004 [US5] A bad typing score fades by the engine's clock; a client clock that is wrong by hours changes nothing, in
  `engine/tests/test_bad_input.py` (FR-015)
- [X] T005 [US5] Keys that never come up give no window, in `engine/tests/processors/test_keyboard_processor.py`
- [ ] T006 [US5] Both, in `engine/core/orchestrator.py` and `engine/core/processors/keyboard.py`

## Phase 3: Typed text stays private (US6)

- [X] T007 [US6] A typed sentence is not in the log, in Redis (looked at after every batch) or in Postgres, in `engine/tests/test_bad_input.py`
  (US6/1, SC-006)
- [ ] T008 [US6] No debug output; keys are not kept, in `engine/core/processors/keyboard.py`

## Phase 4: Records and checks

- [ ] T009 The decisions that change, in `engine/tests/test_same_decisions.py`
- [ ] T010 The attack tests on a running engine, before and after; `attacks/security/RESULT.md` and `expected-failures.txt`
- [ ] T011 Engine docs, problems, decision D-063
- [ ] T012 Engine tests, types, lint, method tests

## Coverage

| Acceptance criterion | Test task | Implementation task |
|---|---|---|
| Every bad request gets 422 or 413 within a second and stores nothing | T001 | T003 |
| The normal one beside it works | T001, T002 | T003 |
| Must not: the typed sentence is in a log, Redis or Postgres | T007 | T008 |
| The engine's clock (FR-015) | T004 | T006 |
| Only complete key presses count | T005 | T006 |
