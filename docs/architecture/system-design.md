# System design: Sentinel

**Status**: approved by the developer, 2026-12-27 (PR 12), with D-043 added after it, corrected to what M1 built (issue 43), to the typed sentence as built (issue 57, D-107 to D-109, proposed) and to D-080: behaviour goes through the app's own server (the developer, 2026-12-28) | **Date**: 2026-12-27
**What and why**: the [system spec](../../specs/000-system/spec.md). **The developer's answers**:
[questions](../../specs/000-system/open-questions.md), marked (Q1) to (Q10) here.

This is the goal for M1 to M5, not a description of what runs now. What runs now is described in the engine's and the
auditor's own docs ([list](../architecture-docs.md)). Each milestone's plan fills in the details. All numbers are targets.

## Summary (one page)

A connected app has two halves, and so does the connection. The **browser** only reports behaviour. The app's **server**
starts the session, names the user, passes the behaviour on, asks for the decision and acts on it. The browser never talks to Sentinel, and nothing it says about *who it is* counts.

```mermaid
flowchart TB
  page["<b>Browser</b>, not trusted<br/>app's page + browser SDK"]
  back["<b>Connected app's server</b><br/>server SDK, its own database"]

  subgraph sentinel["Sentinel"]
    engine["<b>Engine</b><br/>sessions, behaviour, decisions, bans"]
    redis[("Redis<br/>live state")]
    pg[("Postgres<br/>records, profiles, cases")]
    auditor["<b>Auditor</b><br/>fixed rules decide, AI explains"]
    dash["<b>Dashboard</b>"]
  end

  llm["AI provider<br/>outside, optional"]
  person["Analyst / admin"]
  evalbox["Measurement, offline<br/>recordings, attacks, replay"]

  page -->|"1 page, actions<br/>3 behaviour"| back
  back ==>|"2 start session<br/>3 behaviour, passed on<br/>4 may this user do this?"| engine
  engine ==>|"5 allow, challenge, block"| back
  engine --- redis
  engine -->|"6 record"| pg
  pg -->|"7 flagged cases"| auditor
  auditor -->|"8 summary"| llm
  auditor -->|"9 lengthen a ban"| engine
  person --> dash
  dash -->|"verdict"| auditor
  dash -->|"lift a ban"| engine
  dash -.->|"console: test keys only"| engine
  engine -.->|"with consent"| evalbox
```

Step 3 carries timing and mouse movement, never what someone types. One exception: characters that match Sentinel's own
challenge sentence (D-042, section 2).

Not drawn: the dashboard also reads decisions and cases from Postgres, and a better model goes from the measurement into
Postgres once it is released.

**Three speeds, kept apart**

| Path | Steps | Speed | Rule |
|---|---|---|---|
| Decision | 4, 5 | 95% within 100 ms | Reads what is ready in Redis. No AI, no learning. Postgres only for a key or profile not loaded yet, with a short time limit. *Since M1, blocks and known devices are read there for every question (D-065, D-066); whether they get a copy in Redis waits for D-081* |
| Behaviour | 3 | About once a second | Never answers with a decision |
| Review | 6 to 9 | Seconds to hours | May be late, may not lose anything |

**Five ideas carry the design**
1. The app's server vouches for the user; the browser never does.
2. "Is this a human?" and "is this the owner?" are two questions with two models.
3. Code decides, AI explains, only a person lifts a ban early.
4. If Sentinel can't answer, the app already knows what to do (Q4).
5. Few moving parts: three services, Postgres and Redis (D-038).

## 1. The parts, and when they come

M2a (the platform) and M2b (the payouts app) are the two halves of M2 (Q10, D-041).

