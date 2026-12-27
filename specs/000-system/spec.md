# System Specification: Sentinel

**Milestone**: M0 Foundation (issue 7); covers M1 to M5 | **Base commit**: `7eb07b4` | **Created**: 2026-12-27
**Status**: approved by the developer, 2026-12-27 (PR 12), with D-043 added after it
**Input**: decisions D-001 to D-030, the [remaster plan](../../docs/remaster-plan.md), the
[case study](../../docs/case-study-draftkings-2022.md), and the
[earlier planning](../../docs/history/v2-planning/README.md) ([what changed from it](changes-from-v2.md))

This file says **what** Sentinel must do and **why**. How it is built is in the
[system design](../../docs/architecture/system-design.md). It describes the goal, not what works now: nothing here is a
result. Each milestone gets its own, more detailed spec.

## Summary (one page)

**The problem.** A stolen password looks exactly like a correct one. In November 2022, attackers logged in to
DraftKings accounts with passwords leaked elsewhere, added their own payout method and withdrew the balance.

**The product.** Sentinel is a service that any web app can connect to. It watches *how* a session behaves: typing
rhythm and mouse movement, never what someone types. The one exception is a sentence Sentinel itself asks them to type
(D-042). When a user tries something sensitive, the app asks Sentinel, which answers:

| Answer | The app then |
|---|---|
| **Allow** | goes on |
| **Challenge** | asks for one more proof (a "step-up") before going on |
| **Block** | refuses, and the session ends |

**Who it is for**

| Person | Wants |
|---|---|
| The connecting app's developer | To protect an action quickly, without becoming a security expert |
| The end user of that app | Not to be bothered, not to be robbed, and to keep what they type private |
| The analyst | To see why something was flagged, and to put a mistake right |
| The platform admin (you) | To add apps and keep the platform safe |

**What it promises**
1. Any app can connect, and no app sees another app's data.
2. At most 5% of genuine users are challenged and 0.5% blocked (D-027).
3. A person has the last word: software can end a session, only a person can lift a ban early.
4. Every claim is a measured number, with its failures beside it.

**What it does not promise.** It does not prove who someone is, stop passwords leaking, or replace an app's own login.
A patient human thief is the hardest case, and the weakest numbers are expected there.

**How it arrives**

| Milestone | Brings | Stories |
|---|---|---|
| M1 | Its own spec and plan decide its content (remaster plan, M1) | - |
| M2a, the platform | Sentinel as a product, and a second small app to prove it | US1, US6, US8 |
| M2b, the payouts app | The first real customer, and session recording | US7 |
| M3 | The first honest numbers, on the rebuilt DraftKings attack | US5 |
| M4 | Better detection, each step kept only if the numbers improve | US2, US3, US4 |
| M5 | Hosting, load test, drills | US9 |

Bots, thieves and genuine users (US2 to US4) are *served* from M2b, *measured* in M3 and *improved* in M4. M2a and M2b are the
two halves of M2 (Q10, D-041).

**Your answers**: the ten choices only you could make are in [open-questions.md](open-questions.md), marked **(Q1)** to
**(Q10)** here. What is still yours to overturn is under Assumptions.

## User Scenarios

### US1: A developer connects their app (P1, M2a)
Why: without this there is no product. Shown by: someone who did not build Sentinel follows only the docs.
1. **Given** a new account, **when** the developer follows the quickstart, **then** their first action is protected and
   they see its decision, without help.
2. **Given** a connected app, **when** it asks about an action, **then** it gets allow, challenge or block, the reasons
   in a form a program can read, and a reference it can quote later.
3. **Given** a list of the app's sensitive actions, **when** the developer sets how strict each one is and what happens
   when Sentinel can't answer, **then** both apply to that app only.
4. **Given** a test key, **when** the developer asks for a fixed answer, **then** they get it, so they can build and test
   their challenge and block screens without acting like a bot.
5. **Given** the same question sent twice because of a network error, **then** the answer is the same and counts once.
6. **Given** a revoked key, **then** it stops working within a minute, while the app's new key already works.
7. **Must not**: one app sees, changes or influences another app's users, sessions, decisions or settings, or slows it down by
   sending too much.

### US2: Bots with stolen passwords are stopped at login (P1, served M2b, measured M3 and M4)
Why: this is how the 2022 attack began. Shown by: attack phase A in M3, B and C in M4.
1. **Given** an automated login with a *correct* password, **when** the app asks, **then** it is challenged or blocked
   before the login completes, at the measured rate.
2. **Given** a login that is challenged or blocked, **then** the visitor can't tell whether the password was right, or
   whether the account exists.
3. **Given** many failed logins over many accounts, **then** the analyst sees one campaign, not hundreds of events. (M4)
4. **Given** behaviour data that is missing or can't be real, **then** an action that moves money is never simply allowed.

