# System Specification: Sentinel

**Milestone**: M0 Foundation (issue 7); covers M1 to M5 | **Base commit**: `7eb07b4` | **Created**: 2026-12-27
**Status**: Draft, waits for the developer's approval
**Input**: decisions D-001 to D-030, the [remaster plan](../../docs/remaster-plan.md), the
[case study](../../docs/case-study-draftkings-2022.md), and the
[earlier planning](../../docs/history/v2-planning/README.md) ([what changed from it](changes-from-v2.md))

This file says **what** Sentinel must do and **why**. How it is built is in the
[system design](../../docs/architecture/system-design.md). It describes the goal, not what works now: nothing here is a
result. Each milestone gets its own, more detailed spec.

## Summary (one page)

**The problem.** A stolen password looks exactly like a correct one. In November 2022, attackers logged in to
DraftKings accounts with passwords leaked elsewhere, added their own payout method and withdrew the balance.

**The product.** Sentinel is a service that any web app can connect to. It watches *how* a session behaves (typing
rhythm, mouse movement, never the text). When a user tries something sensitive, the app asks Sentinel, which answers:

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
| M1 | Security fixes in the engine; the review of flagged sessions rebuilt | US6 |
| M2 | Sentinel as a product, the payouts app, a second small app, session recording | US1, US7, US8 |
| M3 | The first honest numbers, on the rebuilt DraftKings attack | US5 |
| M4 | Better detection, each step kept only if the numbers improve | US2, US3, US4 |
| M5 | Hosting, load test, drills | US9 |

Bots, thieves and genuine users (US2 to US4) are *served* from M2, *measured* in M3 and *improved* in M4.

**Your part**: seven choices only you can make are in [open-questions.md](open-questions.md). This spec already uses the
recommended answers, marked **(Q1)** to **(Q7)**.

## User Scenarios

### US1: A developer connects their app (P1, M2)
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
6. **Given** a revoked key, **then** it stops working, while the app's new key already works.
7. **Must not**: one app sees, changes or influences another app's users, sessions, decisions or settings.

### US2: Bots with stolen passwords are stopped at login (P1, served M2, measured M3 and M4)
Why: this is how the 2022 attack began. Shown by: attack phase A in M3, B and C in M4.
1. **Given** an automated login with a *correct* password, **when** the app asks, **then** it is challenged or blocked
   before the login completes, at the measured rate.
2. **Given** a login that is challenged or blocked, **then** the visitor can't tell whether the password was right.
3. **Given** many failed logins over many accounts, **then** the analyst sees one campaign, not hundreds of events. (M4)
4. **Given** behaviour data that is missing or can't be real, **then** an action that moves money is never simply allowed.

### US3: A thief inside an account can't empty it (P1, served M2, measured M3)
Why: this is where the money left. Shown by: attack phase D.
1. **Given** a session unlike the account's owner, **when** it adds a payout method, changes the email or withdraws,
   **then** it must pass a step-up first.
2. **Given** a step-up, **then** passing it needs something the thief does not have from the password alone.
3. **Given** a decision for one action, **then** it can't be used for another action, amount or destination.
4. **Given** a blocked session, **then** the session ends, and the account's sensitive actions need the app's own second
   proof until the ban ends (Q3).
5. **Must not**: an attacker locks an owner out of their account by attacking it.

### US4: A genuine user is left alone (P1, measured M3, improved M4)
Why: a check that bothers customers gets switched off. Shown by: consenting people using the payouts app normally.
1. **Given** a genuine user, **then** the limits of D-027 hold, counted as in Q5.
2. **Given** a first visit, a new device, a pasted password or a password manager, **then** that alone does not block,
   and being new alone does not challenge.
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

### US6: An analyst reviews with help, not on autopilot (P2, M1)
Why: a decision nobody can explain can't be defended. Shown by: a hand-labelled set of cases.
1. **Given** a flagged decision, **then** the analyst sees the evidence, a plain explanation and the policies it rests on.
2. **Given** the explanation names a policy that does not exist, **then** it is thrown away and the case is marked for a person.
3. **Given** text that came from a browser, **then** nothing written in it can change an outcome.
4. **Given** the review is down, **then** decisions go on, no flagged one is lost, and they are reviewed later.
5. **Must not**: software lifts a ban early, or uses a verdict to change a model without a person's release.

