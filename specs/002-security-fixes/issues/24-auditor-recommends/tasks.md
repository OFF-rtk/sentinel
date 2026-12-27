# Tasks: The AI recommends, fixed rules decide

**Input**: issue 24, `specs/002-security-fixes/spec.md` (FR-019 to 021, FR-023, SC-001), `plan.md` part 7, `research.md`
**Tests**: written first and seen to fail, then committed before the change.

## Phase 1: Tests
- [X] T001 No AI answer sets, lengthens or lifts a block; only "BLOCK" and "ALLOW" count, in `auditor/api/tests/test_fixed_rules.py` (FR-019)
- [X] T002 An unreadable, failed or oversized review waits for a person, in `auditor/api/tests/test_fixed_rules.py` (US8.2)
- [X] T003 Blocks first, limits delay and never drop, one result per record, 3 tries, in `auditor/api/tests/test_fixed_rules.py` (FR-020)
- [X] T004 The auditor has no way to Redis, in `auditor/api/tests/test_fixed_rules.py` ("must not")
- [X] T005 Summaries in the feed, large and strange records in a case, the review's result, in `auditor/dashboard/tests/records.test.ts` and
  `case.test.tsx` (FR-021, PRIV-30, PRIV-33)
- [X] T006 The role check without a header, 12 hours for every login, a known browser, in `auditor/dashboard/tests/access.test.ts` and
  `login-limit.test.ts` (US8.5, PRIV-15, 16, 34)

## Phase 2: Implementation
- [ ] T007 `db/migrations/0007_reviews.sql`: results, order of the queue, tries, the mark "needs no review"
- [ ] T008 The auditor: `main.py`, `agents/reviews.py`, `agents/judge.py`; `agents/enforcer.py` goes
- [ ] T009 The dashboard: summaries, case page, error page, waiting cases, access, login; Next.js 16.5.3
- [ ] T010 `compose.yaml`, settings and example data without Redis for the auditor
- [ ] T011 Docs and records

## Phase 3: Checks
- [ ] T012 Attack tests before and after, `attacks/security/RESULT.md`
- [ ] T013 All tests, lint, types; the pages by hand in Firefox and Chromium
- [ ] T014 The diff searched for secrets, emails and home folders

## Coverage
| Acceptance criterion | Test task | Implementation task |
|---|---|---|
| No AI answer changes a block | T001 | T008 |
| An unreadable one waits for a person | T002, T005 | T008, T009 |
| A block behind 100 harmless records is reviewed first | T003 | T007, T008 |
| Must not: the auditor can still write to Redis | T004 | T008, T010 |
| The dashboard opens every record | T005 | T009 |
| The role is checked properly; every login ends after 12 hours | T006 | T009 |
