# Tasks: A review that text from outside can't steer

**Input**: issue 27, `specs/003-auditor-ai/spec.md` (FR-004 to 007, US2, US3), `plan.md` (The new review), `research.md`
**Tests**: written first and seen to fail, then committed before the code.

## Phase 1: Tests
- [X] T001 No address, name, email or typed text reaches the model, in `auditor/api/tests/test_steady_review.py` (FR-004, US2.2)
- [X] T002 Must not: text from a record appears outside the marked block, for every place of a record, in the same file (US2.1)
- [X] T003 Only the agreed form counts; policies must exist and have been shown; a cut-off answer waits for a person, in the same file (FR-005, US3.1)
- [X] T004 Facts decide when the larger model is asked, in the same file (FR-006, US3.2)
- [X] T005 The outcome rules of M1, in `test_fixed_rules.py`, with fixed answers in the new form (FR-007)
- [X] T006 What was sent is stored and shown in the case, in `test_steady_review.py` and `auditor/dashboard/tests/case.test.tsx` (the developer's check)
- [X] T007 The measuring tool runs the new review next to the old one, in `eval/auditor/tests/test_measure.py`

## Phase 2: Implementation
- [ ] T008 `agents/record.py`: the facts a model gets, and the marked block
- [ ] T009 `agents/model.py`: the only place that talks to Groq; the models as settings (P-046)
- [ ] T010 `agents/judge.py`: instructions, hard cases, the checked form
- [ ] T011 Search terms from facts, policies in a fixed order (P-047), LangChain out
- [ ] T012 The case page; the adapter in `eval/auditor/worker.py`; the stand-ins in `attacks/security/`
- [ ] T013 Docs and records

## Phase 3: Checks
- [ ] T014 All tests, lint, types; the stack by hand, the case page in Firefox and Chromium
- [ ] T015 The diff searched for secrets, emails and home folders

## Coverage
| Acceptance criterion | Test task | Implementation task |
|---|---|---|
| No address, name, email or typed text reaches the model | T001 | T008 |
| Wrong form or unknown policy waits for a person | T003 | T010 |
| The outcome rules of M1 are unchanged | T005 | T010 |
| Must not: text from a record outside the marked block | T002 | T008, T010 |
| The developer sees in a case what was sent | T006 | T012 |
