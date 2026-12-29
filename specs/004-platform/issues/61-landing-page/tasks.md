# Tasks: A landing page for Sentinel

**Input**: issue 61, US10, FR-023 and SC-010 of `specs/004-platform/spec.md`, issue 11 of its plan
**Tests**: written first. No trace: no existing behaviour changes except where the arrow back of "How to connect" leads (`auditor/dashboard/components/connect/Frame.tsx`)

## Phase 1: Tests
- [x] T001 [US10] AS1, SC-010: the page's numbers are the table in the study; each is what its raw output says, on the commit it names; each has a link to both; no other number stands on the page, in `auditor/dashboard/tests/welcome.test.tsx`
- [x] T002 [US10] AS1: what isn't solved, with every hole that the study calls "harder", in the same file
- [x] T003 [US10] AS2, must not: a claim without a result, the name of the company of the 2022 case, a form, a private address, a read from the database, in the same file
- [x] T004 [US10] AS1: the ways to "How to connect", the console and the login, and links only to files that are there, in the same file
- [x] T005 Open without a login, its neighbours aren't, and `/` stays what it was with and without a login, in `auditor/dashboard/tests/rule.test.ts`
- [x] T006 "How to connect" leads back to the landing page, in `auditor/dashboard/tests/connect.test.tsx`
- [x] T007 In Firefox and Chromium: only our own files, without scripts, by keyboard, without movement, 320 px wide; the login page too, at 320 and 360, in `auditor/dashboard/tests/browser/pages.browser.ts`

## Phase 2: Code
- [x] T008 The numbers' one place: a table in `attacks/security/RESULT.md`, its copy `auditor/dashboard/lib/measured.json`, made by `scripts/copy-docs.mjs`
- [x] T009 The page: `auditor/dashboard/app/welcome/`, `proxy.ts`
- [x] T010 The ways to it from the login and from "How to connect"

## Phase 3: Checks
- [x] T011 Screenshots at 360, 768 and 1440 px in both browsers, looked at; contrast measured
- [x] T012 Every suite, on an own stack
- [x] T013 The design note `auditor/dashboard/DESIGN.md`, docs and records

## Coverage
| Requirement / scenario | Test task | Implementation task |
|---|---|---|
| FR-023 / US10 AS1 | T001, T002, T004, T005, T007 | T008, T009, T010 |
| FR-023 / US10 AS2 | T003 | T009 |
| SC-010 | T001 | T008 |
