# Tasks: Learning never gets stuck

**Input**: issue 19, `specs/002-security-fixes/spec.md` (FR-010, FR-023, SC-001, SC-004, US4), `specs/002-security-fixes/plan.md` part 2,
`research.md`
**Tests**: written first and seen to fail, then committed before the code.

## Phase 1: PRIV-1, the model that stops at 50 windows

- [X] T001 [US4] Scores work after every number of windows, 0 to 120, in `engine/tests/models/test_keyboard_model.py` (US4/1)
- [X] T002 [US4] Typing is accepted and learned past exactly 50 windows; the control jumps from 40 to 60, in `engine/tests/test_learning.py` (US4/1)
- [X] T003 [US4] A model with 50 windows made by the code of `v2.1` works again, in `engine/tests/test_learning.py` (US4/2)
- [X] T004 [US4] An estimate without a value means "no data yet", in `engine/core/models/keyboard.py`. Alone in its commit, so that M3 can
  apply it to `v2.1`

## Phase 2: P-037, the size of a batch

- [X] T005 [US4] The same keys give the same windows in batches of any size, in `engine/tests/test_learning.py` (US4/3)
- [X] T006 [US4] A held key, a lost key-up and a jump of the clock don't spoil the windows that follow, in
  `engine/tests/processors/test_keyboard_processor.py`
- [X] T007 [US4] The list of decisions that change, and the check that no other does, in `engine/tests/test_same_decisions.py` (SC-001)
- [X] T008 [US4] The processor keeps what the next window needs, and the session stores it, in `engine/core/processors/keyboard.py`,
  `engine/core/orchestrator.py`, `engine/persistence/session_repository.py`

## Phase 3: Records and checks

- [X] T009 Engine docs, P-037 and PRIV-1 in `docs/journal/problems.md`, decisions
- [ ] T010 The attack tests for PRIV-1 on a running engine, before and after; the results in `attacks/security/RESULT.md` once issue 18 has it
- [ ] T011 Engine tests, types, lint, method tests

## Coverage

| Acceptance criterion | Test task | Implementation task |
|---|---|---|
| 5 of 5 users pass 50 samples (SC-004) | T002, T010 | T004, T008 |
| A stuck model from before works again | T003 | T004 |
| The same samples for any batch size | T005, T006 | T008 |
| Must not: a decision outside the listed ones changes | T007 | T004, T008 |
