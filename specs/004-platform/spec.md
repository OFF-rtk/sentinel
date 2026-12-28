# Feature Specification: M2a The platform

**Milestone**: M2a | **Feature Branch**: `43-m2a-plan` | **Base commit**: `22d3574` (M1 and the built parts of M1b; issue 42 came in later)
**Created**: 2026-12-27, corrected on 2026-12-28 to M1 as it was built, and the same day to the developer's two answers (Clarifications, last session) | **Status**: Draft. The goal and "done when" below are the agent's proposal: the developer has not confirmed them.
**Input**: [system spec](../000-system/spec.md) (what is due "by M2a"), D-016, D-031 to D-043, D-054, the developer's wish to keep M2a small, and their answers of 2026-12-28

**Goal**: Sentinel can serve more than one app. Each app has its own keys, rules and data, connects through one written contract, and a person can judge a
case and lift a wrong block. It is ready for the payouts app (M2b).

**Done when you can see that**:
- two made-up apps use the same Sentinel, and neither can reach anything of the other
- a small page is protected by following the quickstart, and shows allow, challenge and block
- when Sentinel is stopped, that page follows the rule set for each action
- you lift a block in the dashboard, and it says who did it and why
- after a user is deleted, a search finds nothing Sentinel knew about how they behave

## Clarifications
### Session 2026-12-27
- Q: Is M1's work done again? → A: No. App keys, starting a session, the app's own proof, blocks per session and one record per answer come from M1
  (agent-resolved: D-055 to D-059; as built: D-063 to D-068, `research.md`).
- Q: Must packages be published and a second demo app built now? → A: They may wait until after the first public version (answered by developer, passed
  on by the coordinator, 2026-12-27). What that leaves unproven is under Assumptions.
- Q: May the old request formats change? → A: No. The contract for apps comes beside them (agent-resolved: D-008, D-031).
- Q: Can someone be judged before they have logged in? → A: Yes. The session starts without a user and belongs to the first one whose login works
  (agent-resolved: system design, section 2). M1 ties a session to one user from the start, and drops what was typed before a proof; this adds the time
  before the login.
- Q: Does the AI's review get more power now that a person can act? → A: No. It recommends; a person's verdict is the outcome (agent assumption: D-060 ends
  with M2a, but nothing measured yet says that the AI may do more). It gets listed facts only (D-070), so an app's own details have to be added to that list.
- Q: Which records does nobody review? → A: Quiet ones of an ordinary customer, as M1b built it (agent-resolved: D-072). So an app has to say who is a customer, and
  name its actions in plain words. Else every record is reviewed.
- Q: What happens to the records of a deleted user? → A: The decision, its reasons and any verdict stay for their 90 days, without anything that points to the
  person (agent-resolved for the case: system spec, edge cases; agent assumption that it holds for every record).
- Q: Who may do what in the dashboard? → A: Only the platform admin gets in, as today. An app's own analysts come later (agent assumption; system
  spec Q7: "Start with only you"). *Changed on 2026-12-28, see below: the developer had each app's own analysts built in M2a too (issue 59). They see, judge and lift only the
  cases of their apps.*

### Session 2026-12-28
- Q: Does what the page collects go through the app's own server, or straight to Sentinel? → A: Through the app's own server (answered by developer: "okay" to the recommendation, D-080).
- Q: May the typing challenge, the admin screen and each app's own analysts wait? → A: No, all three are built in M2a (answered by developer: "why keep it as a backlog just make them",
  D-083). The second demo app and published packages still wait.
- Q: What else is new in M2a? → A: A page that shows how to connect, with a console to try it, and a landing page (answered by developer, passed on by the coordinator with issues 60 and 61).
  There is no form to sign up: the admin adds apps by hand.

## User Scenarios & Testing

