# Implementation Plan: M1 Security fixes

**Status**: approved by the developer, 2026-12-27
**Branch**: `m1-security-fixes` | **Base commit**: `f0b568c` | **Date**: 2026-12-27
**Spec**: `spec.md` | **Trace brief**: `research.md`

## Summary
The app's backend, not the browser, becomes the only caller. A session belongs to one user and one device. A block belongs to that session,
and a device is remembered only after the app's own proof. The engine learns only from proven sessions. When it can't be sure, it asks for
more proof. The auditor recommends and changes nobody's access.

## Technical Context
**Language**: Python (engine, auditor), TypeScript (dashboard) | **Storage**: Postgres and Redis, as today; no new service or library
**Testing**: pytest with the local stack; the attack tests, before and after each fix
**Constraints**: the formats of `/stream/*`, `/evaluate` and the audit record stay (D-008); 16 GB of memory; no hosted service; `v2.1` stays

## Constitution Check
| Article | Before | After | Note |
|---|---|---|---|
| I, II. Spec first, from evidence | pass | pass | assumptions are listed below |
| III. Trace before plan | pass | pass | 58 citations checked |
| IV. No claim without a number | pass | pass | SC-001 to SC-007; results saved per fix |
| V. Every change to detection | pass | pass | issues 2, 3, 5 and 6 change what is judged and say so for M3 |
| VI. Privacy | pass | pass | the tests use the one typing recording that is already public (D-061); new ones stay out (D-036) |
| VII. Test first | pass | pass | the attack tests exist and fail today |
| VIII. Simplicity | pass | pass | nothing new to run; one new table for blocks, one for review results |
| IX, X. Developer accepts, bot writes | pass | pass | |

## Design
```mermaid
flowchart LR
    B[Browser] --> A[App's backend]
    A -- "app key: start session, events, questions, proof" --> E[Engine]
    E -- "live state" --> R[(Redis)]
    E -- "record and block, saved together" --> P[(Postgres)]
    P -- "blocked actions first" --> U[Auditor]
    U -- "recommendation only" --> P
    P --> D[Dashboard: a person looks]
```

| Requirement | Change |
|---|---|
| FR-001 | A key in the `Authorization` header for everything but `/health`. The CORS rule goes: browsers don't call the engine |
| FR-002 | New `POST /sessions`: the app names the user and device, the engine gives the session ID. Another user or device in it: refused |
| FR-004 | The answer is kept for 60 seconds with its `eval_id` and the question. Same question: same answer. Another question: refused |
| FR-003, FR-005 | Table `engine.blocks`: one session, a reason, an end after 1 hour. A block in the last 24 hours, or strikes, count for the same user and device in a new session. No account ban |
| FR-006 | Clicks without movement, mouse jumps and impossible travel each lead to a CHALLENGE at most. A CHALLENGE for missing proof adds no strike |
| FR-007 | No device ID = unknown device. A bad typing score with few samples can't be scaled down to an ALLOW, only to a CHALLENGE |
| FR-008 | New `POST /sessions/{id}/proof`: the app says that the user passed its own second proof. Only that saves a device, the first one too. The wider limits apply only on a known device |
| FR-009, FR-011 | Learning needs an ALLOW in a proven session: proof in it, or a known device without bad signs. Both models learn from the same samples, each once |
| FR-010 | No estimate yet = still starting. The last 50 key presses go on into the next batch, so batch size doesn't matter |
| FR-012, FR-015 | Limits on every text, list, number and the whole request; no control characters. The engine's clock for everything but the time between two events of a batch. Only complete key presses count |
| FR-013 | The record is saved before the answer, together with the block |
| FR-014 | Limits are counted first, per session and per user. A blocked session gets one recorded answer per 10 seconds, the rest are refused |
| FR-016 | The debug output goes; keys become categories on arrival, before anything is stored |
| FR-017 | "Could not read" is an error of its own: CHALLENGE. If the record can't be saved: error 503, and the app applies its own rule (D-034) |
| FR-018 | Ordinary functions, which run beside each other, and one short lock per session in Redis |
| FR-019, FR-020 | The auditor loses its ban code. Only "BLOCK" and "ALLOW" are read; anything else waits for a person. Blocks first, limits delay and never drop, one result per record, 3 tries |
| FR-021 | The case page shows any value as text and has an error page. Role checked without a header; 12 hours for every login |
| FR-022 | The last place is saved under its own key. The network-type sign is removed |

**What it costs genuine users**: on a new device, the first one included, they pass the app's own proof once. The payouts app will use the
code from an authenticator app (D-039). How often people get challenged is measured in M3.