| Part | Does | Lives in | Arrives |
|---|---|---|---|
| **Engine** | Sessions, behaviour, decisions, typing challenge, bans | `engine/` | Exists; M1 (own spec), M2a contract, limits, challenge, mailbox; M2b recorder; M4 detection |
| **Auditor** | Reviews flagged decisions, recommends, passes verdicts on | `auditor/api/` | Exists; its AI reworked in M1b (D-070), measured old against new in issue 28 (D-024) |
| **Dashboard** | Cases, verdicts, lifting bans, apps, keys and settings; how to connect, with a console; the landing page at `/welcome` (D-083, D-150) | `auditor/dashboard/` | Exists; M0 local login, M2a the rest |
| **Browser SDK** | Collects timing, sends it to the app's server, shows the typing challenge | `sdk/browser/` | M2a |
| **Server SDK** | Starts sessions, passes behaviour on, asks, applies the rule when there is no answer. TypeScript first | `sdk/server/` | M2a |
| **Payouts app** | The first customer: sales in, withdrawals out, its own second proof | `demo/payouts/` | M2b, replaces `legacy/` |
| **Second app** | One page with one action, to prove any app can connect | `demo/second-app/` | After the first public version (the developer, D-083) |
| **Attack bots** | Levels L0 to L5 | `attacks/` | L0 exists; L1, L2 and L5 in M3, L3 and L4 in M4 |
| **Measurement** | Recordings, replay, reports, checks on every detection change | `eval/` | `eval/auditor/`: tool for the auditor's review, M1b. Recording M2b; replay and baseline M3 |
| **Postgres, Redis** | See section 4 | `compose.yaml`, `db/` | M0 (D-017, D-018, D-029) |
| **Hosting, tracing, alerts** | See section 7 | - | M5 |

**What happens to the code that exists** (D-008): the engine's web layer, feature code, mouse physics and storage are
improved; its decision logic and learning are reworked; so is the auditor's review. The dashboard is improved.

**Inside the engine** (modules of one service, not services): *sessions* · *behaviour* (batches to features) ·
*signals* · *decision* (one score, limits per action) · *challenge* · *bans* · *recorder*. If the speed tests in M3 or M5 show
that behaviour slows decisions down, that module is the one to split off first.

## 2. How a decision is made

A stranger with the right password tries to withdraw:

```mermaid
sequenceDiagram
  autonumber
  participant B as Browser + SDK
  participant A as App's server + SDK
  participant E as Engine
  participant R as Auditor

  B->>A: opens the login page
  A->>E: start session (app key)
  E-->>A: the session, which stays on the app's server
  A-->>B: page + a cookie that scripts can't read
  loop about once a second
    B->>A: timing batch
    A->>E: the batch, with session, number and user (app key)
  end
  B->>A: withdraw 500 to account X
  A->>E: decide (user, withdraw, 500, X)
  E-->>A: CHALLENGE + reasons + reference
  A-->>B: one more proof, please
  alt typing challenge (not for money, payout method or email)
    B->>A: gets the sentence, types it
    A->>E: passes it on
  else the app's own proof
    B->>A: one-time code
    A->>E: step-up passed or failed
  end
  A->>E: decide again (new question, names the first)
  E-->>A: ALLOW, or BLOCK
  A->>A: uses the ALLOW once, for exactly this action
  E--)R: flagged decisions are reviewed later
```

| Rule | Why |
|---|---|
| The session starts before login, without a user. The app names the account when it asks | At login nobody knows yet who it is |
| At login the app asks **before** it shows whether the password was right | Otherwise a bot learns which passwords work |
| For an unknown account the app sends a one-way code of the typed name, marked "unknown", and shows the same screens | Otherwise a bot learns which accounts exist |
| One session may name several accounts until a login works. Then it belongs to that user; another user needs a new session | Trying many accounts is evidence |
| The app's server keeps the session's reference in its own login session, and never takes it from the browser | A "clean" session can't be borrowed |
| The last batch is sent together with the action; its number goes along in the question | The engine knows if behaviour is still missing |
| An ALLOW fits one session, user, action, amount and destination, for 5 minutes (assumption), **once**. The question carries the app's own number for the request (say, the withdrawal), and the app marks that number used in the same step that moves the money | Two withdrawals can't share one answer |
| "Decide again" is a new question that names the first one | The same question ID always returns the same answer (FR-006) |
| Reasons go to the app's server, never to the browser | They would teach an attacker |