### US1: An app connects, and is alone with its data (P1)
**Why this priority**: the payouts app (M2b) can't be built on anything else, and mixing two customers' data can't be repaired afterwards.
**Independent Test**: two made-up apps with users of the same name; each tries to reach everything of the other.
1. **Given** a new app, **when** the admin adds it, **then** it gets a key that is shown once.
2. **Given** a question from an app, **then** the answer holds the decision, reasons a program can read, a reference, and whether evidence was missing.
3. **Given** the same question sent twice, **then** the answer is the same and counts once.
4. **Given** a user name that exists in two apps, **then** they are two people: nothing learned, blocked or saved for one touches the other.
5. **Given** one app that sends more, or starts more sessions, than it may, **then** it is refused, and the other app's answers don't get slower.
6. **Given** a key that is replaced, **then** the new one works before the old one is revoked, and a revoked key stops within a minute.
7. **Must not**: an app learns from any answer, error or waiting time that another app has a certain user or session.

### US2: The app decides how strict, and what happens without an answer (P1)
**Why this priority**: an outage without a rule either lets the thief through or locks everyone out.
**Independent Test**: one action per rule; Sentinel is answering, slow, and stopped.
1. **Given** a list of an app's sensitive actions, **when** each has a strictness and a rule for "no answer", **then** both hold for that app only.
2. **Given** Sentinel is down or slow, **when** the app asks, **then** within a second it gets that action's rule: ask for its own proof, hold, or go on.
3. **Given** what the app did without an answer, **when** Sentinel is back, **then** the app can report it, and it is kept.
4. **Given** an action that is not on the list, **then** the question is refused with a clear error, not judged by a guess.
5. **Must not**: an error or a missing answer counts as "allow" unless the app chose that for this action.

### US3: A developer protects a first action (P1)
**Why this priority**: it is what makes Sentinel a product (D-016), and the payouts app uses the same way in.
**Independent Test**: someone who has only the quickstart protects one action on an empty page.
1. **Given** the quickstart, **when** the developer follows it, **then** one action is protected and they see its decision.
2. **Given** a test key, **when** they ask for a certain answer, **then** they get it, so that all three screens can be built.
3. **Given** a mistake (wrong key, unknown action, bad value), **then** the error says what is wrong and what to do, without repeating what was sent.
4. **Given** a change that would break a connected app, **then** it is noticed before it is released.
5. **Must not**: a test key's answers reach a real user's record or profile.

### US4: What people type stays private (P1)
**Why this priority**: visitors will use the first public version, and the way someone types can identify them.
**Independent Test**: use every kind of field, then search everything that was sent and stored.
1. **Given** any field, **when** someone types, **then** only timing and the kind of key leave the page; from a password field not even the kind.
2. **Given** data past its keeping time, **then** it is gone within a day (D-036).
3. **Given** an app that asks to delete a user, **then** what was learned, their devices and their live data are gone within 24 hours, and the app is told.
4. **Must not**: deleting a user lifts a block early.

### US5: A person has the last word (P2)
**Why this priority**: M1's blocks end by themselves, so nobody is locked out for good. But a mistake can't be put right yet.
**Independent Test**: a wrong block is lifted, and its owner goes on.
1. **Given** a case, **when** the admin gives a verdict with a reason, **then** it is saved beside the AI's recommendation and changes neither the record nor the
   recommendation.
2. **Given** a block, **when** the admin lifts it with a reason, **then** the session's next question is judged normally: what led to that block no
   longer counts, else the next answer would be the same block.
3. **Given** any case, **then** who looked at it and when is recorded.
4. **Must not**: anything but a logged-in person lifts a block; the same block is lifted twice; a lifted block still counts against the device.

### US6: A quick extra check without the app's own proof (P3)
**Why this priority**: the app's own proof is always there as a way through. This one is friendlier, and shows best what Sentinel does.
**Independent Test**: a challenge for a harmless action, passed by typing.
1. **Given** a challenge for an action that accepts it, **when** the person types Sentinel's sentence, **then** the next question about that action can be allowed.
2. **Given** someone who can't type it, **then** the app's own proof is offered.
3. **Given** a wrong character, **then** it leaves the page only as "wrong" (D-042).
4. **Must not**: passing it counts before money moves or a payout method or the account email changes (D-043); makes a device known; or lets Sentinel learn.