## What each hole gets
| Hole | Issue | Closed or harder |
|---|---|---|
| P-010, PRIV-12 no authentication, old answers | 4 | Closed |
| P-012 invented events, new session clears the record | 4, 5 | New session: closed. Invented events: harder, only through a logged-in app session |
| PRIV-17 skipped batches | 5 | Closed |
| PRIV-8 owner locked out | 5 | Closed |
| P-013 keyboard and label clicks | 5 | Closed for blocks; the extra check can still come |
| PRIV-18 mouse jumps, PRIV-26 no limit when blocked | 5 | Closed |
| PRIV-20 + PRIV-35 the takeover | 6 | Closed for an unknown device. A thief on the owner's own computer: harder |
| PRIV-24, stranger training | 6 | Closed for unproven sessions |
| PRIV-4 no identity model, PRIV-2 last place | 6 | Closed |
| PRIV-1 stuck at 50, P-037 batch sizes | 2 | Closed |
| PRIV-6 typed text, PRIV-21, 22, 23, 25, 27, 28 bad input | 3 | Closed; very good fake typing stays possible |
| PRIV-30 huge records | 3, 7 | Closed |
| PRIV-3, PRIV-7, ML-1, ML-9 failures and races | 8 | Closed |
| P-011, PRIV-11, 19, 31, 32, A-2, PRIV-29 the review | 7 | Closed. Talking the AI into a bad *recommendation*: M1b |
| PRIV-15, 16, 33, 34 dashboard | 7 | Closed, but PRIV-16 (strangers use up the login limit) is only made harder |

**What came out differently**: PRIV-22, P-013 and PRIV-29 are harder, not closed. The result for each hole: "After the fixes" in `attacks/security/RESULT.md`.

All of them were run and are real, some weaker than they sounded: `attacks/security/RESULT.md`. PRIV-2 is only partly shown.

## Test Approach
The attack tests move to `attacks/security/`, with their output from before the fixes. Each failing one is listed in
`expected-failures.txt`; the fix removes the line, so a test can't pass or fail unnoticed. They then use an app key and started sessions, and every such change is listed in the PR.
| Scenario | Test | Why it fails today |
|---|---|---|
| US1 | PRIV-8, P-013, PRIV-26 tests | ban on the user ID |
| US2 | takeover on 10 accounts, PRIV-24, PRIV-4, real recording | trust from empty questions |
| US3 | P-010, P-012, `eval_id` tests | nobody is asked for a key |
| US4 | PRIV-1 tests, small batches | no estimate at sample 50 |
| US5, US6 | PRIV-6, 20 to 28 tests | no limits, debug output |
| US7 | PRIV-3, PRIV-7 tests, two requests at once | failed reads look empty |
| US8 | PRIV-29, 31, 32, A-2, dashboard tests | the AI's answer acts |

`engine/tests/test_same_decisions.py` compares every decision with `v2.1`. Issue 2 replaces it with a list of the sessions that are meant to
change, and why.

