# Implementation Plan: M2a The platform

**Status**: draft, waits for the developer
**Branch**: `worktree-m2a-plan` | **Base commit**: `1fb6a5a` | **Date**: 2026-12-27
**Spec**: `spec.md` | **Trace brief**: `research.md`

## Summary
M1 gives Sentinel one app key, sessions started by the app, the app's own proof and blocks per session. M2a turns the one key into many apps with separate
data, puts a written contract (`/v1`) in front of the same decision code, and adds ready-made code for the page and the app's server. A person can judge a
case and lift a block. Nothing new has to run, nothing goes online, and nothing costs money.

## Decisions
**(b) BIG** means: a change of mind later redoes a big chunk of work. **(a) small** means: I took a default, and changing it later is cheap.

### (b) Big
| | D-080: How does behaviour get from the page to Sentinel? | D-081: Do decisions go on while Postgres is down? | D-082: How is each app's data kept apart? |
|---|---|---|---|
| **Options** | **A** through the app's own server, which passes it on. **B** straight from the browser, with a short-lived token, as the system design draws it | **A** no: no record, no answer (D-059, M1). **B** yes, for up to an hour from Redis, as the system design says | **A** one database, every row names its app, and Postgres checks it a second time. **B** a database per app. **C** only our code checks |
| **Recommended** | **A** | **A** | **A**, already approved with the system design (section 3). Nothing to answer, listed because it is costly to change |
| **Why** | Sentinel needs no door to the internet. The app's server takes the session from its own login, so the browser can't name another one. It is what M1 builds (D-055), and what the old demo did | A thief can't use an outage to act without a trace. The payouts app holds money anyway when there is no answer (D-034). B rewrites the way records are saved that M1 has just built | One filter forgotten in our code is then not enough to mix two apps up. B needs a new database for every app |
| **What it costs** | The app's server carries about one small request per second and open page. Every app must add one route | Postgres down means every app uses its no-answer rules. Each answer waits for one write; M3 measures how long | One more statement per request |
| **Changing it later** | B adds tokens, a list of allowed web addresses, limits and attack tests for a public door, and a public address when hosting | The record path, its failure tests, and what apps were told about outages | Every table, every query, and moving the data |
| **Depends on it** | Issue 6, only the part that passes behaviour on, and issue 7 | No issue. With B, an extra issue after 5 | Issues 2 to 5 |
| **Can be built without it** | Issues 1 to 5, and the rest of issue 6 | All | Issue 1 |

D-080 and D-081 differ from the approved system design, so they need the developer's word even though nothing waits for D-081.