**From signals to an answer** (the shape is fixed here; every signal and number is chosen by measurement in M3 and M4)

| Step | What | Comes |
|---|---|---|
| 1. Can this behaviour be real? | Timing no person can produce, copies of earlier sessions. The only signals that may block alone. A lost batch is missing evidence, not one of them | By M4 |
| 2. Is it a human? | Typing, mouse and page behaviour, one model for everyone, works from the first session | M4; until then the existing signals |
| 3. Is it the owner? | Compared with this user's own profile. Silent until it knows them | M4; until then the existing model |
| 4. Is it part of something bigger? | The same behaviour or failed logins over many accounts *of the same app* | M4 |
| 5. One score, then the limits of this action | Evidence on one scale; limits set to keep D-027 | M4; until then the existing weights |

**Learning.** The "human" model is trained offline, gets a version, and is released only if it does better on the same
recordings. A user's profile is built in the background from verified sessions only, and older versions are kept to go
back to. Neither happens during a decision.

**The typing challenge.**

| | M2a | M4 |
|---|---|---|
| Sentence | The engine picks one from a list | Random, and the place to click moves |
| Shows | Someone types this sentence now, one character after the other. Not who, and no judgement about bots | Also, for well-known owners, whether it is them (FR-034) |
| Counts for | One question about an action that the app marked, which goes on without Sentinel too. **Not for the login** (D-107, proposed; the approved design said "login and other actions"), and not before money moves or a payout method or the account email changes (D-043) | Decided by the numbers |

The browser sends a character only where it matches the sentence; anything else is sent as "wrong" (D-042). The engine
checks that the whole sentence was typed, and stores only its number and whether it was right: no characters, no timing. **Limit**: a bot that reads the page can send the
right characters too, and make up the timing. So this check proves a fresh answer, not a human. It changes nothing for later questions (D-108).

**The app's own proof.** Each app has its own. The app tells Sentinel which proofs a user has. If there is none, a
challenge before money moves means "hold".

## 3. Contracts between the parts

The contract for connecting apps is new in M2a and versioned (Q1, D-031). The v2.1 formats
(`engine/core/schemas/inputs.py:221`, `:232`, `:252`) stay, for replaying recordings. Names are fixed in the M2a plan.

| Contract | Who calls | Carries | Must never carry |
|---|---|---|---|
| Start session | App's server, app key | Device, and the user when they are logged in. Returns the session, which never reaches the browser | - |
| Send behaviour | App's server, app key; the batch comes from its page | Batch number, key presses (number, *kind* of key, down and up time), mouse points | Characters, user name, field contents. In password fields also the kind |
| Challenge | App's server, app key; for its page | The sentence comes with the decision; sends the time and matching character of each position | Any character that doesn't match |
| Decide | App's server, app key | Session, user ID and proofs they have, action, details, the app's request number, question ID | Name, email, card or bank numbers |
| Decision | Engine's answer | Allow, challenge or block; reasons; reference; "evidence missing"; challenge ID | - |
| Report outcome | App's server, app key | Login failed, step-up result, fraud confirmed, what was decided without Sentinel | - |
| Delete user | App's server, app key | User ID | - |
| Audit record | Engine to Postgres | The v2.1 format (D-008) plus app and versions | Typed text |
| Lengthen ban | Auditor to engine | Case, new end, reason. The engine refuses an earlier end | An analyst's name |
| Lift ban | Dashboard to engine | Ban, reason, and the analyst's own signed login, which the engine checks. *Built in issue 54 as a function in the database that looks up the open login; whether it stays so is D-086, open* | - |
| Verdict | Dashboard to auditor | Case, verdict, the analyst's signed login. *Built in issue 54: the dashboard writes it to its own table (D-086, open)* | - |
| Manage apps, keys, settings | Dashboard to engine | The change and the admin's signed login. *Built in issue 58 as functions in the database that look up the open login, for the screens and the command; whether it stays so is D-085, open* | A key in readable form, after the first time it is shown |