### US7: Sellers get the right money (P2, M2)
Why: protecting an app that loses money by itself proves nothing. Shown by: scripted payments with repeats and failures.
1. **Given** a sale, **then** the seller's balance and the fee are recorded and the entries add up to zero.
2. **Given** the same payment message twice, late or out of order, **then** money moves once.
3. **Given** two withdrawals at once for more than the balance, **then** at most the balance leaves.
4. **Given** a new payout method, **then** withdrawals to it wait for the cooling-off period.
5. **Given** a large withdrawal, **then** it waits for a member of staff who is not the account's owner.

### US8: What people type stays private (P2, before anyone but the developer is recorded)
Why: the way someone types can identify them. Shown by: reading everything sent and stored for a test session.
1. **Given** any field, **then** the characters typed are never sent to Sentinel or stored; only timing and the kind of
   key (letter, digit, delete...).
2. **Given** the end of the keeping time, **then** the data is gone (Q6).
3. **Given** a request to delete a user, **then** their behaviour data and profile are gone and the app is told.
4. **Given** a volunteer, **then** nothing is recorded before they agree, and they can withdraw later.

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
| Two people share a computer, or one person has two | A device is evidence, never proof |
| Sentinel is slow or down | The app follows that action's rule (Q4), and the decision is marked as made without Sentinel |
| A ban arrives while a withdrawal is under way | A withdrawal already sent is not pulled back; a waiting one is held |
| A user is deleted while a review is open | The case stays with its verdict, without the behaviour data |
| Touch screens | No typing or mouse model: remaining evidence, and the app's own second proof |

## Requirements

**Connecting (M2)**
- **FR-001** An admin can add an app and give it keys; keys can be replaced without downtime, and revoked.
- **FR-002** Which app is asking is known from its key alone, never from what a request claims.
- **FR-003** An app sets, per action: how strict, and what happens when Sentinel can't answer.
- **FR-004** Only the app's server can start a session, name the user and ask for a decision. The browser only reports behaviour.
- **FR-005** An answer holds the decision, reasons, a reference, and whether evidence was missing. It covers one action
  with its details, for a short time. Reasons go to the app's server only.
- **FR-006** The same question asked again gets the same answer, counted once.
- **FR-007** The app can report what happened next (login failed, step-up passed, fraud confirmed).
- **FR-008** The connection rules are published and versioned; a change that would break an app is caught before release.
- **FR-009** The developer gets a quickstart, a test mode with fixed answers, and a list of errors with what to do.

**Deciding (M1 to M4)**
- **FR-010** Sentinel judges two separate things: *is this a human?*, from the first session, and *is this the owner?*,
  only once it knows the owner well enough.
- **FR-011** One signal alone may block only if it shows the behaviour data can't be genuine. All other signals add up.
- **FR-012** A challenge can be met with Sentinel's typing challenge or the app's own second proof (Q2). A typing
  challenge can vouch for the *owner* only when Sentinel already knows them.
- **FR-013** Every decision records its evidence, reasons, and the versions of engine, models and settings.
- **FR-014** Sentinel learns a user's behaviour only from verified sessions, and can go back to an earlier version.
- **FR-015** Every ban has a reason and an end. Only a person lifts one early, and that is recorded.

**Reviewing (M1)**
- **FR-016** Fixed rules decide the outcome of a review. The AI explains and recommends; it decides nothing.
- **FR-017** Every flagged decision is reviewed, later if necessary. A person's verdicts are kept as labelled examples.
- **FR-018** The AI gets no typed text, network address, name or email.
- **FR-019** An analyst sees only the apps they are assigned to; every look and verdict is recorded (Q7).

**Payouts app (M2)**
- **FR-020** It connects exactly as any other app does, with no private shortcut.
- **FR-021** Sentinel is asked at login, adding or changing a payout method, the verification deposit, withdrawal, and a
  change of email.
- **FR-022** Balances follow from balanced entries and never go below zero; repeats have no second effect.
- **FR-023** It has its own protections (cooling-off, staff review) that work without Sentinel.
- **FR-024** It uses no real money, company name, branding or look. Bots attack only our own apps.