## Issues (one PR each)
| # | Issue | Serves | Needs |
|---|---|---|---|
| 1 (#18) | **Spec, plan and the attack study on `main`** | SC-007 | - |
| 2 (#19) | **Learning never gets stuck** | FR-010, SC-004 | 1 |
| 3 (#20) | **Bad input is refused, typed text stays private** | FR-012, 015, 016, SC-006 | 2 |
| 4 (#21) | **Only known apps ask, and each session has one owner** | FR-001, 002, 004 | 3 |
| 5 (#22) | **A block stops the attacker, not the owner** | FR-003, 005, 006, 013, 014 | 4 |
| 6 (#23) | **A stranger does not become the owner** | FR-007 to 009, 011, 022, SC-002, SC-003 | 5 |
| 7 (#24) | **The AI recommends, fixed rules decide** (auditor and dashboard) | FR-019 to 021 | 1 |
| 8 (#25) | **A part that is down is not a way in** | FR-017, 018, SC-005 | 6 |
| 9 (#42) | **Honest movements are not taken for a robot** (added 2026-12-28, for the developer to confirm) | FR-023, SC-003 | 8 |

FR-023 and SC-001 belong to every issue. Every fix adds its result after the fix, its commit and its PR to `RESULT.md`. Issues 2 to 6 and 8 change the same engine files, so they run one after the other. Issue 7 runs beside
them. Until issue 5 is merged, the engine's own 5-minute ban stays.

### 1. Spec, plan and the attack study on `main`
- **What**: the local branch `m1-security-fixes` (spec, plan, decisions). The skills and rules follow D-053 (open holes may be named), and
  texts held back under D-026 return, without working passwords or private details. **The whole attack study goes to `attacks/security/`
  (D-061)**: every script, helper, setup step, seeder, note, result file, the recording kit and both videos, with
  - `README.md`: what was tested and why, the setup from nothing to a running copy, every script with its command, how to add one, the limits;
  - `RESULT.md`: every hole with what was done, expected and found, the control, the commit, how bad, the result file, and its fix (empty for
    now); also what was not real and what was not tested.
- **Acceptance**: a person with only the repo can set up the copy and repeat every attack; the results match the saved
  ones; every file of the study is in the repo or listed in `README.md` with the reason it is not; checks are green; must not: a secret, a home
  folder or a new recording of a person is in the diff.
- **You check**: follow the `README.md` and run two attacks yourself.
- **Labels**: `type:docs`, `area:method`

### 2. Learning never gets stuck
- **What**: PRIV-1 in its own commit, so M3 can measure `v2.1` with only this fix; then the same samples for any batch size.
- **Acceptance**: 5 of 5 users pass 50 samples; a stuck model from before works again; must not: a decision outside the listed ones changes.
- **You check**: the test for small batches, before and after.
- **Labels**: `type:fix`, `area:engine`

### 3. Bad input is refused, typed text stays private
- **What**: limits, no control characters, the engine's clock, complete key presses, no typed text in logs or storage.
- **Acceptance**: every bad request gets 422 or 413 within a second and stores nothing; the normal one beside it works; must not: the typed
  sentence is found in a log, Redis or Postgres.
- **You check**: type a sentence, then search the logs for it.
- **Labels**: `type:fix`, `area:engine`

### 4. Only known apps ask, and each session has one owner
- **What**: app key, `POST /sessions`, answers bound to their question, CORS rule gone.
- **Acceptance**: without a key 401 and nothing stored; another user or device in a session 403; another question with an old `eval_id` 409;
  must not: the key is in a log or in the repo.
- **You check**: ask with and without the key.
- **Labels**: `type:fix`, `area:engine`

### 5. A block stops the attacker, not the owner
- **What**: blocks per session in Postgres, saved with the record; strict for that device for 24 hours; one sign never blocks a keyboard user;
  limits first.
- **Acceptance**: the owner is allowed while the other session is blocked; a keyboard user is never blocked for clicks; a new session on the
  same device keeps the record; every answer has exactly one record; must not: any ban on a user ID remains.
- **You check**: the lockout from the video. The owner keeps access.
- **Labels**: `type:fix`, `area:engine`

### 6. A stranger does not become the owner
- **What**: device known only after the app's proof, no trust from missing information, learning only in proven sessions, the identity model works,
  the last place is saved.
- **Acceptance**: 0 of 10 strangers allowed; the owner in the recording allowed; the identity model exists after normal use; must not: a stranger's
  samples reach the owner's models.
- **You check**: the takeover from the video, and your own recording.
- **Labels**: `type:fix`, `area:engine`

### 7. The AI recommends, fixed rules decide
- **What**: the auditor's ban and email code goes; results in `auditor.reviews`; blocks first, nothing dropped; the dashboard shows "waits for a
  person", opens every record, checks the role properly; Next.js updated.
- **Acceptance**: no AI answer changes a block; an unreadable one waits for a person; a block behind 100 harmless records is reviewed first; must not:
  the auditor can still write to Redis.
- **You check**: a case with an unreadable answer in the dashboard, in Firefox too.
- **Labels**: `type:fix`, `area:auditor`

### 8. A part that is down is not a way in
- **What**: failed reads are errors, requests run beside each other, one lock per session.
- **Acceptance**: Redis stopped: CHALLENGE, never ALLOW; Postgres stopped: 503; others answered within 1 second while one waits; two requests at once
  lose nothing; must not: a stopped part gives an ALLOW.
- **You check**: stop Redis, ask, start it again.
- **Labels**: `type:fix`, `area:engine`

### 9. Honest movements are not taken for a robot
**Added 2026-12-28, for the developer to confirm.** The coordinator created issue 42 after the review of PR 40 (P-078). The rest of M1 doesn't need it.
- **What**: clicks without movement together with a jump of the cursor ask for proof; a line within 3 pixels of level or upright (the edge of the screen) is not judged as a robot's.
  Added after the review: a loop that ends on its first pixel, as a corner of the screen makes, isn't either.
- **Acceptance**: neither case ends in a BLOCK; after one code the owner goes on; the robots of the fixed sessions and of the attack study still never get an ALLOW from an unknown
  device; every changed decision is listed; must not: a new way for a stranger to get an ALLOW.
- **You check**: push the mouse along the edge of the screen, then ask: no BLOCK.
- **Labels**: `type:fix`, `area:engine`

## Risks
- **More challenges for real people** until M3 has numbers. Each PR lists what it changes.
- **Six engine issues in a row** take longer than parallel ones, but they share the same files.
- **Handlers side by side (8) open races**: the lock comes in the same issue, before them.

## Assumptions (agent)
- A block lasts 1 hour and the device stays strict for 24 hours: the auditor's two lengths today.
- One app key in M1, from the environment. Keys per app come in M2a.
- `pickle` in our own database stays until M2a, which redesigns model storage: only the engine's login can write there.
- An app without a second proof gets CHALLENGE on new devices. The system spec already says that such an account can only look.

## Complexity Tracking
None.