### US3: A thief inside an account can't empty it (P1, served M2b, measured M3)
Why: this is where the money left. Shown by: attack phase D.
1. **Given** a session unlike the account's owner, **when** it adds a payout method, changes the email or withdraws,
   **then** it must pass a step-up first.
2. **Given** a step-up before money moves, or before a payout method or the account email changes, **then** passing it
   needs something the password alone does not give (Q8, D-043). Several such changes made together need it once.
3. **Given** a decision for one action, **then** it works once, and never for another action, amount or destination.
4. **Given** a blocked session, **then** the session ends, and the account's sensitive actions need the app's own second
   proof until the ban ends (Q3). The owner can still use the account with that proof.
5. **Given** an account without a second proof, **then** it can look, but not move money or change where money goes.

### US4: A genuine user is left alone (P1, measured M3, improved M4)
Why: a check that bothers customers gets switched off. Shown by: consenting people using the payouts app normally.
1. **Given** a genuine user, **then** the limits of D-027 hold, counted as in Q5.
2. **Given** a first visit, a new device, a pasted password or a password manager, **then** that alone does not block.
   A new device asks for the app's second proof once, the first device too; after that it is known (M1, D-056, D-066).
3. **Given** someone who can't do a typing challenge (an injury, assistive technology, a phone), **then** another way to
   prove themselves is offered (Q2).
4. **Given** a wrong block, **then** it ends by itself, and an analyst can end it sooner.

### US5: The numbers can be trusted (P1, M3)
Why: version 2.1 has no measured results (P-001). Shown by: running the same measurement twice.
1. **Given** the same recordings, **when** they are measured twice, **then** the numbers are identical.
2. **Given** `v2.1`, `v2.1` with the security fixes, and an improved version, **then** all are measured on the same
   recordings (D-024).
3. **Given** a stopped cash-out, **then** the report says whether Sentinel stopped it or one of the app's own rules.
4. **Given** any published number, **then** it shows the version, the recordings, how many people and sessions, and
   what was missed.
5. **Given** a change to detection that makes the numbers worse, **then** it does not merge unless the developer accepts it.

### US6: An analyst reviews with help, not on autopilot (P2, M2a)
Why: a decision nobody can explain can't be defended. Shown by: a hand-labelled set of cases.
1. **Given** a flagged decision, **then** the analyst sees the evidence, a plain explanation and the policies it rests on.
2. **Given** the explanation names a policy that does not exist, **then** it is thrown away and the case is marked for a person.
3. **Given** text that came from a browser, **then** nothing written in it can change an outcome.
4. **Given** the review is down, **then** decisions go on, no flagged one is lost, and they are reviewed later.
5. **Must not**: software lifts a ban early, or uses a verdict to change a model without a person's release.

### US7: Sellers get the right money (P2, M2b)
Why: protecting an app that loses money by itself proves nothing. Shown by: scripted payments with repeats and failures.
1. **Given** a sale, **then** the seller's balance and the fee are recorded and the entries add up to zero.
2. **Given** the same payment message twice, late or out of order, **then** money moves once.
3. **Given** two withdrawals at once for more than the balance, **then** at most the balance leaves.
4. **Given** a new payout method, **then** withdrawals to it wait for the cooling-off period.
5. **Given** a large withdrawal, **then** it waits for a member of staff who is not the account's owner.
6. **Given** the payment provider is down, **then** the user sees a clear failure and nothing is left half-done.

### US8: What people type stays private (P2, M2a, so before anyone is recorded)
Why: the way someone types can identify them. Shown by: reading everything sent and stored for a test session.
1. **Given** any field of the app, **then** the characters typed are never sent to Sentinel or stored; only timing and the
   kind of key (letter, digit, delete...). In a password field the kind is left out too.
2. **Given** Sentinel's own challenge sentence, **then** the characters that match it may be sent, because Sentinel wrote
   them (D-042). They are checked and never stored. Anything else typed there is sent only as "wrong".
3. **Given** the end of the keeping time, **then** the data is gone (Q6).
4. **Given** a request to delete a user, **then** their behaviour data and profile are gone and the app is told.
5. **Given** a volunteer, **then** nothing is recorded before they agree, and they can withdraw later. What is made from
   their recording, such as a replay attack, is as private as the recording.

### US9: The platform itself is run safely (P3, M5)
Why: a security product must survive its own bad day. Shown by: drills.
1. **Given** a known serious vulnerability or a committed secret, **then** the change can't merge.
2. **Given** one stolen internal login, **then** it opens that service's data only.
3. **Given** a full change of keys, or a restore from backup, **then** it follows a written runbook that was tried.
4. **Given** one user action, **then** it can be followed through every service by one identifier.