**Measuring (M2 records, M3 on)**
- **FR-025** Consented sessions and attack runs are recorded once and can be replayed into any engine version, `v2.1` included.
- **FR-026** The attack `dk-2022` covers phases A to D of the case study.
- **FR-027** Results state phase, level, version, counts and what was missed. Each signal is also measured switched off.

**Privacy and running it (M2 to M5)**
- **FR-028** Typed characters are never sent or stored; data expires; a user can be deleted.
- **FR-029** Each service reaches only its own data.
- **FR-030** No change with a known serious vulnerability or a secret merges.
- **FR-031** The system can move to another host by changing settings, not code.

### Definitions
| Term | Meaning | Source |
|---|---|---|
| Attack levels | **L0** constant timing, **L1** random timing, **L2** timing tuned to human averages, **L3** human-like mouse paths and hidden automation, **L4** replay of a real person's recording, **L5** a different real person | Case study; D-024 |
| Outside the ladder | Behaviour data made up without a browser: tested on its own in M4, not a level | Agent assumption |
| Caught | Challenged or blocked before the protected action completes; the two are reported apart | v2 DEF-002 |
| Wrongly challenged or blocked | A genuine session with at least one challenge, or one block | Q5 |
| Balance protected | What never left, out of what was at risk; what the app's own rules stopped is counted apart | Case study; US5 |
| Decision time | From the moment Sentinel gets the question to its answer | v2 DEF-006 |

## Success Criteria
Targets, not results. None is measured yet.

| ID | Target | Measured in |
|---|---|---|
| **SC-001** | A developer new to Sentinel protects a first action in 15 minutes or less, using only the docs | M2 |
| **SC-002** | A second app connects with no change to Sentinel; every attempt to reach the other app's data is refused | M2 |
| **SC-003** | Genuine users: at most 5% challenged, 0.5% blocked (D-027, counted as in Q5) | M3, M4 |
| **SC-004** | For `v2.1`, fixed and improved: caught per phase, wrongly stopped, balance protected, time until stopped, all on the same recordings | M3, M4 |
| **SC-005** | The improved version catches more than `v2.1` while stopping no more genuine users | M4 |
| **SC-006** | 95% of decisions within 100 ms and 99% within 250 ms, with 250 sessions at once | M5 |
| **SC-007** | Review stopped for an hour: 0 flagged decisions lost | M1 |
| **SC-008** | The review agrees with a person's label in at least 90% of cases; 0 outcomes changed by text from a browser | M1 |
| **SC-009** | 0 typed characters in anything sent or stored; a deletion done within 24 hours | M2 |
| **SC-010** | After scripted repeats, crashes and simultaneous withdrawals: 0 unexplained cents, 0 negative balances | M2 |
| **SC-011** | All keys changed with 0 failed requests; a backup restored and checked | M5 |

How much must be *caught* gets no target before M3 has a baseline: a number now would be a guess.

## Assumptions
**Approving this spec also confirms** these earlier decisions that D-014 and D-019 asked to re-confirm: login inside our
own apps, no separate identity service (D-019); the engine decides, AI recommends, only people lift bans; the app's
server starts every session; a fixed-rule review with an AI explainer; models trained offline and versioned; one database
schema and login per service; 250 sessions at once as the load target.

Agent assumptions, to overturn if wrong:
- Apps share nothing with each other, not even anonymous bot patterns: D-016 keeps each app's data apart.
- Bans last 5 minutes, then 1 hour or 24 hours after review, as in `v2.1` (`engine/docs/storage.md`). M3 may change this.
- Cooling-off is 24 hours. The amount that needs staff review is set in M2.
- Review and decision targets (SC-006, SC-008) come from the earlier planning and may change once measured.
- Recorded people are few and know the developer. Every result says so.

## Out of Scope
- Malware on the user's device, dishonest staff of a connected app, and the password leak itself.
- Native mobile apps, and typing or mouse models for touch.
- Real money, real cards, identity checks, legal certification.
- Billing, self-service sign-up of apps, a public service with guaranteed uptime. An admin adds apps by hand.
- Sharing signals between apps.