### US7: The admin does it on a screen (P2)
**Why this priority**: until now only somebody with access to the server can add an app or revoke a key.
**Independent Test**: an app is added, asked with, and its key revoked, without a command.
1. **Given** the dashboard, **when** the admin adds an app or a key, **then** the key is shown once and never again.
2. **Given** a wrong setting, **when** the admin saves it, **then** it is refused with a clear reason and nothing changes.
3. **Given** any change, **then** who made it and when is kept.
4. **Must not**: a change without an open admin login, or one that another website sends in the admin's name; a readable key in anything stored or shown later.

### US8: Each app has its own analysts (P2)
**Why this priority**: more than one person can judge cases only if each sees no more than they should (D-037).
**Independent Test**: two apps, an analyst of one of them.
1. **Given** an invited analyst with one app, **then** they see and judge the cases of that app, and nothing of the other: no case, name or number.
2. **Given** an analyst whose app or login is taken away, **then** it works at their next click.
3. **Given** a look, a verdict or a lifted block, **then** it carries that person's name.
4. **Must not**: an analyst opens an admin screen, changes their own apps, or gets in without an invitation.

### US9: A developer sees how to connect, and tries it (P2)
**Why this priority**: it shortens the way to a first protected action (US3).
**Independent Test**: someone gets all three answers in the console with a test key.
1. **Given** the page "How to connect", **then** it says the same as the quickstart and the contract, and each example works as it stands.
2. **Given** a test key, **when** they send a question, **then** they see the request and the answer; an error says what to do.
3. **Must not**: the console takes a real key, keeps a key after the page is closed, or leaves anything in real data.

### US10: A stranger understands what Sentinel is (P3)
**Why this priority**: it is the first thing a visitor of the first public version sees.
**Independent Test**: opened on a laptop and a phone, without a login.
1. **Given** the landing page, **then** it says what Sentinel is, how it decides, what was measured and what isn't solved yet, and leads to US9 and the login.
2. **Must not**: a claim without a measured result, a made-up customer or quote, or a form to sign up.

### Edge Cases
- Nobody has logged in yet, and three accounts are tried in one session: each question names its account. The session belongs to nobody until a login works.
- The app says that it doesn't know the account: it is judged the same way, and nothing is saved about that name.
- Behaviour arrives late, twice or with gaps: twice counts once. What arrives after something newer is refused, as M1 does (D-068). A gap shows in the answer as missing
  evidence. A large one (more than 10 batches) also counts half a strike, as in M1 (D-065), so leaving things out costs something; alone it never blocks.
- The page's script is blocked: never "clean". M1 asks for the app's own proof, once per session (D-066).
- Sentinel answers after the app has stopped waiting: the app has followed its rule by then. Asking the same question again gives the answer that was recorded.
- An app's settings change between a challenge and the next question: the new ones count, and the record says which were used.
- A user is deleted while they are logged in: the session ends for Sentinel, and the app has to start a new one.
- Two admins judge the same case: the first verdict stays, and the second one is told so.

