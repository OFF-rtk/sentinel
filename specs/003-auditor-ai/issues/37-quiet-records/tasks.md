# Tasks: Quiet records that a policy forbids get a review

**Input**: issue 37, `specs/003-auditor-ai/spec.md`, `plan.md` (part 4), `research.md`
**Tests**: written first and seen to fail, then committed before the code.

## Phase 1: Tests
- [X] T001 Every quiet record that a policy forbids is reviewed, in 105,840 combinations that aren't the cases, in `eval/auditor/tests/test_quiet_records.py`
- [X] T002 A quiet record of an ordinary customer is still cleared without a model, in `auditor/api/tests/test_quiet_records.py`
- [X] T003 Every other value, missing ones too, leads to a review, in the same file
- [X] T004 The same for records that are too large for a model, in the same file
- [X] T005 The countries, actions and hours are found in the policies' text, in the same file
- [X] T006 The extra reviews on the cases are counted, in `eval/auditor/tests/test_quiet_records.py`

## Phase 2: Implementation
- [X] T007 `agents/policies.py`: what the policies name, read from their text
- [X] T008 `agents/triage.py`: the new rule, on the checked facts
- [X] T009 `agents/reviews.py`, `main.py`: the other facts of a large record
- [X] T010 Docs, records, example data; the attack study's result

## Phase 3: Checks
- [X] T011 All tests, lint, types, the policy search with the real embedding model; the stack by hand
- [X] T012 The diff searched for secrets, emails and home folders

## Coverage
| Acceptance criterion | Test task | Implementation task |
|---|---|---|
| Every record that a policy forbids reaches a review | T001, T003, T004 | T007 to T009 |
| A quiet record of an ordinary customer is cleared without a model | T002, T004 | T008, T009 |
| The README says what is cleared and why | by reading | T010 |
| The extra calls are measured | T006 | T010 |
| Must not: an AI answer changes anyone's access; a held-out case is changed | the unchanged `test_fixed_rules.py`; the diff | none needed |
