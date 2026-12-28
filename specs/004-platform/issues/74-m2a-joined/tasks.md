# Tasks: All of M2a works together

**Input**: issue 74. It joins finished lines; it redesigns nothing and changes no behaviour that a review has passed.
**Tests**: the suites of each line are the tests. New ones only for what shows when the lines meet.

## Stage 1: the lines up to `67-own-files-only`, with 57, 62 and 47
`42-honest-moves` (PR 48) and `37-quiet-records` (PR 39) were already in `67-own-files-only`; merging them changed nothing. `28-prepare` (PR 36) is left out.

- [x] T001 Merge `57-typed-sentence` (PR 65, `42dd66d`), `62-after-outage` (PR 66), `47-after-videos` (PR 50), and the last commit of `67-own-files-only` (PR 73, `5f47c91`)
- [x] T002 Each line of text or code that a branch added or removed is still added or removed; compared by a script, the only differences are the ones listed below
- [x] T003 Each decision and problem number once: `engine/tests/stack/test_numbers.py`
- [x] T004 The screens show and keep the setting `sentence`: `auditor/dashboard/tests/admin.test.ts`. They needed no change (D-116)
- [x] T005 All migrations in order on an empty database (every suite) and on one from `main` with data: `engine/tests/test_update.py`
- [x] T006 All suites, each once in one run: engine 1444 (89% covered), SDK 314 and 27 with the real engine, dashboard 256 and 25 in two browsers, auditor 378, its measuring tool 278 and 2 with the real embedding model, method 642; lint and types clean. After the last commits of 57 and 67 only the SDK and the dashboard ran again. One browser test timed out once (P-147)

### How each conflict was solved
No conflict was in code. All were text or lists that both sides had extended at the same place.

| File | Sides | Solved |
|---|---|---|
| `.claude/decisions.md` | D-115 to D-131, D-102 to D-109, D-112 | All kept, in the order of their numbers. D-094 to D-098 and D-112 were missing in the table at the top and are added |
| `docs/journal/problems.md` | P-115 to P-125, P-123 and P-124, the others | All kept. Fixed problems from P-092 on now stand newest first |
| `.github/workflows/checks.yml` | The browser test of the dashboard; the check "SDK" | Both |
| `README.md` | "The dashboard can do the same"; the link to the quickstart | Both sentences |
| `auditor/dashboard/README.md` | Whose cases somebody sees; "analysts come with issue 59" | The first: issue 59 is built, so the second is no longer true |
| `specs/004-platform/spec.md` | Analysts are built; the answers of 2026-12-28 | Both |

## Stage 2: the rest of M2a
- [ ] T007 Merge 55, 70, 68, 60 and 61, and the "Also" part of the issue
- [ ] T008 The whole attack study, the user story in Firefox and Chromium, the PR