## Requirements
- **FR-001** The admin can add an app, give it a key, add a second key and revoke one. A key is shown once and never stored in readable form.
- **FR-002** Which app is asking follows from its key alone.
- **FR-003** Everything Sentinel keeps belongs to one app. Two separate checks prevent that one app's data is read or changed for another.
- **FR-004** Each app and each session may only send so much, and each app may only start so many sessions; one app at its limit doesn't slow another.
- **FR-005** Per action, an app sets: how strict (three levels), what happens without an answer, and which proofs count. The middle level is today's behaviour.
- **FR-006** An answer covers one action with its details, once, for a short time. Reasons go to the app's server only.
- **FR-007** A session can start before login. It belongs to the first user whose login works, and to no other after that.
- **FR-008** The app can report: login worked or failed, proof passed or failed, fraud confirmed, what it did without an answer.
- **FR-009** The contract is written down and has a version. A change that would break an app fails a check.
- **FR-010** A test key returns the answer asked for, and leaves nothing in real data.
- **FR-011** There is a quickstart, a list of errors with what to do, and ready-made code for the page and for the app's server.
- **FR-012** The ready-made code stops waiting in time and follows the action's rule.
- **FR-013** Only timing, kind of key and mouse movement leave the page; from password fields only timing.
- **FR-014** Data is deleted when its time is over, and when an app asks to delete a user.
- **FR-015** Stored models can't be used to run foreign code, and are read once per question.
- **FR-016** The admin can judge a case and lift a block, each with a reason. Every look, verdict and lift is recorded.
- **FR-017** Each decision's record names the app, its settings, and the versions of engine and model.
- **FR-018** Sentinel can show a sentence to type as an extra check, where the app allows it and D-043 doesn't forbid it.
- **FR-019** The old request formats and their answers stay as M1 leaves them (D-008).
- **FR-020** The admin manages apps, keys, limits and settings on a screen. Each change says who made it and when (system spec, FR-033).
- **FR-021** The admin invites analysts and gives them apps. An analyst reaches only those, by two separate checks (system spec, FR-019).
- **FR-022** A page shows how to connect, made from the same text as the quickstart and the contract, with a console that takes test keys only.
- **FR-023** A landing page says what Sentinel is and what was measured, each number with its source. It needs no login and reads no data.

## Success Criteria
- **SC-001** Every kind of request and every kind of stored data is tried across two apps: 0 succeed, also with the first of the two checks switched off.
- **SC-002** A key is changed under steady use with 0 failed requests; a revoked one is refused after at most 60 seconds.
- **SC-003** With Sentinel stopped, all three rules are followed within 1 second.
- **SC-004** 0 typed characters in anything sent, logged or stored after a session that uses every kind of field. The one exception is D-042.
- **SC-005** 24 hours after a deletion, a search for the user finds nothing but records without a person, also in the logs and in the models that M1 set aside; 0 rows are older than their time.
- **SC-006** Someone with only the quickstart protects a first action. The time and every place where they got stuck are reported, and who it was.
- **SC-007** The old formats: 100% of the comparison sessions get the same answer before and after M2a.
- **SC-008** 100% of looks, verdicts and lifted blocks have a person, a time and, for the last two, a reason.
- **SC-009** An analyst reaches 0 cases, names or numbers of an app that isn't theirs, also with the first of the two checks switched off.
- **SC-010** 100% of the numbers on the landing page name their source and commit.

## Assumptions
**What waits until after the first public version, and what stays unproven until then**

| Waits | Unproven until then |
|---|---|
| The second demo app | That an app we didn't build Sentinel for can connect without a change to Sentinel (system spec, SC-002). Two made-up apps in tests prove only that data stays apart |
| Published packages | That the ready-made code installs and works outside this repo |
| A person new to Sentinel following the quickstart | The 15 minutes of the system spec's SC-001. An agent session with only the docs can find gaps, but its time says nothing about people |

The first two are the developer's words. The screen for apps and each app's own analysts, which the agent wanted to let wait too, are built in M2a (the developer, 2026-12-28).

- No answer about how *good* the decisions are: that is M3. The three levels use limits that are in the code already.
- The quality of the AI's review (system spec, SC-008) is M1b's.
- The payouts app is the first real app. What it needs and this spec missed is added to the contract in M2b, while nobody else uses it.

## Out of Scope
- The payouts app, recording sessions (M2b); better detection and models trained offline (M4); hosting, monitoring, load tests (first public version, M5).
- Publishing anything, sign-up for apps, billing, server code in other languages, phones' own apps.
- The look of the dashboard and the pages: the redesign after M2b (D-054).
