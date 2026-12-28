# Tasks: The dashboard asks no other website for anything

**Input**: issue 67, P-127, `research.md`
**Tests**: written first

## Phase 1: Tests
- [x] T001 Every page of the built dashboard, in Firefox and Chromium: lists what it asks for, wants nothing from elsewhere and nothing refused, and what stands on it, in `auditor/dashboard/tests/browser/pages.browser.ts`. A page that isn't in its list fails it
- [x] T002 Must not: the login with the form, the live feed, or a case stop working, in the same file
- [x] T003 The browser refuses files of others and scripts without the page's number, in the same file
- [x] T004 The rule itself: every path, a new number per page, one rule and not two, in `auditor/dashboard/tests/rule.test.ts` and `frame.test.ts`

## Phase 2: Code
- [ ] T005 The grain as a file of our own, in `auditor/dashboard/public/`
- [ ] T006 The rule: `auditor/dashboard/lib/rule.ts`, sent by `next.config.ts` and `proxy.ts`

## Phase 3: Checks
- [ ] T007 The browser test on every pull request, in `.github/workflows/checks.yml`
- [ ] T008 Every suite on an own stack, the attack tests of the dashboard, both browsers
- [ ] T009 Docs and records
