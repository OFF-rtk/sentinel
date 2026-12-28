# Tasks: Protect an action with a few lines

**Input**: issue 56, `specs/004-platform/` (US2.2, US2.5, US3, US4.1; FR-011 to FR-013; SC-003, SC-004, SC-006), the contract in `docs/api/`
**Tests**: written first and seen to fail
**No trace**: the engine and the contract stay as they are. What the new code relies on is written in `docs/api/README.md` and tried against the real engine (T004).

## Phase 1: Tests
- [x] T001 [US2] No answer, a refusal, nonsense: each rule within 1 second, never an allow by mistake, in `sdk/tests/rules.test.ts` (FR-012, SC-003)
- [x] T002 [US3] Sessions, users, cookies, the three answers, after a block, the route that passes behaviour on, in `sdk/tests/visit.test.ts` (D-080, D-086, D-090)
- [x] T003 [US4] What leaves the page from each kind of field, in Firefox and Chromium, in `sdk/tests/browser.test.ts` (FR-013, SC-004); with exact times in `sdk/tests/limits.test.ts`
- [x] T004 The same with the real engine, and a search through everything it stored and logged, in `sdk/tests/engine/` (SC-003, SC-004)
- [x] T005 [US3] The quickstart is what the example runs: each file in the page is the file in `sdk/example/`, in `sdk/tests/quickstart.test.ts` (FR-011)

## Phase 2: Code
- [x] T006 `sdk/server/`: session, question, time limit, rule, reports
- [x] T007 `sdk/browser/`: collects and sends
- [x] T008 The route on the app's server, in `sdk/server/` (D-080)
- [x] T009 `sdk/example/`, `docs/quickstart.md`, `sdk/README.md`
- [x] T010 The check "SDK" on GitHub, and its guard in `engine/tests/stack/test_checks.py`

## Phase 3: Records and checks
- [x] T011 D-080 and D-083 in `.claude/decisions.md`; spec and plan of M2a with the issues 57 to 61; system design
- [x] T012 [US3] A fresh agent session follows only the quickstart (SC-006). An agent's result, not a person's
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

## SC-006: who followed the quickstart, and where they got stuck
**An agent, not a person** (a fresh session on `241942c`, which opened no other page or source file), 2026-12-28. Its time, 3.5 minutes with scripts, says nothing about people.
- **It worked as written**: all three answers with the test key; challenge, code, allow with the real one; hold with the engine stopped; then an action of its own, "change payout account".
- **It was not tried**: the first two lines of step 1 (Sentinel ran already) and typing the key by hand.
- **Gaps it found, all closed since**: how to add an action of your own; which names, roles and details are allowed; what the settings mean in one line each; that the code does nothing with a test key; the code stayed in its field, so nobody
  saw that the browser is known; that the engine needs some seconds after its start; that step 5 needs a second terminal.
- **The first person is the developer**, after the merge. That is the first real result.

**Again on `f3b871c`**, after the review: a script took the files and commands out of the quickstart into an empty folder and went through steps 2 to 6 in Firefox. All answers were as written. The first two lines of step 1 were not run, and no person has followed it yet.
