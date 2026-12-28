# Tasks: The auditor knows the engine's new signs

**Input**: issue 45, `specs/003-auditor-ai/spec.md`, `plan.md` (part 5), `research.md`
**Tests**: written first and seen to fail, then committed before the code.

## Phase 1: Tests
- [X] T001 The auditor's words are exactly those in the engine's code, and a new word on either side fails, in `eval/auditor/tests/test_signs.py`
- [X] T002 Every word reaches the model and is explained to it, in the same file
- [X] T003 What is missing, or a fault of Sentinel, is no sign of an attack, in the same file
- [X] T004 A first login on a new device that ended well costs no model call; every other one is reviewed, in `auditor/api/tests/test_first_login.py`
- [X] T005 What a policy may forbid is reviewed also when it ended well, in the same file
- [X] T006 The records of ordinary use, written by the real engine: `engine/tests/replay/ordinary_use.py`, `eval/auditor/engine-records.json`
- [X] T007 This engine still writes those records, in `engine/tests/test_ordinary_use.py`
- [X] T008 The model calls on them are counted, before and after, in `auditor/api/tests/test_first_login.py`

## Phase 2: Implementation
- [X] T009 `agents/signs.py`: every word, what it means, and what kind it is; `agents/judge.py` and `agents/triage.py` use it
- [X] T010 `db/migrations/0011_new_device_proven.sql`: the auditor may ask whether a session proved its new device
- [X] T011 `agents/triage.py`, `agents/reviews.py`, `main.py`: the login is cleared, or waits for its code
- [X] T012 Docs, records, the attack study's result

## Phase 3: Checks
- [X] T013 All tests of the auditor, the measuring tool and the engine, lint, types; the policy search with the real embedding model; the stack by hand
- [X] T014 The diff searched for secrets, emails and home folders

## Phase 4: Added by the coordinator during the work
- [X] T015 PRIV-29: what 6 blocked sessions of one user cost the review of the next, in `attacks/security/test_priv29_31_32_a2_auditor.py`
- [X] T016 The attacks on the auditor run again on the final code, PRIV-9 included (its setup was repaired by issue 43)
- [X] T017 Tests on the real engine's blocks: the reason reaches the model, or "not known", in `auditor/api/tests/test_block_reason.py`, `eval/auditor/tests/test_signs.py`, `engine/tests/test_blocks.py`
- [X] T018 `db/migrations/0012_block_reason.sql` and the reason in what the model gets (P-098)
- [X] T019 The review of PR 49: only the login is cleared by a code, what the case says about it, and the uses of the lists that `test_signs.py` missed

## Coverage
| Acceptance criterion | Test task | Implementation task |
|---|---|---|
| Every word the engine can write is known, and a test compares both lists | T001, T002 | T009 |
| A first login on a new device that ended well costs no model call, unless a policy asks for a review | T004, T005 | T010, T011 |
| The model calls before and after are measured on records of the real engine | T006 to T008 | T011 |
| Must not: an AI answer changes anyone's access | the unchanged `test_fixed_rules.py` | none needed |
| Must not: a record that a policy forbids is cleared | T005, the unchanged `test_quiet_records.py` in both places | T011 |
