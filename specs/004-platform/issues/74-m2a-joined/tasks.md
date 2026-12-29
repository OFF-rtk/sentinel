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
- [x] T016 Merge `76-fair-reviews` (PR 80, `ead209a`). On `b079c0b`: auditor 448, the engine's tests of the queue, migrations, storage, deletion and lifts 392, the dashboard's of the feed, analysts and people 66
- [x] T020 Merge `78-blocked-sessions` (PR 82, `afcb39a`): `2279957`. Its second review comes after this
- [x] T021 (`16b03c7`; PRIV-29 is closed since the study) The issues and target dates of the holes that stay open, asked for by the developer: #83 (P-006 to P-009) 2027-01-08; #84 (PRIV-22), #85 (PRIV-16) and #86 (P-143) 2027-01-15, and #91 (two apps that wait use up all threads) the same day; #87 (P-091, P-084, rest of P-013), #88 (P-072, rest of PRIV-35), #89 (P-012, the level and upright robot) and #90 (PRIV-2, impossible journey in small steps) 2027-02-19. #92 (the dashboard's server can act as an admin, D-086, D-115) 2027-03-12. P-150 is #78. PRIV-29 is #76: the final study decides whether it is closed, with 6 and with 30 blocked sessions of the same user. From the threat model's "What stays", by section:
  - #93, 2027-01-15: the 5 minutes after a proof in the same session (5). #94, 2027-02-19: the owner's device made strict, and the limit per user used up (5, 7); the last place that is moved is #90. #95, 2027-01-15: no speed limit while Redis is away (6a), and one app's flood slows the others (1b). #96, 2027-03-12: an older signed model put back (11)
  - #97, 2027-01-15, after the payouts app uses `/v1`: `/evaluate` and the other old addresses go (9). Added to #89: logging in again before 145 strange keys (5). Added to #85: the console's shared tries
  - The rest are limits, not open work, and the threat model says so: the keys and the app are believed, the owner's second proof or device in other hands, a VPN near the owner, a program that types the sentence, what a deletion takes away, proofs while a part is down, another answer for a known device (10)
  Into `docs/journal/problems.md`, `attacks/security/RESULT.md`, `engine/docs/threat-model.md`, `docs/remaster-plan.md` and a decision, after 78
