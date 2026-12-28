# Implementation Plan: M2a The platform

**Status**: the developer gave a go-ahead for further milestones on 2026-12-27 ("little decisions can stay open but bigger decisions where a change in my mind would
redo a big chunk of work then you can stop there"). On 2026-12-28 they answered two of its questions, D-080 and D-083. **The plan as a whole is not approved.**
**Differs from what the developer approved and still needs their word**: D-081, D-085 and D-086, see below. Every other decision here is Proposed.
**Branch**: `43-m2a-plan` | **Base commit**: `22d3574` | **Date**: 2026-12-27, corrected on 2026-12-28 to M1 as it was built
**Spec**: `spec.md` | **Trace brief**: `research.md`

## What the developer has and hasn't confirmed
| | |
|---|---|
| **Confirmed** | The system design and the system spec (PR 12). M2 in two halves (D-041). The second demo app and published packages may wait (passed on by the coordinator, 2026-12-27) |
| **Answered on 2026-12-28** | **D-080**: behaviour goes through the app's own server. **D-083**: the typing challenge, the admin screens and each app's own analysts are built in M2a and don't wait; the second demo app and published packages do. New: a page "How to connect" with a console, and a landing page (issues 60 and 61). They asked for all of M2a to be built without stopping, and review it at the end |
| **Go-ahead without having seen it** | As the agent reads their words above: building what is cheap to change later, so issues 2 to 5, and issue 6 up to its last part. They build on D-082, which is big, but is what the confirmed system design says |
| **Open, theirs alone** | **D-081**: answers while Postgres is down. **D-085**: how a change of apps, keys and settings travels: the command and the screens call database functions, instead of a second, closed port of the engine. **D-086**: how a block is lifted, and that nobody makes one longer. **After a block, who needs a new proof**: the whole account, or the same device ([question](research.md#question-us3)) |

**The five departures.** "Approved" is the system design (D-083: the system spec). D-080 is Accepted and D-083 is decided; the other three are Proposed.
| | What it changes | Which issue it shapes | If the developer decides the other way |
|---|---|---|---|
| **D-080, Accepted** | Behaviour goes through the app's server. The design had: from the browser, with a short-lived token | The end of 6, and 7. In 3 only who may call one address | In 3 nothing is thrown away: the batch and what happens to it stay. Added: the token in the answer to "start session", a second way in for that address, the app's list of web addresses. The public door with its limits and attack tests is an issue of its own. In 6 the route would be thrown away |
| **D-081** | No answers while Postgres is down. Approved: up to an hour from Redis | In 2 (keys) and 3 (settings): how long the engine trusts its copy | Small in both: one function changes, so that the copy lies in Redis and counts for an hour, and two tests. The big part, records that wait in Redis, is an extra issue after 5 |
| **D-083, decided** | Only the second app and packages come later. The agent wanted the admin screen and each app's own analysts to wait too: declined | 7 to 11 are built. In 2 the dashboard sees all apps; 9 makes that rule narrower | - |
| **D-085** | The admin runs a command on the server. Approved: the dashboard asks the engine on a second, closed port, and the engine checks the admin's login | 2 (apps, keys, limits), 3 (settings) | Small, because every change is a database function and the command only calls it. A screen calls the same ones. Added: the screen, the check of the admin's login, and the closed port if it is still wanted. Thrown away: the thin command |
| **D-086** | A database function lifts a block, and the dashboard writes verdicts itself. Approved: the dashboard asks the engine or the auditor, which check the analyst's signed login. Nobody starts a block by hand or makes one longer. Approved: analysts may do both, and the auditor's fixed rules add 1 or 24 hours | 4. In 2 only that a block marked as lifted doesn't count | In 2 nothing. In 4 the function and the dashboard's call to it are replaced by an address of the engine; the page, the table of verdicts and what a lift does to the session stay. Longer blocks are added, nothing is undone |

**So all issues can be built now.** D-081, D-085 and D-086 shape small parts of them.
Two smaller differences from the design: old data is deleted every hour, not every day (D-089), and a revoked key's copy isn't removed at once but trusted for at most 60 seconds, as the spec asks.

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
| **What it costs** | The app's server carries about one small request per second and open page. Every app must add one route | Postgres down means every app uses its no-answer rules. Each answer waits for one write; M3 measures how long | Every statement has to name its app first, so several more per request (FR-003). Issue 2 measures what that costs |
| **Changing it later** | B adds tokens, a list of allowed web addresses, limits and attack tests for a public door, and a public address when hosting | The record path, its failure tests, and what apps were told about outages. Since M1 also copies of blocks and known devices in Redis, because every question reads both from Postgres. And the copies of keys and settings, from 60 seconds to an hour | Every table, every query, and moving the data |
| **Depends on it** | Issue 6, only the part that passes behaviour on, and issue 7. Issue 3 builds A's form of one address | No issue waits. Issues 2 and 3 build A's form of the copies. With B, an extra issue after 5 | Issues 2 to 5 |
| **Can be built without it** | Issues 1 to 5, and the rest of issue 6 | All | Issue 1 |

The developer took D-080 as recommended (2026-12-28). D-081 differs from the approved system design, so it needs their word even though nothing waits for it. So do D-085 and D-086 below, see the top.

### (a) Small, with the default I took
| # | Choice | Default, and why | Rejected |
|---|---|---|---|
| D-083 | What waits until after the first public version | Second demo app and published packages, nothing else (the developer's words) | The agent's proposal: also the admin screen and each app's own analysts. Declined on 2026-12-28 |
| D-083 | The typing challenge | Built after issue 6, as issue 7 (the developer, 2026-12-28) | First: then the parts M2b needs come later. Cutting it |
| D-084 | How fixed the contract is | Version 1 may still change until the first app that isn't ours uses it. A check compares it with a saved copy, so it never changes by accident | Freezing it now, before the payouts app has tried it |
| D-085 | Adding apps, keys and settings | **Differs from the design.** One command, run by the admin on the server as the database's owner. It only calls database functions that do one thing each and write down when, so that a screen can use the same ones later. The engine can't make its own keys. An app's settings are one file in the app's folder; the command loads it, and the server code reads the same file for its no-answer rules | A second closed port on the engine, as in the design |
| D-085 | The three strictness levels | The limits the code has already, from which on a risk asks for proof: 0.40, 0.50 and 0.60. Normal is today's behaviour, which uses all three. **They no longer say when to block**: since M1 no risk alone blocks (D-066), so a level changes how soon an app's users are asked, never who is blocked. The table under FR-005 has every case. M4 sets them by numbers | New numbers nobody has measured |
| D-086 | How a person lifts a block | A database function that looks up the analyst's open login itself, does one thing and writes down who, when and why. **Differs from the design** (dashboard calls the engine) with the same limit: whoever controls the dashboard's server can act as a logged-in analyst. **After a lift, what the session did before it no longer counts**: its strikes, its mouse score, and the 24 strict hours of the device. M1 keeps them, so an ignored block would come back at the next question. The session's own proof stays ended (M1 ends it with the block), so on a device that isn't known its user types one new code | A second port on the engine and signed logins between the two; only ignoring the block (see left); ending the session (the person would have to log in again, although the block was wrong) |
| D-086 | Who starts a block by hand, or makes one longer | **Differs from the design.** Nobody. M1's blocks last 1 hour and the device stays strict for 24; the design's step "auditor lengthens a ban" is dropped until numbers ask for it | The auditor's fixed rules: they would act on what the AI recommends |
| D-087 | How models are stored | As now, plus a signature made with a key only the engine has, checked before a model is opened. A wrong signature is a damaged model as in M1: it asks for proof, and is replaced only after one (D-068). **So a lost key costs every user a proof and what was learned.** M4 replaces the models anyway | A new storage format now (M1's plan expected one here): built twice |
| D-088 | How a key is sent | A number for the press, its kind, and two times. The kinds: letter, digit, space, punctuation, delete, enter, other. Password fields: no kind. **This changes what the engine sees**: a capital letter now pairs, and password fields count. The PR says so for M3 | The key itself; leaving password fields out, as the old demo did, since at login there is little else |
| D-089 | Deleting a user | Models, devices and live data go at once. Records, their blocks and reviews stay for their 90 days with a random name instead of the user, and without address, place, device and browser; the texts of the AI's review steps go. Models that M1 set aside go too. Blocks stay until they end, at most an hour, then lose the name. The strict hours after them aren't needed: with its devices gone, the user is asked for proof everywhere | Deleting the records too: a thief could wipe the trace |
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

**The contract**, all with the app's key. Rows 1 to 4 are as built in issue 52; what differs from the first plan and why is in D-094. Every field: [`docs/api/`](../../docs/api/README.md).
| Address | Carries | Builds on |
|---|---|---|
| `POST /v1/sessions` | The device; the user, if known | M1's `POST /sessions` |
| `POST /v1/sessions/{id}/behaviour` | One numbered batch: key presses and mouse points. The app's key is option A of D-080; B adds a token for the browser | `/stream/*` |
| `POST /v1/decisions` | Session, user, role, action, details, question number, number of the last batch; device, address and browser as the app's server sees them | `/evaluate` |
| `POST /v1/outcomes` | Login worked or failed, proof passed or failed, fraud confirmed, what was done without an answer; the record it is about | M1's proof address |
| `POST /v1/sessions/{session}/sentence` | What was typed. The sentence itself comes with the challenge (issue 7; planned as `GET` and `POST /v1/challenges/{id}`, see D-109) | - |
| `DELETE /v1/users/{id}` | - | - |

**What `/v1` has to bring along since M1 and M1b**, found in the trace:
- **The role, and when the session started.** Without the role `customer` and an age of the session, every quiet record is reviewed (D-072). The app says the role; the engine notes the start
  itself, instead of believing the app.
- **Action names** in the settings file have the form that the auditor reads: letters, digits, spaces, `_` and `-`, at most 60. An app's own details are added to the auditor's list (D-070).
- **The name of the login is fixed.** A code clears whatever an app sends as `Login` (D-074), so an app that gives another action that name takes it out of the review. `/v1` fixes at least this name
  and refuses an unknown one; the app's server names the action, never the page.
- **One batch holds keys and mouse, the engine counts them apart.** Both halves are saved in one step under the session's lock. Else a batch that is sent again after an error is refused as old,
  although one half was lost.
- **A session without a user** counts as never started in M1. When a login works, the engine binds the user, checks whether the device is strict (M1 does that only at the start) and counts the
  session towards the user's 20. Until then only the app's limit holds, because nobody's 20 apply.
- **Passing the typed sentence is not M1's proof.** That one makes the device known and answers every CHALLENGE for 5 minutes; the sentence may do neither.

An answer: allow, challenge or block; reasons as fixed words; reference; missing evidence; until when it counts (5 minutes); which proofs count. An error: a fixed
word, one sentence, and a link into the list of errors. It never repeats the input.

| Requirement | Change | Today |
|---|---|---|
| FR-001, FR-002 | Tables for apps and keys (only a hash, live or test, revoked when). The engine can only read them, and trusts its copy for 60 seconds. When Postgres is away for longer, the answer is 503, never "yes" (option A of D-081) | One key from the environment, read once at the start |
| FR-003 | A column `app` on every table of the engine, and on `auditor.review_queue`, `auditor.reviews` and `auditor.agent_traces`, which holds what the model got. `auditor.documents` has none: the policies are Sentinel's own. The trigger copies the app from the record to the queue, the auditor from there to its two tables. **In Postgres**, each login needs a rule, or it sees nothing: the engine sees and writes only rows of the app it has set, and none when it has set none; the auditor and the dashboard see all apps, because one auditor reviews for all and there is one admin (issue 9 narrows the dashboard's rule for analysts). In their code the app comes from the record, never from outside. The tables for apps and keys need a rule of their own, because the engine looks a key up before it knows the app: it may read all their rows and change none. They hold only hashes of keys. **Setting the app**: `engine/persistence/database.py:50-67` saves every statement on its own, so each one becomes a small transaction that sets the app first and forgets it at the end. A kept connection then never carries it into another request. It is one place in the code, but more work per statement. Redis names start with the app, and those made of user and device keep the user apart, so that issue 5 finds them. The auditor's two limits (5 blocks and 5 other records a minute) count per app and user | No table or name knows an app |
| FR-004 | Counts per app beside M1's per session and user; new sessions per app and second | Per session and per user. New sessions: no limit, at most 20 at once for each user |
| FR-005, FR-017 | The settings file, stored with a number that goes into each record's columns. The record's own format stays. A level moves the limit for a challenge only, see the table below | One set of limits, 0.40 to 0.60 (`engine/core/orchestrator.py:62-69`, `:505-513`) |
| FR-006, FR-007 | The user is bound to the session once, when a login works. Until then nothing is learned | Bound at the start |
| FR-008 to FR-010, FR-019 | `/v1` translates into the old forms. A press number stands in for the key's name, and `Backspace` for a deletion | Names of keys |
| FR-011 to FR-013 | `sdk/browser` (collects and sends) and `sdk/server` (session, question, time limit of half a second, no-answer rule, one route that passes behaviour on) | The old demo's code |
| FR-014 | `DELETE /v1/users/{id}` and the hourly job (D-089). A block's row points to its record (`db/migrations/0008_blocks.sql:5`), so it is kept as long, 90 days, and deleted just before it, in the same transaction. The job covers what M1 added: blocks, proven devices, the last place, the models set aside, and the old columns of `user_context`. User IDs leave the engine's log lines | Nothing is deleted because of its age |
| FR-015 | A signature over each model (D-087); one read per question, learning included | A checksum beside the model. One read to judge, one more of each model to learn |
| FR-016 | Table for verdicts and looks; the function that lifts a block; both on the case page. In the engine: the evidence from before a lift is dropped | Read-only pages; the evidence stays in the session |
| FR-018 | The engine picks a sentence of 60 to 80 characters, so one sample of typing (50 presses) fits. It checks that all of it was typed, one character after the other. Planned with the existing typing score too, not built: D-107 | Checked in the page only |

**The three levels**: from which risk on a question becomes a challenge.
| The session | Strict | Normal, as today | Relaxed |
|---|---|---|---|
| Ordinary | 0.40 | 0.50 | 0.60 on a known device, else 0.50 |
| Just challenged, not yet calm again, and not trusted | 0.40 | 0.40 | 0.40 |
| Trusted, on a known device, also when it was just challenged (`engine/core/orchestrator.py:480`, `:511`) | 0.40 | 0.60 | 0.60 |

A level changes nothing else: missing evidence, an unknown device and a strict device ask for proof on every level, and what blocks doesn't look at the risk at all (D-073), so no level blocks more or fewer people.

**What each part may do in Postgres** stays as in D-029, with three additions: the engine reads apps, keys and settings; the dashboard adds verdicts and looks;
the dashboard may call the one function that lifts a block.

## Test Approach
| Scenario | Test | Why it fails today |
|---|---|---|
| US1.1, 1.6 | Two keys under steady use, then one revoked; the clock moved by 60 seconds | One key |
| US1.4, 1.7, SC-001 | Two apps, the same user name; every address and every table with an app tried from the other app, `agent_traces` too. Once more with our own filter switched off, and once with no app set. The auditor still reviews and the dashboard still shows both | Shared names |
| US1.5 | One app at each of its limits, new sessions too; the other's waiting time compared | No limit per app |
| US1.2, 1.3, US3.2 to 3.4 | One test per address, error and kind of test answer; the contract compared with its saved copy | No `/v1` |
| US2 | The server code against a Sentinel that is slow, stopped, or answers nonsense, for each rule | No such code |
| US4.1, SC-004 | Typing in every kind of field; everything sent, logged and stored is searched | The page sends the key |
| US4.2 to 4.4, SC-005 | Rows with old dates, a record with a block among them; a user with a model, devices, a session, a block and a case, deleted | Nothing is deleted |
| US5 | A block for each reason (strikes, robot mouse, forbidden action) lifted by an admin, then the next question; a lift by a logged-out session, and twice | Pages only read |
| US6 | Sentence right, wrong, half, pasted; then a withdrawal is asked for | No challenge in the engine |
| US3.1, SC-006 | A fresh agent session gets only the quickstart. Reported as an agent's result, never as a person's | No quickstart |
| SC-007 | `engine/tests/test_same_decisions.py`, before and after each engine issue | It passes; it must keep passing |

## Issues (one PR each)
| # | Issue | Serves | Needs | Waits for the developer? | Size |
|---|---|---|---|---|---|
| 1 | **Spec, plan and decisions of M2a on `main`** (#43) | - | M1 and M1b's built parts | no | S |
| 2 | **Every app has its own keys and data** (#44) | FR-001 to 004, SC-001, SC-002 | 1, all of M1 | no: D-082 follows the confirmed design. D-081, D-083, D-085 and D-086 shape small parts, see the top | L |
| 3 | **One written contract for apps** | FR-005 to 010, 017, 019, SC-007 | 2 | no: D-080, D-081 and D-085 shape small parts, see the top | L |
| 4 | **A person can judge a case and lift a block** | FR-016, SC-008 | 2 | no, but D-086 differs from the design: the way a lift travels would be built again, see the top | M |
| 5 | **Data has an end, and a user can be deleted** | FR-014, 015, SC-005 | 3 | no | M |
| 6 | **Protect an action with a few lines** (#56) | FR-011 to 013, SC-003, SC-004, SC-006 | 3 | no: D-080 is answered | L |
| 7 | **Type a sentence instead of a code** (#57) | FR-018 | 6 | no: D-080 and D-083 are answered | M |
| 8 | **Admin screens for apps, keys and settings** (#58) | FR-020 | 4 | no, but D-085 is open: the calls would be replaced, not the screens | M |
| 9 | **Each app's own analysts** (#59) | FR-021, SC-009 | 8 | no | M |
| 10 | **How to connect, and a console to try the API** (#60) | FR-022 | 6, 8 | no | M |
| 11 | **A landing page for Sentinel** (#61) | FR-023, SC-010 | 10 | no. Putting it online needs their yes | M |

Issue 3 is #52, 4 is #54. Issues 7 to 11 came with the developer's answers of 2026-12-28.

Issues 4 and 3 can run side by side (dashboard and engine), and so can 5 and 6 (engine and `sdk/`). Two that add a table agree on the number of their file first.
Issue 2 touches `auditor/api/agents/reviews.py`, so it doesn't run beside the small issue that teaches the auditor the engine's new signs. Issue 4 now changes the engine a
little, in the code that asks for blocks; it and 3 agree on who goes first there.

**The way to M2b is 1, 2, 3, 6.** The developer wants all of M2a built before the payouts app. Issues 4 and 5 must be done before anyone can visit Sentinel.

### 1. Spec, plan and decisions of M2a on `main` (#43)
- **What**: the spec, plan and decisions of M2a, corrected where M1 and M1b turned out differently from their plans.
- **Acceptance**: the plan says exactly what the developer has and hasn't confirmed; D-080, D-081 and D-083 stay open and are written as open; the system design and
  system spec are not changed where a decision is open; checks are green; must not: an open decision is written down as accepted.
- **You check**: read the decisions D-080 to D-090 and answer the big ones.
- **Labels**: `type:docs`, `area:method`

### 2. Every app has its own keys and data (#44)
- **What**: apps, keys and limits per app, the number of sessions an app may start among them (M1 left that open, D-064); the app on every row and in every Redis name; the
  second check in Postgres; the database functions for apps and keys, and the admin's command that calls them. M1's one key becomes the first app's, so one command still starts everything. The engine also learns to ignore a block that is
  marked as lifted.
- **Acceptance**: two apps with the same user name share nothing, also with our own filter switched off; a new key works before the old one is revoked; a
  revoked one stops within 60 seconds; a block marked as lifted no longer counts; an app at its limit doesn't slow the other; the number of sessions an app starts is limited; the old formats answer as before; must not: a readable key in the database or a log.
- **You check**: add an app, ask with its key, revoke it, ask again.
- **Labels**: `type:feature`, `area:engine`

### 3. One written contract for apps
- **What**: `/v1` as above, settings per action with the three levels, test keys, errors with fixed words, the saved copy of the contract and its check, `docs/api/`.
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
- **Acceptance**: rows older than their time are gone after the job, records with a block too; after a deletion a search in Postgres, Redis and the logs finds no trace of the user; a model
  that was changed in the database is not opened, and its user is asked for proof; decisions stay the same; must not: a deletion ends a block.
- **You check**: use a user, delete it, search for its name.
- **Labels**: `type:feature`, `area:engine`

### 6. Protect an action with a few lines
- **What**: `sdk/browser`, `sdk/server`, the quickstart and a small example page. After a BLOCK the server code goes on asking when the user does something, unlike the client in M1's guide, which stops until the next login and so
  would never notice a lift. The route on the app's server that
  passes behaviour on belongs to it (D-080).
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

### 8. Admin screens for apps, keys and settings (#58)
- **What**: screens in the dashboard to add an app, give, add and revoke keys, and set limits and each action's settings. They call the database functions of the admin's command.
- **Acceptance**: a new key is shown once; a revoked one stops within 60 seconds; every change says who and when; wrong settings are refused with a reason and change nothing; must not: a change without an
  open admin login, a readable key in the database, a log or a later page, or a form another website can send in the admin's name.
- **You check**: add an app, copy its key, ask once with it, revoke it, ask again.

### 9. Each app's own analysts (#59)
- **What**: the admin invites an analyst and assigns apps; the analyst sees and judges only the cases of those apps. The rule in Postgres that shows the dashboard all apps gets narrower.
- **Acceptance**: nothing of another app is seen, also with our own filter switched off; taking an app or the login away works at the next click; every look, verdict and lift carries the person's name;
  must not: an analyst opens an admin screen, changes their own apps, or signs up without an invitation. No email is sent.
- **You check**: invite a second person, give them one of two apps, log in as them.

### 10. How to connect, and a console to try the API (#60)
- **What**: a page made from the quickstart and `docs/api/`, so that the two can't differ, and a console that sends a question to `/v1` with a test key.
- **Acceptance**: allow, challenge and block in the console; each example works as it stands; an error shows what to do; must not: the console accepts a live key, keeps a key after the page is closed, puts
  one in an address or a log, or leaves anything in real data.
- **You check**: follow the page from the first step to an answer in the console.

### 11. A landing page for Sentinel (#61)
- **What**: a public first page: what Sentinel is, how it decides, what was measured, and the way to 10 and the login. Its look is the proposal for the later redesign (D-054).
- **Acceptance**: every number has its source and commit; it says what isn't solved yet; it works on a phone, with a keyboard and without animations; it opens without a login and reads nothing from the
  database; must not: a claim without a measured result, a made-up customer or quote, a sign-up form (the admin adds apps by hand), or a private address. It runs only on the developer's computer.
- **You check**: open it on the laptop and the phone. That it belongs to M2a is the coordinator's placement, for the developer to confirm.

## What changes in the architecture docs
`docs/architecture/system-design.md` (sections 1, 3, 4, 5, 6), `specs/000-system/spec.md` (nothing changes there: FR-019 and FR-033 stay due by M2a), the engine's `api.md`, `storage.md`,
`data-flow.md`, `threat-model.md` and `sentinel_middleware.md` (replaced by the quickstart), and the dashboard's README. Each in the PR that makes it wrong.

## Risks
- **M1 isn't merged.** This plan describes it as it stands in its PRs. Issue 42 (honest mouse movements) is in it: two signs together no longer block.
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
