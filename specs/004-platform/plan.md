# Implementation Plan: M2a The platform

**Status**: the developer gave a go-ahead for further milestones on 2026-12-27 ("little decisions can stay open but bigger decisions where a change in my mind would
redo a big chunk of work then you can stop there"), but has not seen this plan.
**Waits for the developer's word**: D-080, D-081 and D-083, see below. Every other decision here is Proposed too.
**Branch**: `43-m2a-plan` | **Base commit**: `22d3574` | **Date**: 2026-12-27, corrected on 2026-12-28 to M1 as it was built
**Spec**: `spec.md` | **Trace brief**: `research.md`

## What the developer has and hasn't confirmed
| | |
|---|---|
| **Confirmed** | The system design and the system spec (PR 12). M2 in two halves (D-041). The second demo app and published packages may wait (passed on by the coordinator, 2026-12-27) |
| **Go-ahead without having seen it** | As the agent reads their words above: building what no big decision touches, so issues 2 to 5, and issue 6 up to its last part |
| **Open, theirs alone** | **D-080**: the way behaviour travels. **D-081**: answers while Postgres is down. **D-083**: whether the admin screen and each app's own analysts may wait, and whether the typing challenge is built in M2a |

| Decision | Which issue waits | What can go on |
|---|---|---|
| D-080 | The last part of 6 (the route that passes behaviour on), and 7 | 2 to 5, and the rest of 6 |
| D-081 | None. With option B an extra issue comes after 5 | All |
| D-083 | 7, because the developer may cut it. If the screen or the analysts may not wait: about two extra issues after 4 | 2 to 6 |

## Summary
M1 gave Sentinel one app key, sessions started by the app, the app's own proof and blocks per session. M2a turns the one key into many apps with separate
data, puts a written contract (`/v1`) in front of the same decision code, and adds ready-made code for the page and the app's server. A person can judge a
case and lift a block. Nothing new has to run, nothing goes online, and nothing costs money.

## Decisions
**(b) BIG** means: a change of mind later redoes a big chunk of work. **(a) small** means: I took a default, and changing it later is cheap.

### (b) Big
| | D-080: How does behaviour get from the page to Sentinel? | D-081: Do decisions go on while Postgres is down? | D-082: How is each app's data kept apart? |
|---|---|---|---|
| **Options** | **A** through the app's own server, which passes it on. **B** straight from the browser, with a short-lived token, as the system design draws it | **A** no: no record, no answer (D-059, M1). **B** yes, for up to an hour from Redis, as the system design says | **A** one database, every row names its app, and Postgres checks it a second time. **B** a database per app. **C** only our code checks |
| **Recommended** | **A** | **A** | **A**, as in the system design that the developer confirmed (section 3). Listed because it is costly to change |
| **Why** | Sentinel needs no door to the internet. The app's server takes the session from its own login, so the browser can't name another one. It is what M1 built (D-055), and what the old demo did | A thief can't use an outage to act without a trace. The payouts app holds money anyway when there is no answer (D-034). B rewrites the way records are saved that M1 has just built (D-068) | One filter forgotten in our code is then not enough to mix two apps up. B needs a new database for every app |
| **What it costs** | The app's server carries about one small request per second and open page. Every app must add one route | Postgres down means every app uses its no-answer rules. Each answer waits for one write; M3 measures how long | One more statement per request |
| **Changing it later** | B adds tokens, a list of allowed web addresses, limits and attack tests for a public door, and a public address when hosting | The record path, its failure tests, and what apps were told about outages. Since M1 also copies of blocks and known devices in Redis, because every question reads both from Postgres | Every table, every query, and moving the data |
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
| D-085 | The three strictness levels | The limits the code has already, from which on a risk asks for proof: 0.40 strict, 0.50 normal, 0.60 relaxed and only on a known device. **They no longer say when to block**: since M1 no risk alone blocks (D-066), so a level changes how soon an app's users are asked, never who is blocked. M4 sets them by numbers | New numbers nobody has measured |
| D-086 | How a person lifts a block | A database function that looks up the analyst's open login itself, does one thing and writes down who, when and why. **Differs from the design** (dashboard calls the engine) with the same limit: whoever controls the dashboard's server can act as a logged-in analyst. **After a lift, what the session did before it no longer counts**: its strikes, its mouse score, and the 24 strict hours of the device. M1 keeps them, so an ignored block would come back at the next question. The session's own proof stays ended (M1 ends it with the block), so on a device that isn't known its user types one new code | A second port on the engine and signed logins between the two; only ignoring the block (see left); ending the session (the person would have to log in again, although the block was wrong) |
| D-086 | Who makes a block longer | Nobody. M1's blocks last 1 hour and the device stays strict for 24; the design's step "auditor lengthens a ban" is dropped until numbers ask for it | The auditor's fixed rules: they would act on what the AI recommends |
| D-087 | How models are stored | As now, plus a signature made with a key only the engine has, checked before a model is opened. A wrong signature is a damaged model as in M1: it asks for proof, and is replaced only after one (D-068). **So a lost key costs every user a proof and what was learned.** M4 replaces the models anyway | A new storage format now (M1's plan expected one here): built twice |
| D-088 | How a key is sent | A number for the press, its kind, and two times. The kinds: letter, digit, space, punctuation, delete, enter, other. Password fields: no kind. **This changes what the engine sees**: a capital letter now pairs, and password fields count. The PR says so for M3 | The key itself; leaving password fields out, as the old demo did, since at login there is little else |
| D-089 | Deleting a user | Models, devices and live data go at once. Records and reviews stay for their 90 days with a random name instead of the user, and without address, place, device and browser; the texts of the AI's review steps go. Models that M1 set aside go too. Blocks stay until they end, at most an hour, then lose the name. The strict hours after them aren't needed: with its devices gone, the user is asked for proof everywhere | Deleting the records too: a thief could wipe the trace |
| D-089 | Deleting old data | A job inside the engine calls one database function every hour, with a lock so that it runs once. Hourly and not daily, because a block that ended has to lose its name in time (SC-005) | Another container; a daily run |
| D-085 | How many sessions an app may start | 20 a second for each app, a setting. More get a refusal, and the app follows its rule for "no answer"; sessions that run already go on. Chosen, not measured: sessions that nobody uses end after 30 minutes, so at most 36,000 of about 600 characters wait in Redis, which has 96 MB | A limit per user or device: a stranger could use up the owner's (D-064). None, as in M1: one app can fill Redis for all |
| D-090 | The device's number | The server code makes a random one and keeps it in a cookie that scripts can't read | Letting the page make it, as the old demo did |
| D-090 | Language and place of the ready-made code | TypeScript without other packages, in `sdk/`, used from this repo. The other languages use the written contract | Python as well: nobody needs it yet |

**Always the developer's, and not in M2a**: publishing a package, any account, a domain or host, anything that costs money or goes online.

## Technical Context
**Language**: Python 3.11 (engine), TypeScript on Node.js 22 (`sdk/`, dashboard) | **Storage**: Postgres and Redis, as today; no new service
**Testing**: pytest and vitest with the local stack; the page's code also in a real Firefox and Chromium, by the session that builds it
**Constraints**: `/stream/*`, `/evaluate` and the audit record's format stay (D-008); the memory limit of the stack stays at 3 GB; M1's issues 18 to 25 and M1b's 26, 27 and 37 are merged first

## Constitution Check
| Article | Before | After | Note |
|---|---|---|---|
| I, II. Spec first, from evidence | pass | pass | The developer hasn't seen the milestone's goal; assumptions are labelled |
| III. Trace before plan | pass | pass | Traced again on M1 as built, 86 citations checked; each issue traces again |
| IV. No claim without a number | pass | pass | SC-001 to SC-008; what stays unproven is a table in the spec |
| V. Every change to detection | pass | pass | D-088 says so for M3; the old formats keep their answers (SC-007) |
| VI. Privacy | pass | pass | Characters no longer leave the page |
| VII. Test first | pass | pass | |
| VIII. Simplicity | pass | pass | Nothing new to run. New: the folder `sdk/`, the tables for apps, keys, settings and verdicts |
| IX, X. Developer accepts, bot writes | pass | pass | What waits for the developer's word is listed at the top and isn't built before it |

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
| `POST /v1/decisions` | Session, user, which proofs they have, action, details, the app's request number, question number, number of the last batch, the question it follows, the user's role | `/evaluate` |
| `POST /v1/sessions/{id}/outcomes` | Login worked or failed, proof passed or failed, fraud confirmed, what was done without an answer | M1's proof address |
| `GET` and `POST /v1/challenges/{id}` | The sentence; what was typed (issue 7) | - |
| `DELETE /v1/users/{id}` | - | - |

**What `/v1` has to bring along since M1 and M1b**, found in the trace:
- **The role, and when the session started.** Without the role `customer` and an age of the session, every quiet record is reviewed (D-072). The app says the role; the engine notes the start
  itself, instead of believing the app.
- **Action names** in the settings file have the form that the auditor reads: letters, digits, spaces, `_` and `-`, at most 60. An app's own details are added to the auditor's list (D-070).
- **One batch holds keys and mouse, the engine counts them apart.** Both halves are saved in one step under the session's lock. Else a batch that is sent again after an error is refused as old,
  although one half was lost.
- **A session without a user** counts as never started in M1. When a login works, the engine binds the user, checks whether the device is strict (M1 does that only at the start) and counts the
  session towards the user's 20. Until then only the app's limit holds, because nobody's 20 apply.
- **Passing the typed sentence is not M1's proof.** That one makes the device known and answers every CHALLENGE for 5 minutes; the sentence may do neither.

An answer: allow, challenge or block; reasons as fixed words; reference; missing evidence; until when it counts (5 minutes); which proofs count. An error: a fixed
word, one sentence, and a link into the list of errors. It never repeats the input.

| Requirement | Change | Today |
|---|---|---|
| FR-001, FR-002 | Tables for apps and keys (only a hash, live or test, revoked when). The engine can only read them, and trusts its copy for 60 seconds. When Postgres is away for longer, the answer is 503, never "yes" | One key from the environment, read once at the start |
| FR-003 | A column `app` on every table of the engine, the review queue and the reviews. Each engine request sets its app for its own transaction, and a Postgres rule shows it only those rows. All statements go through one function (`engine/persistence/database.py:50`), so that has one place. Redis names start with the app, and those made of user and device keep the user apart, so that issue 5 finds them. The auditor's two limits (5 blocks and 5 other records a minute) count per app and user | No table or name knows an app |
| FR-004 | Counts per app beside M1's per session and user; new sessions per app and second | Per session and per user. New sessions: no limit, at most 20 at once for each user |
| FR-005, FR-017 | The settings file, stored with a number that goes into each record's columns. The record's own format stays. A level moves the limit for a challenge only | One set of limits, 0.40 to 0.60 |
| FR-006, FR-007 | The user is bound to the session once, when a login works. Until then nothing is learned | Bound at the start |
| FR-008 to FR-010, FR-019 | `/v1` translates into the old forms. A press number stands in for the key's name, and `Backspace` for a deletion | Names of keys |
| FR-011 to FR-013 | `sdk/browser` (collects and sends) and `sdk/server` (session, question, time limit of half a second, no-answer rule, one route that passes behaviour on) | The old demo's code |
| FR-014 | `DELETE /v1/users/{id}` and the hourly job (D-089). It covers what M1 added: blocks, proven devices, the last place, the models set aside, and the old columns of `user_context`. User IDs leave the engine's log lines | Nothing is deleted because of its age |
| FR-015 | A signature over each model (D-087); one read per question, learning included | A checksum beside the model. One read to judge, one more of each model to learn |
| FR-016 | Table for verdicts and looks; the function that lifts a block; both on the case page. In the engine: the evidence from before a lift is dropped | Read-only pages; the evidence stays in the session |
| FR-018 | The engine picks a sentence of 60 to 80 characters, so one sample of typing (50 presses) fits. It checks that all of it was typed, and uses the existing typing score | Checked in the page only |

**What each part may do in Postgres** stays as in D-029, with three additions: the engine reads apps, keys and settings; the dashboard adds verdicts and looks;
the dashboard may call the one function that lifts a block.

## Test Approach
| Scenario | Test | Why it fails today |
|---|---|---|
| US1.1, 1.6 | Two keys under steady use, then one revoked; the clock moved by 60 seconds | One key |
| US1.4, 1.7, SC-001 | Two apps, the same user name; every address and table tried from the other app. Once more with our own filter switched off | Shared names |
| US1.5 | One app at each of its limits, new sessions too; the other's waiting time compared | No limit per app |
| US1.2, 1.3, US3.2 to 3.4 | One test per address, error and kind of test answer; the contract compared with its saved copy | No `/v1` |
| US2 | The server code against a Sentinel that is slow, stopped, or answers nonsense, for each rule | No such code |
| US4.1, SC-004 | Typing in every kind of field; everything sent, logged and stored is searched | The page sends the key |
| US4.2 to 4.4, SC-005 | Rows with old dates; a user with a model, devices, a session, a block and a case, deleted | Nothing is deleted |
| US5 | A block for each reason (strikes, robot mouse, forbidden action, two signs) lifted by an admin, then the next question; a lift by a logged-out session, and twice | Pages only read |
| US6 | Sentence right, wrong, half, pasted; then a withdrawal is asked for | No challenge in the engine |
| US3.1, SC-006 | A fresh agent session gets only the quickstart. Reported as an agent's result, never as a person's | No quickstart |
| SC-007 | `engine/tests/test_same_decisions.py`, before and after each engine issue | It passes; it must keep passing |

## Issues (one PR each)
| # | Issue | Serves | Needs | Waits for the developer? | Size |
|---|---|---|---|---|---|
| 1 | **Spec, plan and decisions of M2a on `main`** (#43) | - | M1 and M1b's built parts | no | S |
| 2 | **Every app has its own keys and data** (#44) | FR-001 to 004, SC-001, SC-002 | 1, all of M1 | no: D-082 follows the confirmed design | L |
| 3 | **One written contract for apps** | FR-005 to 010, 017, 019, SC-007 | 2 | no | L |
| 4 | **A person can judge a case and lift a block** | FR-016, SC-008 | 2 | no | M |
| 5 | **Data has an end, and a user can be deleted** | FR-014, 015, SC-005 | 3 | no | M |
| 6 | **Protect an action with a few lines** | FR-011 to 013, SC-003, SC-004, SC-006 | 3 | only its last part: D-080 | L |
| 7 | **Type a sentence instead** | FR-018 | 6 | yes: D-080, and D-083 (it may be cut) | M |

Issues 3 to 7 are not on GitHub yet.

Issues 4 and 3 can run side by side (dashboard and engine), and so can 5 and 6 (engine and `sdk/`). Two that add a table agree on the number of their file first.
Issue 2 touches `auditor/api/agents/reviews.py`, so it doesn't run beside the small issue that teaches the auditor the engine's new signs. Issue 4 now changes the engine a
little, in the code that asks for blocks; it and 3 agree on who goes first there.

**The way to M2b is 1, 2, 3, 6**, so D-080 is the first answer that is needed. Issues 4 and 5 must be done before anyone can visit Sentinel. Nothing needs issue 7.

### 1. Spec, plan and decisions of M2a on `main` (#43)
- **What**: the spec, plan and decisions of M2a, corrected where M1 and M1b turned out differently from their plans.
- **Acceptance**: the plan says exactly what the developer has and hasn't confirmed; D-080, D-081 and D-083 stay open and are written as open; the system design and
  system spec are not changed where a decision is open; checks are green; must not: an open decision is written down as accepted.
- **You check**: read the decisions D-080 to D-090 and answer the big ones.
- **Labels**: `type:docs`, `area:method`

### 2. Every app has its own keys and data (#44)
- **What**: apps, keys and limits per app, the number of sessions an app may start among them (M1 left that open, D-064); the app on every row and in every Redis name; the
  second check in Postgres; the admin's command. M1's one key becomes the first app's, so one command still starts everything. The engine also learns to ignore a block that is
  marked as lifted.
- **Acceptance**: two apps with the same user name share nothing, also with our own filter switched off; a new key works before the old one is revoked; a
  revoked one stops within 60 seconds; a block marked as lifted no longer counts; an app at its limit doesn't slow the other; the number of sessions an app starts is limited; the old formats answer as before; must not: a readable key in the database or a log.
- **You check**: add an app, ask with its key, revoke it, ask again.
- **Labels**: `type:feature`, `area:engine`

### 3. One written contract for apps
- **What**: `/v1` as above, settings per action, test keys, errors with fixed words, the saved copy of the contract and its check, `docs/api/`.
- **Acceptance**: each address has a test for a right, a wrong and a repeated request; an unknown action is refused; a session that started without a user can't
  change its user after login; a quiet record of a customer asked through `/v1` is cleared as through `/evaluate`; a batch that failed halfway can be sent again; a test key leaves nothing in real data; a changed contract fails the check; must not: a reason or an error repeats what was sent.
- **You check**: ask the three fixed answers with a test key.
- **Labels**: `type:feature`, `area:engine`

### 4. A person can judge a case and lift a block
- **What**: verdict with a reason, "lift this block", and a list of who looked, on the case page. In the engine: after a lift, the session's evidence from before it is dropped.
- **Acceptance**: after a lift, whatever the reason of the block was, the session's next question is judged normally and the device is no longer strict because of it; the AI's recommendation stays as it was;
  must not: a lift without an open admin login, or a second one for the same block.
- **You check**: get a session blocked, lift it, go on. In Firefox too.
- **Labels**: `type:feature`, `area:auditor`, `area:engine`

### 5. Data has an end, and a user can be deleted
- **What**: the hourly job, deleting a user, signed models, one read per question, no user IDs in the engine's logs.
- **Acceptance**: rows older than their time are gone after the job; after a deletion a search in Postgres, Redis and the logs finds no trace of the user; a model
  that was changed in the database is not opened, and its user is asked for proof; decisions stay the same; must not: a deletion ends a block.
- **You check**: use a user, delete it, search for its name.
- **Labels**: `type:feature`, `area:engine`

### 6. Protect an action with a few lines
- **What**: `sdk/browser`, `sdk/server`, the quickstart and a small example page. After a BLOCK the server code goes on asking when the user does something, unlike the client in M1's guide, which stops until the next login and so
  would never notice a lift. **Build order**: collecting, the no-answer rules and the quickstart first; the route
  that passes behaviour on last, because only that waits for D-080.
- **Acceptance**: no character leaves the page from any kind of field; with Sentinel slow or stopped each rule is followed within 1 second; the example shows all three
  answers; a fresh session protects an action with only the quickstart; must not: an error counts as allow.
- **You check**: follow the quickstart yourself and note where you got stuck. That is the first real result for SC-006.
- **Labels**: `type:feature`, `area:sdk`

### 7. Type a sentence instead
- **What**: sentences and their check in the engine, the box in `sdk/browser`, and the app's own proof as the other way.
- **Acceptance**: a whole sentence is enough for a harmless action; a wrong, half or pasted one isn't; the characters are stored nowhere; must not: it counts for money, payout
  method or email, makes a device known, answers a later challenge, or teaches Sentinel anything.
- **You check**: type it, then paste it.
- **Labels**: `type:feature`, `area:sdk`

## What changes in the architecture docs
`docs/architecture/system-design.md` (sections 1, 3, 4, 5, 6), `specs/000-system/spec.md` (when FR-019 and FR-033 are due), the engine's `api.md`, `storage.md`,
`data-flow.md`, `threat-model.md` and `sentinel_middleware.md` (replaced by the quickstart), and the dashboard's README. Each in the PR that makes it wrong.

## Risks
- **M1 isn't merged.** This plan describes it as it stands in its PRs. Issue 42 (honest mouse movements) still changes what blocks; if that touches a line here, issue 2 corrects it.
- **A stranger who floods the login page can use up an app's new sessions.** Then nobody of that app starts one, and its logins follow the rule for "no answer": the app's own
  proof (D-034), so the owner gets in with a code. The app's own limit on login tries comes first.
- **The ready-made code stops waiting after half a second, the engine may take longer**: a request waits up to 1 second for the one before it in its session, and up to 2 for Postgres. An answer
  that comes too late is still recorded. The code asks again with the same question number and gets that answer, or follows the rule.
- **Issues 2 and 3 are large**, and everything waits for them.
- **More challenges at first**: the page now sends press numbers, so typing looks a little different from what `v2.1` saw. M3 measures it.
- **A new check for `sdk/` on GitHub** runs, but only the developer can make it required (branch settings).

## Assumptions (agent)
- Limits per app start at 300 behaviour requests, 50 questions and 20 new sessions per second, each a setting. The first number covers 250 sessions at one request a second
  through `/v1`. The old formats send keys and mouse apart, so there it covers 150.
- An answer counts for 5 minutes (system design). The same question gets the same answer for just as long; M1 keeps it for 60 seconds.
- **What the app's own proof covers** stays as M1 built it: every CHALLENGE of that session for 5 minutes (D-066). The system spec assumes less, one code for exactly the changes shown
  together (Assumptions, D-043), and leaves the details to M2b. `/v1` carries which question a proof answers, so that M2b can be stricter without a new contract.
- The app marks an answer as used, in the same step that does the action (system design). Sentinel can't do that for it.

## Complexity Tracking
None.
