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
- [x] T007 Merge `55-data-has-an-end` (PR 72, `d80b43b`), compared by the same script
- [x] T008 Its list of places that hold a person has `dashboard.app_analysts` and `dashboard.invitations`; a deleted user's typed sentence is gone with the session (`engine/tests/v1/test_deletion.py`)
- [x] T009 An end for invitations: `0023_invitations_end.sql`, `engine/tests/stack/test_old_data.py`
- [x] T010 The line about allowed actions that nobody reviewed: `auditor/dashboard/tests/feed.test.ts` (with the real job), `overview.test.tsx`
- [x] T011 Redis names: the typed sentence has none of its own, it is in the session, and its tries use the counters of a page's batches. Nothing to add to `KINDS`
- [x] T012 The suites after 55, on `f512f76`: engine 1529 in one run (89% covered), SDK 314 and 27 with the real engine, dashboard 265 and 25 in two browsers, auditor 400, its measuring tool 278 (the 2 with the real embedding model were not run again), method 642; lint and types clean. An earlier run of the engine suite beside others had failures (P-148)
- [x] T013 Merge `68-older-strikes` (PR 77, `0981380`), which holds `70-sessions-before-login` (PR 75, `656b7ef`), and `60-how-to-connect` (PR 79, `a1572c4`)
- [x] T014 The suites after 68 and 60, on `83bd3a5`: engine 1597 in one run (89% covered), SDK 314 and 27 with the real engine, dashboard 320 and 51 in two browsers, auditor 400; types and lint of the dashboard clean. The 27 with the engine first failed because its container could not start: port 48100 was taken. Linux gives the ports from 32768 to 60999 to outgoing connections, so a test stack belongs below them
- [x] T015 Merge `61-landing-page` (PR 81, `dbfec44`). One conflict, in `docs/journal/problems.md`: both sides kept. On `51ecc49`: dashboard 334 and 77 in two browsers. The engine suite runs again after 76 and 78
- [ ] T016 Merge 76 and 78. `0022` of 76 comes after `0023`: a new database, and one that already ran `0023`
- [ ] T017 All suites, the whole attack study, and an update of a database made by a real stack of `main`
- [ ] T018 After the study, in `attacks/security/RESULT.md`: the sentence "The newest whole run", the table "Numbers on the landing page" and the two tables in plain words; then `pnpm run docs`
- [ ] T019 The user story in Firefox and Chromium, the PR

### How each conflict with 55 was solved
| File | Sides | Solved |
|---|---|---|
| `engine/core/orchestrator.py` | 57 added the typed sentence right above `_looks_strange_to_identity`; 55 gave that function the models that were read once | Both: the sentence's two functions, and 55's `models` |
| `engine/v1/routes.py` | An import: `SentenceResult`, `TypedSentence`; `User` | All three |
| `engine/v1/trial.py` | What a test key answers: a sentence; a deletion | Both |
| `engine/tests/stack/test_app_rules.py` | A new column on each side: `typed_sentence`; a model's `signature` | Both |
| `engine/tests/test_update.py` | What came after version 1: `typed_sentence`; what 55 adds | Both lists |
| `engine/tests/v1/test_written_contract.py` | The addresses: `/sentence`; `/v1/users/{user}` | Six addresses, and 55's check of every method |
| `docs/api/openapi.v1.json` | No conflict, but the merged text wasn't what the engine says: the new address's 404 lacked `no_sentence` | Made again with `python -m v1.saved_copy` |
| `docs/api/README.md`, `docs/api/errors.md` | A sentence, an outage; deleting, `%2F` in a name | Both. "Five addresses" is six |
| `docs/architecture/system-design.md` | The dashboard's row; the mailbox's row | One from each |
| `.claude/decisions.md`, `docs/journal/problems.md`, `engine/tests/README.md` | Entries on both sides | All kept, in order. P-107 is fixed by 55. P-133, open in 55, was already fixed by 58: `feed.test.ts` empties the tables first |

### How each conflict with 68 (and 70) and 60 was solved
None was in the code of a service.

| File | Sides | Solved |
|---|---|---|
| `docs/api/README.md` | The limits: tries at a sentence; sessions before a login | All rows, with 57's text for an app |
| `docs/api/errors.md` | `no_sentence`, and `too_many` with what to hold; a session that ends early, and no room before a login | Both sentences in `too_many`, 70's `no_session`, 57's `no_sentence` |
| `engine/docs/testing.md` | `core/sentences.py`; `persistence/before_login.py` | Both rows |
| `auditor/dashboard/README.md` | The line about unreviewed actions; "How to connect" | Both |
| `engine/tests/stack/test_stack_files.py` | The signing key is only the engine's; only the dashboard knows the engine's address | Both tests |
| `auditor/dashboard/lib/docs.json` | No conflict, but a copy of docs that have changed since | Made again with `pnpm run docs` |
| `auditor/dashboard/tests/browser/pages.browser.ts` | No conflict: 60's test waited for the heading "Five addresses", which 55 made six | It waits for a heading without a number |
| `.claude/decisions.md`, `docs/journal/problems.md` | Entries on both sides | All kept, in order |

A typed sentence and 70's smaller sessions don't meet: before a login every action except the login itself is refused (`login_first`), and the login never gets a sentence.