### Edge Cases
| Case | What must happen |
|---|---|
| Nothing was typed (paste, password manager, script blocked) | Decide on what is left; the action's strictness counts. Never "clean" |
| Behaviour arrives late, twice or out of order | Late is used if it can be; twice counts once; gaps are visible in the decision |
| Before login nobody knows the user | The session starts without a user; the app names the account when it asks |
| Two people share a computer, or one person has two | A device is evidence, never proof, and never refused by itself |
| Sentinel is slow or down | The app follows that action's rule (Q4), and tells Sentinel afterwards what it did |
| A ban arrives while a withdrawal is under way | A withdrawal already sent is not pulled back; a waiting one is held |
| A ban is lifted while a withdrawal was held for it | The withdrawal goes back to its normal rules |
| A genuine user changes network or browser half-way | Evidence, not a verdict |
| A user is deleted while a review is open | The case stays with its verdict, without the behaviour data |
| Touch screens | No typing or mouse model: remaining evidence, and the app's own second proof |

## Requirements

**By** is the milestone at whose end the finished platform must meet the requirement. It is a date for the goal. It says
nothing about how the parts behave before that. What M1 changes is in M1's own spec.

**Connecting: by M2a**
- **FR-001** An admin can add an app and give it keys; keys can be replaced without downtime, and revoked.
- **FR-002** Which app is asking is known from its key alone, never from what a request claims.
- **FR-003** An app sets, per action: how strict, and what happens when Sentinel can't answer.
- **FR-004** Only the app's server can start a session, name the user and ask for a decision. The browser only reports behaviour.
- **FR-005** An answer holds the decision, reasons, a reference, and whether evidence was missing. It covers one action
  with its details, once, for a short time. Reasons go to the app's server only.
- **FR-006** The same question asked again gets the same answer, counted once.
- **FR-007** The app can report what happened next (login failed, step-up passed, fraud confirmed), and what it decided while
  Sentinel couldn't answer.
- **FR-008** The connection rules are published and versioned; a change that would break an app is caught before release.
- **FR-009** The developer gets a quickstart, a test mode with fixed answers, and a list of errors with what to do.
- **FR-032** Each app and each session may only send so much; one app at its limit does not slow another.
- **FR-033** An admin manages apps, keys and settings on a screen.

**Deciding**
- **FR-010** (M4) Sentinel judges two separate things: *is this a human?*, from the first session, and *is this the owner?*,
  only once it knows the owner well enough.
- **FR-011** (M4) One signal alone may block only if it shows the behaviour data can't be genuine. All other signals add up.
  Lost or late data is not such a signal.
- **FR-012** (M2a) A challenge can be met with Sentinel's typing challenge or the app's own second proof (Q2). The typing
  challenge shows that someone types *now*, not *who*. So before money moves, and before a payout method or the account
  email changes, only the app's own proof counts (D-043).
- **FR-034** (M4) Where Sentinel knows the owner well, the typing challenge can also vouch for them, if the numbers allow it.
- **FR-013** (M2a) Every decision records its evidence, reasons, and the versions of engine, models and settings.
- **FR-014** (M4) Sentinel learns a user's behaviour only from verified sessions, and can go back to an earlier version.
- **FR-015** (M2a) Every ban has a reason and an end. Only a person lifts one early, and that is recorded.

**Reviewing: by M2a**
- **FR-016** Fixed rules decide the outcome of a review. The AI explains and recommends; it decides nothing.
- **FR-017** Every flagged decision is reviewed, later if necessary. A person's verdicts are kept as labelled examples.
- **FR-018** The AI gets no typed text, network address, name or email.
- **FR-019** An analyst sees only the apps they are assigned to; every look and verdict is recorded (Q7).

**Payouts app: by M2b**
- **FR-020** It connects exactly as any other app does, with no private shortcut.
- **FR-021** Sentinel is asked at login, adding or changing a payout method, the verification deposit, withdrawal, a
  change of email, and setting up or replacing the second proof.
- **FR-022** Balances follow from balanced entries and never go below zero; repeats have no second effect.
- **FR-023** It has its own protections (cooling-off, staff review) that work without Sentinel.
- **FR-035** Every account has a second proof: a one-time code from an authenticator app (Q8). It is asked only when
  Sentinel or the no-answer rule says so. Setting it up later or replacing it starts the cooling-off period and sends a
  message to the owner.
- **FR-024** It uses no real money, company name, branding or look. Bots attack only our own apps.

**Measuring**
- **FR-025** (M2b) Consented sessions and attack runs are recorded once, and can be replayed into any version, `v2.1`
  included. While recording, decisions are saved but not enforced (Q9), so that every recording runs to its end.
