# Tasks: Each app's own analysts

**Input**: issue 59, system spec FR-019, D-019, D-037, D-082, D-083, `research.md`
**Tests**: written first

## Phase 1: Tests
- [x] T001 An analyst sees, judges and lifts only the cases of their apps: feed, waiting list and its total, one case, verdict, lift, and no number that counts other apps, in `auditor/dashboard/tests/analysts.test.ts` (FR-019)
- [x] T002 The same with our own filter switched off: what Postgres gives the dashboard's login for each person, for nobody, and what it lets it write, in the same file and in `engine/tests/stack/test_app_rules.py` (D-082)
- [x] T003 Taking away an app or a login works at the next request, and an open page drops what it showed, in `auditor/dashboard/tests/analysts.test.ts` and `people-page.test.tsx`
- [x] T004 An invitation: shown once, with an end, used once, never for somebody who has a password; no other way in, in `auditor/dashboard/tests/people.test.ts`
- [x] T005 Must not: an analyst opens an admin screen or changes their own apps, in `auditor/dashboard/tests/people.test.ts` and `access.test.ts`

## Phase 2: Code
- [x] T006 `db/migrations/0021_app_analysts.sql`: who asks, the row rules, people, invitations
- [x] T007 The routes and `lib/`, in `auditor/dashboard/`
- [x] T008 The pages: people, the invitation, and what an analyst doesn't get to see, in `auditor/dashboard/`

## Phase 3: Checks
- [x] T009 Every suite on an own stack, the attack tests of the dashboard, both browsers
- [x] T010 Docs and records
