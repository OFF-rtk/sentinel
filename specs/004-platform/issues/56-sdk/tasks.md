# Tasks: Protect an action with a few lines

**Input**: issue 56, `specs/004-platform/` (US2.2, US2.5, US3, US4.1; FR-011 to FR-013; SC-003, SC-004, SC-006), the contract in `docs/api/`
**Tests**: written first and seen to fail
**No trace**: the engine and the contract stay as they are. What the new code relies on is written in `docs/api/README.md` and tried against the real engine (T004).

## Phase 1: Tests
- [x] T001 [US2] No answer, a refusal, nonsense: each rule within 1 second, never an allow by mistake, in `sdk/tests/rules.test.ts` (FR-012, SC-003)
- [x] T002 [US3] Sessions, users, cookies, the three answers, after a block, the route that passes behaviour on, in `sdk/tests/visit.test.ts` (D-080, D-086, D-090)
- [x] T003 [US4] What leaves the page from each kind of field, in Firefox and Chromium, in `sdk/tests/browser.test.ts` (FR-013, SC-004)
- [ ] T004 The same with the real engine, and a search through everything it stored and logged, in `sdk/tests/engine/` (SC-003, SC-004)
- [ ] T005 [US3] The quickstart is what the example runs: each file in the page is the file in `sdk/example/`, in `sdk/tests/quickstart.test.ts` (FR-011)

## Phase 2: Code
- [ ] T006 `sdk/server/`: session, question, time limit, rule, reports
- [ ] T007 `sdk/browser/`: collects and sends
- [ ] T008 The route on the app's server, in `sdk/server/` (D-080)
- [ ] T009 `sdk/example/`, `docs/quickstart.md`, `sdk/README.md`
- [ ] T010 The check "SDK" on GitHub, and its guard in `engine/tests/stack/test_checks.py`

## Phase 3: Records and checks
- [ ] T011 D-080 and D-083 in `.claude/decisions.md`; spec and plan of M2a with the issues 57 to 61; system design
- [ ] T012 [US3] A fresh agent session follows only the quickstart (SC-006). An agent's result, not a person's
- [ ] T013 Engine suite in one run, method tests, lint, types

## Coverage
| Acceptance criterion | Test | Code |
|---|---|---|
| No character leaves the page from any kind of field | T003, T004 | T007 |
| Sentinel slow or stopped: each rule within 1 second | T001, T004 | T006 |
| The example shows all three answers | T004, T005 | T009 |
| A fresh session protects an action with only the quickstart | T012 | T009 |
| Must not: an error counts as allow | T001 | T006 |
| After a block it goes on asking | T002, T004 | T006 |
