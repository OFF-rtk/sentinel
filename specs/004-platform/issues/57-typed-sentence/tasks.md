# Tasks: Type a sentence instead of a code

**Input**: issue 57, `specs/004-platform/` (US6, FR-018, system spec FR-012), D-042, D-043, D-080, P-108, `research.md`
**Tests**: written first and seen to fail

## Phase 1: Tests
- [x] T001 [US6] Whole, wrong, half, pasted; once, for one action, session and user; test keys, in `engine/tests/v1/test_sentence.py` (FR-018)
- [x] T002 [US6] Never for money, payout method, email or the login; never milder for a big action; no device, no learning; after a block, in the same file (D-043, P-108)
- [x] T003 [US6] The characters are in no store, log, error or kept answer, in the same file (D-042, SC-004)
- [x] T004 [US6] The box in Firefox and Chromium, and the way through the app's server, in `sdk/tests/sentence.test.ts` (D-080)
- [x] T005 All of it with the real engine, and a search through everything it stored and logged, in `sdk/tests/engine/engine.test.ts`

## Phase 2: Code
- [x] T006 `db/migrations/0018_typed_sentence.sql`: the setting, the note beside the record, the auditor's function
- [x] T007 `engine/core/`: the sentences, their check, and what a typed one answers
- [x] T008 `engine/v1/`, `docs/api/`: the address, the answer, the saved copy
- [x] T009 `sdk/server/`, `sdk/browser/`, `sdk/example/`

## Phase 3: Records and checks
- [x] T010 Architecture docs, decisions, problems
- [x] T011 Engine suite in one run, SDK with the real engine, auditor, method, lint, types

## Coverage
| Acceptance criterion | Test | Code |
|---|---|---|
| A whole sentence is enough for a harmless action | T001, T005 | T007, T008 |
| A wrong, half or pasted one isn't | T001, T004, T005 | T007, T009 |
| The characters are stored nowhere | T003, T005 | T007, T008 |
| Must not: money, payout method, email | T002 | T006 |
| Must not: makes a device known, teaches Sentinel anything | T002, T004 | T007, T009 |
| Must not: answers a later challenge | T001, T002 | T007 |