- [x] T017 All suites, on `16b03c7` (the engine's run began on `2279957`, the same code): engine 1615 in one run alone (89%), auditor 448, its measuring tool 278 and 2 skipped, the policy search with the real model 2, dashboard 334, in two browsers 77, SDK 314 and 27 against a real engine, method 642; types and style clean
- [x] T022 An update of a database made by a real stack of `main` (`f0b568c`): below
- [x] T023 The whole attack study, on `4e204f0` from an empty database: 120 of 121 tests, 27 of 28 files, PRIV-16 fails as before. The first run, on `2cee6fa`, had 119 of 121 because a new case disturbed the test after it (P-149). And PRIV-29 with 6 and with 30 blocked sessions of the same user
- [x] T018 After the study, in `attacks/security/RESULT.md`: the sentence "The newest whole run", the table "Numbers on the landing page" and the two tables in plain words; then `pnpm run docs`
- [x] T019 The user story in Firefox and in Chromium: below
- [ ] T024 The PR: its text is `pr.md`. Not opened yet, because nothing is written to GitHub for now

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

### How each conflict with 76 was solved
None was in the code of a service.

| File | Sides | Solved |
|---|---|---|
| `auditor/api/README.md` | A withdrawal behind a flood of other names waits behind all of them, and is only a number on the dashboard; since 76 it is among the first | 76's text, because its code is what runs now. That a quiet record without a review is counted on the dashboard still stands, in the point about the 24 hours |
| `auditor/README.md` | "How to connect" at the dashboard; "kinds, users and apps in turn" at the API | One row from each |
| `attacks/security/README.md` | `test_flood_before_login.py`; the longer row of `test_flood.py` | Both |
| `engine/tests/test_update.py` | `typed_sentence`; `SINCE_TURNS` | Both |
| `auditor/api/tests/test_update_beside.py` | No conflict, but it expected `0022` to be the last migration | It runs twice: `0022` and `0023` in order, and `0022` on a database that already has `0023`. Both work |
| `.claude/decisions.md`, `docs/journal/problems.md` | Entries on both sides | All kept, in order |

**What was checked where 76 meets the others**: the migrations change no table that 59's row rules guard, and the dashboard has no way to the queue. The two new columns name nobody. The count of unreviewed actions excludes what 76 reviews, and its test runs the real hourly job on the new schema.

**800,000 waiting records on `b079c0b`**, half of them from one user, 1,200 users in all, on the laptop with other work beside it, one run each:
- Giving out the rounds: 150 looks, half of them under 0.66 seconds, the longest 0.83. No user had two records in one round.
- A choice: half under 3 ms, the longest 35 ms in 400; while rounds were given out 188 ms once in 150. With the flood's user at the limit the longest of 200 was 4 ms.
- The hourly job (`engine/tests/replay/old_data_cost.py --queue 800000`): 1,433 rounds, the longest 0.29 seconds, 53 in all. 200,101 records were left, and 101 cases, the same as before `0022`.

### How each conflict with 78 was solved
None was in the code of a service.

| File | Sides | Solved |
|---|---|---|
| `docs/api/README.md` | Batches "and tries at a sentence together"; which sessions end first when the memory is full | Both, and the dashboard's copy made again |
| `attacks/security/README.md` | The longer row of `test_flood.py`; the flood before a login also restarts the copy's engine | One row from each |
| `docs/journal/problems.md` | P-150 stood under "Open" and is fixed by 78 | Only under "Fixed" |
| `.claude/decisions.md` | Entries on both sides | All kept. D-155 had no row in the index: added |

### The update of a real database of `main`
A stack built from `f0b568c` in a copy of its own (`attacks/security/setup.sh`), filled through its own engine and its running auditor: 83 records, 2 users with typing models, a blocked robot, 5 records that waited, an analyst who was logged in. Then the steps the developer takes: `scripts/create-env.sh`, `docker compose up --build --wait`.
- **Worked**: 16 migrations, all services healthy after 46 seconds with the images already built. Every row was there before and after, and only new columns came. The analyst stayed logged in, and the old password works. The 5 waiting records were reviewed.
- **As planned**: both typing models are set aside (`user_behavior_models_before_proof`), so the users teach a new one, and known devices ask for a proof once.
- **A block of `main` doesn't come along**: it was a ban in Redis, which nothing reads any more. The robot's record is kept.
- **Without `create-env.sh`** nothing starts, and the message names that script.
- **The backup**: `pg_dump` of the one database brings back every row but not the logins, and 13 grants failed. `pg_dumpall` brought back everything, and the update was then made on that. It is the command in the PR.

**And from the state after the third batch of PRs** (PR 66's commit `5f4d660`), because the PRs are merged in batches: a stack filled by three of the attack files (730 records, 34 typing models, 9 blocks, 708 records that wait), then the same two commands. 6 migrations (0018 to 0023), every table has at least its rows from before, all services healthy. Its models have no signature, so each of their users gives one proof and starts a new one (D-123): tried with one, CHALLENGE, then ALLOW after the proof. `test_lift.py` and the takeover test pass on the updated stack.

### The user story, in Firefox and in Chromium
On the updated stack, and again on an empty database (`4e204f0`), with the three files taken from `docs/quickstart.md`: the admin adds an app and its settings on the screens. An unknown browser is asked for a proof, after the code it is allowed, and again without one. A perfectly even mouse is stopped, and a code doesn't help. The admin lifts the block with a reason, and the browser goes on. The app deletes the user: 204, and the next question asks for a proof. No error in the admin's pages.
