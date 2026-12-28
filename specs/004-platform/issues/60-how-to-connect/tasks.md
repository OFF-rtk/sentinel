# Tasks: How to connect, and a console to try the API

**Input**: issue 60, US9 and FR-022 of `specs/004-platform/spec.md`, issue 10 of its plan, `research.md`
**Tests**: written first

## Phase 1: Tests
- [x] T001 [US9] AS1: the dashboard's copy is the text of `docs/quickstart.md` and `docs/api/`, every example stands on the pages letter by letter, every link inside leads to something, in `auditor/dashboard/tests/connect.test.tsx`
- [x] T002 [US9] AS2: an answer, and an error with what to do from `errors.md`; the request as an app's server sends it, with a placeholder for the key, in the same file
- [x] T003 [US9] AS3, must not: a real key leaves the page or the dashboard's server, a request without `test_answer` is passed on, another address than `/v1/decisions` is reached, a key stands in a log or an answer, keys can be tried out without a limit, in `auditor/dashboard/tests/console.test.ts`
- [x] T004 [US9] AS2 and AS3 in Firefox and Chromium: the three answers by keyboard alone; the key is not in the address, the page's text, storage or cookies, and gone after a reload and after "back"; nothing in the address without scripts; a narrow screen, in `auditor/dashboard/tests/browser/pages.browser.ts`
- [x] T005 The pages are open without a login and carry their number; their neighbours aren't, in `auditor/dashboard/tests/rule.test.ts`
- [x] T006 [US9] AS3: what the console sends leaves nothing in real data, also with a real key, in `engine/tests/v1/test_test_keys.py`
- [x] T007 The dashboard knows the engine's address, in `engine/tests/stack/test_stack_files.py`

## Phase 2: Code
- [x] T008 The copy of the docs and how it is made: `auditor/dashboard/lib/docs.json`, `scripts/copy-docs.mjs`, `lib/docs.ts`
- [x] T009 The pages: `auditor/dashboard/app/connect/`, `components/connect/`, `proxy.ts`
- [x] T010 The console's route: `auditor/dashboard/app/api/console/route.ts`, `lib/console.ts`, `compose.yaml`
- [x] T011 Links to it from the login page and from an app's keys

## Phase 3: Checks
- [x] T012 The page followed with the real engine: app, key, settings, three answers in the console, the three commands copied into a terminal; then a search for the keys
- [x] T013 Every suite on an own stack, both browsers
- [x] T014 Docs and records

## Coverage
| Requirement / scenario | Test task | Implementation task |
|---|---|---|
| FR-022 / US9 AS1 | T001 | T008, T009 |
| FR-022 / US9 AS2 | T002, T004 | T009, T010 |
| FR-022 / US9 AS3 | T003, T004, T006 | T009, T010 |