- **FR-026** (M4) The attack `dk-2022` covers phases A to D of the case study: A and D in M3, B and C in M4.
- **FR-036** (M3) Public typing and mouse data is a second benchmark, comparable with published research, if its licence allows.
- **FR-037** (M4) Some kinds of bot are kept out of all tuning and used only for the final measurement.
- **FR-038** (M1) The review of flagged sessions is measured on `v2.1` before it is reworked (D-024): accuracy, cost, speed.
- **FR-027** (M3) Results state phase, level, version, counts and what was missed. Each signal is also measured switched off.

**Privacy and running it**
- **FR-028** (M2a) Typed characters are never sent or stored, except as US8.2 says; data expires; a user can be deleted.
- **FR-029** (M2a) Each service reaches only its own data.
- **FR-030** (M5) No change with a known serious vulnerability or a secret merges.
- **FR-031** (M5) The system can move to another host by changing settings, not code.
- **FR-039** (M5) A written plan says how to grow beyond 250 sessions at once.

### Definitions
| Term | Meaning | Source |
|---|---|---|
| Attack levels | **L0** constant timing, **L1** random timing, **L2** timing tuned to human averages, **L3** human-like mouse paths and hidden automation, **L4** replay of a real person's recording, **L5** a different real person | Case study; D-024 |
| Outside the ladder | Behaviour data made up without a browser: tested on its own in M4, not a level | Agent assumption |
| Caught | Challenged or blocked before the protected action completes; the two are reported apart | v2 DEF-002 |
| Wrongly challenged or blocked | A genuine session with at least one challenge, or one block | Q5 |
| By M2a, M2b | The two halves of M2 | Q10 |
| Balance protected | What never left, out of what was at risk; what the app's own rules stopped is counted apart | Case study; US5 |
| Decision time | From the moment Sentinel gets the question to its answer | v2 DEF-006 |

## Success Criteria
Targets, not results. None is measured yet.

| ID | Target | Measured in |
|---|---|---|
| **SC-001** | A developer new to Sentinel protects a first action in 15 minutes or less, using only the docs | M2a |
| **SC-002** | A second app connects with no change to Sentinel; every attempt to reach the other app's data is refused | M2a |
| **SC-003** | Genuine users: at most 5% challenged, 0.5% blocked (D-027, counted as in Q5) | M3, M4 |
| **SC-004** | For `v2.1`, fixed and improved: caught per phase, wrongly stopped, balance protected, time until stopped, all on the same recordings | M3, M4 |
| **SC-005** | The improved version catches more than `v2.1` while stopping no more genuine users | M4 |
| **SC-006** | 95% of decisions within 100 ms and 99% within 250 ms, with 250 sessions at once | M3 on the laptop, M5 hosted |
| **SC-007** | Review stopped for an hour: 0 flagged decisions lost | M2a |
| **SC-008** | The review agrees with a person's label in at least 90% of cases; 0 outcomes changed by text from a browser; the cost per review is reported | M2a |
| **SC-009** | 0 typed characters in anything sent or stored, apart from the matching ones of Sentinel's own sentence, which are not stored; a deletion done within 24 hours | M2a |
| **SC-010** | After scripted repeats, crashes and simultaneous withdrawals: 0 unexplained cents, 0 negative balances | M2b |
| **SC-011** | All keys changed with 0 failed requests; a backup restored and checked | M5 |

How much must be *caught* gets no target before M3 has a baseline: a number now would be a guess.

## Assumptions
**Approving this spec also confirms** these earlier decisions that D-014 and D-019 asked to re-confirm: login inside our
own apps, no separate identity service (D-019); the engine decides, AI recommends, only people lift bans; the app's
server starts every session; a fixed-rule review with an AI explainer; models trained offline and versioned; one database
schema and login per service; 250 sessions at once as the load target.

Agent assumptions, to overturn if wrong:
- One code covers exactly the changes shown together and sent as one batch, not everything done in the next few minutes.
  Each change is still decided and used once (US3.2, D-043). The M2b spec works out the details.
- An account without the second proof can look, but not move money or change where it goes. Setting the proof up later or
  replacing it starts the cooling-off period and sends the owner a message (US3.5, FR-035).
- What is made from a volunteer's recording is as private as the recording (US8.5).
- Apps share nothing with each other, not even anonymous bot patterns: D-016 keeps each app's data apart.
- A ban stops one session for an hour (D-065; it was 5 minutes for the whole account). Whether a review can make it 1 or 24 hours longer is open (D-086). M3's numbers may
  change this.
- Cooling-off is 24 hours. The amount that needs staff review is set in M2b.
- Review and decision targets (SC-006, SC-008) come from the earlier planning and may change once measured.
- Recorded people are few and know the developer. Every result says so.

## Out of Scope
- Malware on the user's device, dishonest staff of a connected app, and the password leak itself.
- Native mobile apps, and typing or mouse models for touch.
- Real money, real cards, identity checks, legal certification.
- Billing, self-service sign-up of apps, a public service with guaranteed uptime. An admin adds apps by hand.
- Sharing signals between apps.