**Two doors.** The engine answers apps on one port, and no browser (D-080). Everything that changes bans, apps, keys or settings
uses a second port that is closed to the internet. Requests are limited per session and per app.

**User IDs** are the app's own IDs, unreadable to Sentinel. The same person in two apps is two users.

**Which app is asking** comes from the key, and every row and cache entry carries it. The database checks it a second
time, so one forgotten filter in code is not enough to mix two apps up. *Built in issue 44: [how](../../engine/docs/storage.md#two-apps-in-one-database). Copies of keys count for a minute, also during an outage (D-081).*

**Settings an app can change**, per action: strictness (three levels, not raw numbers), the rule when there is no answer,
and which extra proofs it accepts. Every decision records the version of the settings used.

**What the app's developer does** (SC-001): get a key → add the server code, which starts sessions and passes behaviour on → add the script to the page →
wrap one action → handle three answers. A test key returns the answer they ask for, so all three screens can be built
in a minute. The server SDK contains the time limit and the "no answer" rule, so they can't be forgotten. Without a
server SDK for their language, they use the documented web requests.

## 4. Storage

| Where | Holds | Who can reach it | Kept (Q6) |
|---|---|---|---|
| Redis | Live sessions and features, request counters, records waiting for Postgres | Engine | 30 minutes, before a login less when the app's part of the memory is full, blocked sessions first (D-133, D-155). Bans are in Postgres, saved with their record (D-057) |
| Redis, copies | App keys (only a hash) and settings | Engine | Refreshed every minute; used up to an hour if Postgres is down (both assumptions) |
| Postgres `engine` | Apps, keys (only a hash), settings, profiles, models, bans, audit records | Engine. Dashboard reads audit records | 90 days for records and unused profiles |
| Postgres `engine`, behaviour (M4) | Timing features per session, to find copies of earlier sessions and build profiles. No characters | Engine only | 30 days |
| Postgres `auditor` | Cases, verdicts, review steps, policies | Auditor. Dashboard reads | 90 days |
| Postgres `dashboard` | Analysts, their apps, open invitations (only a hash), what they looked at | Dashboard. It can't add a person or give an app itself: functions do, for an admin who is logged in | While they have access; what they did stays with its record. An invitation that nobody used: 90 days after its end (D-137) |
| Postgres mailbox (M2a) | Cases waiting for review | Engine adds, auditor takes | Until reviewed, at most 24 hours, and at most 300 of one user (D-122) |
| A separate database per app | The payouts app's users, entries, payout methods | That app only | The app's choice |
| Files outside git | Consented recordings | The developer's laptop, encrypted (assumption). One encrypted copy elsewhere may exist | Until the project ends, or withdrawal |

Tables change only through the files in `db/migrations/` (D-029). Data past its time is deleted by an hourly
job in the engine (D-089, D-121). Bank details never reach Sentinel: the app sends a reference that means nothing outside it.

**Revoking a key** removes its copy at once, and no copy is trusted for more than a minute while Postgres answers. During a
Postgres outage keys can't be revoked.

**No lost records** (M2a). The engine saves the decision's record in Redis together with the session, then answers. A
background step moves it to Postgres and, if flagged, puts the case in the mailbox in the same transaction. The auditor
removes a case only when the review is saved. Doing a step twice has no second effect. Limit: a crash of Redis itself can
lose about the last second.

## 5. Who trusts whom

| Border | Proof needed | Even then |
|---|---|---|
| Browser → app | The app's own login | The app checks the decision on its server, never in the page |
| Browser → engine | None: there is no way (D-080). The app's server passes behaviour on, and takes the session from its own cookie | It is only evidence. That it belongs to this session is the app's word, not that it is real. The page can't ask for a decision, or choose a session or a user |
| App → engine | App key, kept on the server | Reaches that app's data only |
| Service → service | Its own credential, on a network closed to the outside | Reaches only what section 4 lists |
| Auditor → AI provider | Provider key | Gets a structured summary: no address, name, email or free text. Its answer is text to show, not an instruction |
| Stranger → dashboard | None, for how to connect and its console (issue 60). To ask there: a test key | The dashboard's server sends only `POST /v1/decisions` with a `test_answer`, which the engine refuses from a real key. So nothing real can be asked or kept (D-141) |
| Analyst → dashboard | Login (D-019), role, assigned apps (Q7). *Built in issue 59: Postgres looks the login up for every query and shows only the apps of that person (D-124). Issue 67: the browser loads the dashboard's own files only, and runs only its scripts (D-129)* | Every look, verdict and lift is recorded |
| Agents and checks on GitHub | No key of any hosted service | Made-up data and bot recordings only |

**Who may change a ban**

| | Start | Make longer | Lift early |
|---|---|---|---|
| Engine | Yes, one session for an hour (D-065) | - | - |
| Auditor's fixed rules | - | Yes, 1 or 24 hours | No: the engine refuses |
| AI | - | - | - |
| Analyst | Yes. *Not built, D-086* | Yes. *Not built, D-086* | **Yes, only they can** (issue 54) |

A ban ends the session. Until it runs out, the account's sensitive actions need the app's own proof, and the device is a
reason to be stricter, never refused by itself (Q3). **Limit**: whoever controls the dashboard's server could lift bans
in the name of an analyst who is logged in.

## 6. How it fails

| What breaks | What the user notices | What Sentinel does |
|---|---|---|
| Engine slow or down | The action's rule: own proof, hold, or nothing (Q4) | The server SDK gives one request half a second and all of it 0.9 seconds (chosen, D-103), then applies the rule |
| Redis down | "One more proof" at every question, until Redis is back. At a new login: the action's rule | The engine answers "challenge", never "allow" (D-059). It can't save a proof either (503), so the next question is a "challenge" again; the app decides whether its own proof is enough meanwhile. A session that is already blocked stays blocked. New sessions and behaviour are refused until Redis is back (D-068) |
| Postgres down | Nothing for up to an hour | Decisions go on from Redis, with the copied keys and settings. An app not seen in that hour gets "can't decide". An owner whose profile isn't loaded counts as "not known yet", and the decision says evidence was missing. Records wait in Redis; when it is full: "can't decide" |
| Auditor down | Nothing | Cases wait in the mailbox. Bans are not lengthened, so they end after an hour (D-065) unless an analyst acts |
| One app or session sends too much | That app: its no-answer rule. Others: nothing | Refuses what is above the limit |
| AI provider down or no key | Nothing | The rules still decide; the explanation follows later or stays empty |
| Browser script blocked | More challenges | Decides on the remaining evidence; never "clean" (US2) |
| A new model is worse | - | Go back to the previous version by changing one setting |
| A key leaks | - | New key next to the old one, then revoke the old one |

## 7. Where it runs

| | Laptop and checks on GitHub (M0 to M4) | Hosted (M5) |
|---|---|---|
| How | `compose.yaml`, one command | The same containers, described as code |
| Postgres, Redis | Containers | Any host; only the address changes (D-017, D-018) |
| Open to the internet | Nothing | App pages, dashboard, and the engine's address for apps that run elsewhere. Not the auditor, Postgres or Redis |
| AI provider | Optional; a stand-in in tests | A real key |
| Size | At most 3 GB of memory for the M0 stack (M0 spec), 4 GB with both apps (assumption) | Free tier, 250 sessions at once |

At 250 sessions and one batch a second, the engine gets about 250 behaviour requests a second (calculated, not measured).
M3 measures it on the laptop, M5 on the host. More would come from more copies of the engine: it keeps nothing in its own memory that it can't load again.

One identifier follows an action through app, engine and auditor from M2a; M5 adds the screens and alerts. M5 also brings
the drills: changing every key, restoring a backup, and scanning for known vulnerabilities before a merge.

## 8. How it is measured

1. **Record once** (M2b): with consent, the engine's recorder saves what came in (behaviour and questions) and what it
   answered. An app in **recording mode** goes on whatever the answer is, and no ban starts (Q9). An admin sets the mode per
   app, for our own apps only, and every decision made in it says so. The app's own rules stay on: a withdrawal
   *request* is what Sentinel judges, so a waiting withdrawal is recorded in full.
2. **Replay** (M3): the same recording goes into each version, with a controlled clock and no network. A small
   translator turns it into the formats of `v2.1`. `v2.1` uses a key to pair a press with its release and to count
   deletions (`engine/core/processors/keyboard.py:109`, `:213`, as on `026b149`); the recording's press number and key kind give it both.
   In password fields there is no kind, so no deletions are counted there, for any version.
3. **Report** (M3): per phase, level and version, with counts and misses, into `eval/results/`. Public typing and mouse data is
   a second benchmark (FR-036).
4. **Check** (from M3): a detection change shows its numbers before and after. Levels L0 to L3 run on GitHub. Human
   recordings and L4, which is made from them, run on the laptop (Q6). So does any bot tuned on a volunteer's timing.

**Limits of this method, to be stated with every result**
- A recording can't react. It shows when a version *first* says challenge or block, not what the attacker would do next.
- In recording mode nobody is challenged, so how often genuine users *pass* a challenge needs its own short sessions.
- Cash-outs are counted twice: stopped by Sentinel, and stopped by the app's own rules. Only the first is Sentinel's result.
- Few volunteers: no claim about people in general, and too few sessions to show 0.5% (Q5).

## 9. The payouts app

An ordinary customer: its own database, its own login, its own key, nothing else (FR-020).
Next.js pages and a NestJS server, as before (D-014).

| Action | Default when Sentinel can't answer | The app's own rule |
|---|---|---|
| Log in | Own proof | Limit on tries |
| Set up or replace the second proof | Hold | 24 hours before the next withdrawal, message to the owner |
| Add or change payout method | Hold | 24 hours before the first withdrawal to it |
| Verification deposit | Hold | - |
| Withdraw | Hold | Staff review above an amount |
| Change email | Hold | Message to the old address |

**The second proof** (Q8) is a one-time code from an authenticator app, set up when the account is made. A code by email is not
enough: who reuses a password may have lost the mailbox too. Agent assumption: an account without one can look, but
not move money or change where it goes; a lost phone is handled by staff, and counts as replacing it.

When Sentinel asks for an extra check on a payout method or the account email, this code is the only one that counts, as
for a withdrawal (D-043). Several of these changes made together need it once. Agent assumption: "together" means shown
together and sent as one batch; each change is still decided and used once.

Money moves only as balanced entries in one transaction with the balance check; a repeated request finds the first
one's result. The payment provider is in test mode or mocked, and always mocked when bots run (D-014).

## 10. What stays out

| Out | Until |
|---|---|
| Separate gateway, message broker, model service, login service (D-038) | The M5 load test shows a need |
| Passkeys | After the one-time code (D-019, Q8) |
| Publishing the browser SDK as an npm package | The developer's yes (publishing); until then apps use it from this repo |
| Sharing between apps, billing, self-service sign-up, mobile apps | No plan |
| Server SDKs beyond TypeScript | Someone needs one |

The sources behind the older patterns (session tokens, repeat-safe requests, keeping AI away from decisions) are in the
[earlier planning](../history/v2-planning/docs/architecture/sources.md).