### (a) Small, with the default I took
| # | Choice | Default, and why | Rejected |
|---|---|---|---|
| D-083 | What waits until after the first public version | Second demo app and published packages (the developer's words). **Needs a yes**: also the admin screen and each app's own analysts, because the approved spec has them here. For now there is one admin, who has the server | All of it now: about two more issues, and nothing in M2b needs them |
| D-083 | The typing challenge | Built last, as issue 7. Nothing depends on it, so it can be dropped or moved without loss. **The developer's to cut** | First: then the parts M2b needs come later |
| D-084 | How fixed the contract is | Version 1 may still change until the first app that isn't ours uses it. A check compares it with a saved copy, so it never changes by accident | Freezing it now, before the payouts app has tried it |
| D-085 | Adding apps, keys and settings | One command, run by the admin on the server as the database's owner. The engine can't make its own keys. An app's settings are one file in the app's folder; the command loads it, and the server code reads the same file for its no-answer rules | A second closed port on the engine, as in the design; a screen (D-083) |
| D-085 | The three strictness levels | The limits the code has already: 0.40/0.75 strict, 0.50/0.85 normal, 0.60/0.92 relaxed and only on a known device. M4 sets them by numbers | New numbers nobody has measured |
| D-086 | How a person lifts a block | A database function that looks up the analyst's open login itself, does one thing and writes down who, when and why. **Differs from the design** (dashboard calls the engine) with the same limit: whoever controls the dashboard's server can act as a logged-in analyst | A second port on the engine and signed logins between the two |
| D-086 | Who makes a block longer | Nobody. M1's blocks last 1 hour and the device stays strict for 24; the design's step "auditor lengthens a ban" is dropped until numbers ask for it | The auditor's fixed rules: they would act on what the AI recommends |
| D-087 | How models are stored | As now, plus a signature made with a key only the engine has, checked before a model is opened. M4 replaces the models anyway | A new storage format now (M1's plan expected one here): built twice |
| D-088 | How a key is sent | A number for the press, its kind, and two times. The kinds: letter, digit, space, punctuation, delete, enter, other. Password fields: no kind. **This changes what the engine sees**: a capital letter now pairs, and password fields count. The PR says so for M3 | The key itself; leaving password fields out, as the old demo did, since at login there is little else |
| D-089 | Deleting a user | Models, devices and live data go at once. Records and reviews stay for their 90 days with a random name instead of the user, and without address, place, device and browser; the texts of the AI's review steps go. Blocks stay until they end | Deleting the records too: a thief could wipe the trace |
| D-089 | Deleting old data | A daily job inside the engine calls one database function, with a lock so that it runs once | Another container |
| D-090 | The device's number | The server code makes a random one and keeps it in a cookie that scripts can't read | Letting the page make it, as the old demo did |
| D-090 | Language and place of the ready-made code | TypeScript without other packages, in `sdk/`, used from this repo. The other languages use the written contract | Python as well: nobody needs it yet |

**Always the developer's, and not in M2a**: publishing a package, any account, a domain or host, anything that costs money or goes online.

## Technical Context
**Language**: Python 3.11 (engine), TypeScript on Node.js 22 (`sdk/`, dashboard) | **Storage**: Postgres and Redis, as today; no new service
**Testing**: pytest and vitest with the local stack; the page's code also in a real Firefox and Chromium, by the session that builds it
**Constraints**: `/stream/*`, `/evaluate` and the audit record's format stay (D-008); the memory limit of the stack stays at 3 GB; M1's issues 21 to 25 are merged first

## Constitution Check
| Article | Before | After | Note |
|---|---|---|---|
| I, II. Spec first, from evidence | pass | pass | The milestone's goal still needs the developer's approval; assumptions are labelled |
| III. Trace before plan | pass | pass | 44 citations checked; M1's unbuilt code is traced again per issue |
| IV. No claim without a number | pass | pass | SC-001 to SC-008; what stays unproven is a table in the spec |
| V. Every change to detection | pass | pass | D-088 says so for M3; the old formats keep their answers (SC-007) |
| VI. Privacy | pass | pass | Characters no longer leave the page |
| VII. Test first | pass | pass | |
| VIII. Simplicity | pass | pass | Nothing new to run. New: the folder `sdk/`, the tables for apps, keys, settings and verdicts |
| IX, X. Developer accepts, bot writes | pass | pass | Nothing starts before the approval |

## Design
```mermaid
flowchart LR
    P[Page with Sentinel's script] -- "timing, kinds of keys" --> A[App's server with Sentinel's code]
    A -- "app key: start, behaviour, question, what happened, delete" --> V["Engine: /v1"]
    O["Old formats: /stream, /evaluate"] --> D
    V -- "translated" --> D[Engine: the same decision code]
    D -- "live state, per app" --> R[(Redis)]
    D -- "record and block, per app" --> G[(Postgres)]
    C[Admin's command] -- "apps, keys, settings" --> G
    G --> U[Auditor recommends]
    U --> G
    G <-- "look, verdict, lift a block" --> B[Dashboard: a person]
```

**The contract**, all with the app's key. Names may change while it is built (D-084).
| Address | Carries | Builds on |
|---|---|---|
| `POST /v1/sessions` | Device, address and browser as the app's server sees them; the user, if known | M1's `POST /sessions` |
| `POST /v1/sessions/{id}/behaviour` | One numbered batch: key presses and mouse points | `/stream/*` |
| `POST /v1/decisions` | Session, user, which proofs they have, action, details, the app's request number, question number, number of the last batch, the question it follows | `/evaluate` |
| `POST /v1/sessions/{id}/outcomes` | Login worked or failed, proof passed or failed, fraud confirmed, what was done without an answer | M1's proof address |
| `GET` and `POST /v1/challenges/{id}` | The sentence; what was typed (issue 7) | - |
| `DELETE /v1/users/{id}` | - | - |

An answer: allow, challenge or block; reasons as fixed words; reference; missing evidence; until when it counts (5 minutes); which proofs count. An error: a fixed
word, one sentence, and a link into the list of errors. It never repeats the input.

| Requirement | Change | Today |
|---|---|---|
| FR-001, FR-002 | Tables for apps and keys (only a hash, live or test, revoked when). The engine can only read them, and trusts its copy for 60 seconds | M1: one key from the environment |
| FR-003 | A column `app` on every table of the engine, the review queue and the reviews. Each engine request sets its app for its own transaction, and a Postgres rule shows it only those rows. Redis names start with the app. The auditor's limit counts per app and user | No table or name knows an app |
| FR-004 | Counts per app beside M1's per session and user | Per session |
| FR-005, FR-017 | The settings file, stored with a number that goes into each record's columns. The record's own format stays | One set of limits |
| FR-006, FR-007 | The user is bound to the session once, when a login works. Until then nothing is learned | M1: bound at the start |
| FR-008 to FR-010, FR-019 | `/v1` translates into the old forms. A press number stands in for the key's name, and "delete" for the backspace key | Names of keys |
| FR-011 to FR-013 | `sdk/browser` (collects and sends) and `sdk/server` (session, question, time limit of half a second, no-answer rule, one route that passes behaviour on) | The old demo's code |
| FR-014 | `DELETE /v1/users/{id}` and the daily job (D-089) | Nothing is ever deleted |
| FR-015 | A signature over each model (D-087); one read per question | A checksum beside the model; up to four reads |
| FR-016 | Table for verdicts and looks; the function that lifts a block; both on the case page | Read-only pages |
| FR-018 | The engine picks a sentence of 60 to 80 characters, so one sample of typing (50 presses) fits. It checks that all of it was typed, and uses the existing typing score | Checked in the page only |

**What each part may do in Postgres** stays as in D-029, with three additions: the engine reads apps, keys and settings; the dashboard adds verdicts and looks;
the dashboard may call the one function that lifts a block.

## Test Approach
| Scenario | Test | Why it fails today |
|---|---|---|
| US1.1, 1.6 | Two keys under steady use, then one revoked; the clock moved by 60 seconds | One key |
| US1.4, 1.7, SC-001 | Two apps, the same user name; every address and table tried from the other app. Once more with our own filter switched off | Shared names |
| US1.5 | One app at its limit, the other's waiting time compared | No limit per app |
| US1.2, 1.3, US3.2 to 3.4 | One test per address, error and kind of test answer; the contract compared with its saved copy | No `/v1` |
| US2 | The server code against a Sentinel that is slow, stopped, or answers nonsense, for each rule | No such code |
| US4.1, SC-004 | Typing in every kind of field; everything sent, logged and stored is searched | The page sends the key |
| US4.2 to 4.4, SC-005 | Rows with old dates; a user with a model, devices, a session, a block and a case, deleted | Nothing is deleted |
| US5 | A block lifted by an admin, by a logged-out session, and twice | Pages only read |
| US6 | Sentence right, wrong, half, pasted; then a withdrawal is asked for | No challenge in the engine |
| US3.1, SC-006 | A fresh agent session gets only the quickstart. Reported as an agent's result, never as a person's | No quickstart |
| SC-007 | `engine/tests/test_same_decisions.py`, before and after each engine issue | It passes; it must keep passing |

## Issues (one PR each)
| # | Issue | Serves | Needs | Waits for a big decision? | Size |
|---|---|---|---|---|---|
| 1 | **Spec, plan and decisions of M2a on `main`** | - | approval | no | S |
| 2 | **Every app has its own keys and data** | FR-001 to 004, SC-001, SC-002 | 1, all of M1 | no: D-082 is approved | L |
| 3 | **One written contract for apps** | FR-005 to 010, 017, 019, SC-007 | 2 | no | L |
| 4 | **A person can judge a case and lift a block** | FR-016, SC-008 | 2 | no | M |
| 5 | **Data has an end, and a user can be deleted** | FR-014, 015, SC-005 | 3 | no | M |
| 6 | **Protect an action with a few lines** | FR-011 to 013, SC-003, SC-004, SC-006 | 3 | only its last part: D-080 | L |
| 7 | **Type a sentence instead** | FR-018 | 6 | yes: D-080 | M |

Issues 4 and 3 can run side by side (dashboard and engine), and so can 5 and 6 (engine and `sdk/`). Two that add a table agree on the number of their file first.
Issue 2 touches `auditor/api/agents/reviews.py`, so it doesn't run beside M1b's second issue.

**The way to M2b is 1, 2, 3, 6.** Issues 4 and 5 must be done before anyone can visit Sentinel. Nothing needs issue 7.

### 1. Spec, plan and decisions of M2a on `main`
- **What**: the local branch `worktree-m2a-plan`. The system design and the system spec are changed where the developer's answers differ from them (D-080, D-081, D-083,
  D-085, D-086).
- **Acceptance**: the approval is written at the top of the plan; the design no longer says something the decisions deny; checks are green; must not: an open
  decision is written down as accepted.
- **You check**: read the decisions once more.
- **Labels**: `type:docs`, `area:method`

### 2. Every app has its own keys and data
- **What**: apps, keys and limits per app; the app on every row and in every Redis name; the second check in Postgres; the admin's command. M1's one key becomes
  the first app's, so one command still starts everything. The engine also learns to ignore a block that is marked as lifted, so that issue 4 needs no engine code.
- **Acceptance**: two apps with the same user name share nothing, also with our own filter switched off; a new key works before the old one is revoked; a
  revoked one stops within 60 seconds; a block marked as lifted no longer counts; an app at its limit doesn't slow the other; the old formats answer as before; must not: a readable key in the database or a log.
- **You check**: add an app, ask with its key, revoke it, ask again.
- **Labels**: `type:feature`, `area:engine`

### 3. One written contract for apps
- **What**: `/v1` as above, settings per action, test keys, errors with fixed words, the saved copy of the contract and its check, `docs/api/`.
- **Acceptance**: each address has a test for a right, a wrong and a repeated request; an unknown action is refused; a session that started without a user can't
  change its user after login; a test key leaves nothing in real data; a changed contract fails the check; must not: a reason or an error repeats what was sent.
- **You check**: ask the three fixed answers with a test key.
- **Labels**: `type:feature`, `area:engine`

### 4. A person can judge a case and lift a block
- **What**: verdict with a reason, "lift this block", and a list of who looked, on the case page.
- **Acceptance**: after a lift the session's next question is judged normally and the device is no longer strict because of it; the AI's recommendation stays as it was;
  must not: a lift without an open admin login, or a second one for the same block.
- **You check**: get a session blocked, lift it, go on. In Firefox too.
- **Labels**: `type:feature`, `area:auditor`

### 5. Data has an end, and a user can be deleted
- **What**: the daily job, deleting a user, signed models, one read per question.
- **Acceptance**: rows older than their time are gone after the job; after a deletion a search in Postgres, Redis and the logs finds no trace of the user; a model
  that was changed in the database is not opened; decisions stay the same; must not: a deletion ends a block.
- **You check**: use a user, delete it, search for its name.
- **Labels**: `type:feature`, `area:engine`

### 6. Protect an action with a few lines
- **What**: `sdk/browser`, `sdk/server`, the quickstart and a small example page. **Build order**: collecting, the no-answer rules and the quickstart first; the route
  that passes behaviour on last, because only that waits for D-080.
- **Acceptance**: no character leaves the page from any kind of field; with Sentinel slow or stopped each rule is followed within 1 second; the example shows all three
  answers; a fresh session protects an action with only the quickstart; must not: an error counts as allow.
- **You check**: follow the quickstart yourself and note where you got stuck. That is the first real result for SC-006.
- **Labels**: `type:feature`, `area:sdk`

### 7. Type a sentence instead
- **What**: sentences and their check in the engine, the box in `sdk/browser`, and the app's own proof as the other way.
- **Acceptance**: a whole sentence is enough for a harmless action; a wrong, half or pasted one isn't; the characters are stored nowhere; must not: it counts for money, payout
  method or email, makes a device known, or teaches Sentinel anything.
- **You check**: type it, then paste it.
- **Labels**: `type:feature`, `area:sdk`

## What changes in the architecture docs
`docs/architecture/system-design.md` (sections 1, 3, 4, 5, 6), `specs/000-system/spec.md` (when FR-019 and FR-033 are due), the engine's `api.md`, `storage.md`,
`data-flow.md`, `threat-model.md` and `sentinel_middleware.md` (replaced by the quickstart), and the dashboard's README. Each in the PR that makes it wrong.

## Risks
- **M1 isn't finished.** Its issues 21 to 25 change the code that 2, 3 and 5 build on. If their result differs from their plan, this plan is corrected first.
- **Issues 2 and 3 are large**, and everything waits for them. If 2 grows, the limits per app can move to 3.
- **More challenges at first**: the page now sends press numbers, so typing looks a little different from what `v2.1` saw. M3 measures it.
- **A new check for `sdk/` on GitHub** runs, but only the developer can make it required (branch settings).

## Assumptions (agent)
- Limits per app start at 300 behaviour requests and 50 questions per second, each a setting. The first number covers 250 sessions at one request a second.
- An answer counts for 5 minutes (system design). The same question gets the same answer for just as long; M1 keeps it for 60 seconds.
- The app marks an answer as used, in the same step that does the action (system design). Sentinel can't do that for it.

## Complexity Tracking
None.
