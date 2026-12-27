# Feature Specification: M1 Security fixes

**Milestone**: M1 Security fixes | **Feature Branch**: `m1-security-fixes` | **Base commit**: `f0b568c`
**Created**: 2026-12-27 | **Status**: its plan was approved by the developer, 2026-12-27
**Input**: the milestone the developer approved in chat, 2026-12-27

> This file is public and may name problems that are still open (D-053). They get fixed in this milestone, and the documentation
> is updated with each fix.

**Goal**: every hole the attack session confirmed is closed or, where that isn't fully possible, made harder and described
honestly. Real owners can still get in.

**Done when you can see that**:
- every attack test that fails today passes, and you've run the main ones yourself before and after
- the takeover fails on all 10 test accounts
- the owner in your real recording is still allowed
- every fix has its PR and its before-and-after results saved

## Clarifications
### Session 2026-12-27
- Q: Is the AI of the auditor reworked here? → A: No. That is M1b, right after M1 and before M2a (answered by developer, chat).
  M1 leaves its prompts, policies and models as they are, so its baseline (D-024) can still be taken.
- Q: Who may lift a block early? → A: Only a person, and it is recorded (agent-resolved: system spec FR-015).
- Q: What does the AI's answer change by itself? → A: Nothing. Fixed rules decide (agent-resolved: system spec FR-016).
- Q: What does a block stop? → A: The session. The account and the device are only treated more strictly (agent-resolved: D-033).
- Q: May the known request formats change? → A: No. What is new comes beside them (agent-resolved: D-008, D-031).
- Q: A person can't lift a block yet, because analysts get that in M2a. What until then? → A: Every block ends by itself (agent
  assumption: the system spec wants an end for every ban, and a block of one session costs its owner little).
- Q: What happens when there is too little to judge by? → A: The person is asked for more proof, not refused (agent assumption: a
  refusal would lock out new users, and the system spec's rule is that no evidence is not good evidence).

## User Scenarios & Testing

### US1: The owner keeps their account (P1)
Someone else misuses an account. They are stopped, and the owner carries on.

**Why this priority**: locking out the person we protect is the worst mistake a security product can make.
**Independent Test**: two sessions on one account; one is blocked, the other keeps working.
1. **Given** an owner who is working, **when** another session on the same account is blocked, **then** the owner's next action is
   judged on the owner's own behaviour.
2. **Given** a person who uses only the keyboard, **when** they work through a form, **then** they are not blocked for it.
3. **Given** a blocked session, **when** it keeps asking, **then** it stays blocked until the end of the block, it can't fill the
   records or the review queue, and its tries don't become new cases.
4. **Must not**: a person is blocked because of what someone else did.

### US2: A stranger does not become the owner (P1)
A stranger with a stolen password can't talk, wait or type their way into being trusted.

**Why this priority**: this is the heart of the DraftKings case.
**Independent Test**: the takeover on 10 accounts, each with an owner the system knows.
1. **Given** a known owner, **when** a stranger on their own device asks for a withdrawal, **then** they are asked for more proof,
   whatever they asked before.
2. **Given** missing or very little information, **when** an action is judged, **then** that never counts as a good sign and never
   earns trust.
3. **Given** a session that has not proven itself, **when** it types, **then** the system learns nothing from it about the owner.
4. **Given** the owner on their known device, **when** they work normally, **then** they are allowed.
5. **Must not**: a cash-out by a stranger is let through; a stranger's device is saved as the owner's without separate proof.

### US3: Only known apps ask, and each session has one owner (P1)
**Why this priority**: every other rule can be walked around while anyone may speak for anyone.
**Independent Test**: the same requests with and without the app's key.
1. **Given** a caller without a valid key, **when** it sends events or a question, **then** it is refused and nothing is stored.
2. **Given** a session the app started for one user, **when** events or questions for another user arrive in it, **then** they are
   refused.
3. **Given** a session with a bad record, **when** the same device starts a new one, **then** the record still counts.
4. **Given** an answer to one question, **when** the same reference comes with a different question, **then** it is refused.
5. **Must not**: an answer is used for an action it was not given for.

### US4: It keeps learning, and says so when it can't (P1)
**Why this priority**: people who use the product normally must not end up with a broken profile.
**Independent Test**: simulated users who type for a long time in small batches.
1. **Given** a person who types in small batches, **when** they pass any number of samples, **then** their typing is still accepted
   and learned.
2. **Given** a profile that stopped working before the fix, **when** its owner returns, **then** it works again.
3. **Given** the same typing, **when** it arrives in small or large batches, **then** about the same number of samples is learned.
4. **Given** an owner who has proven themselves over time, **then** the system has learned who they are, not only that they are human.

### US5: Bad input changes nothing (P2)
**Why this priority**: refusing it at the door is cheap, and protects every part behind it.
**Independent Test**: a list of bad requests, each beside a normal one.
1. **Given** a request that is too large, or has values that make no sense, **when** it arrives, **then** it is refused at once, with
   a clear answer, and other users don't notice.
2. **Given** any answered question, **then** exactly one record of it exists.
3. **Must not**: an error helps the caller, or leaves no trace.

### US6: Typed text stays private (P1)
**Why this priority**: D-012 promises it, and M2a's typing challenge depends on it.
1. **Given** someone types a sentence, **when** all logs and stored data are searched, **then** the sentence is nowhere.

### US7: A part that is down is not a way in (P2)
**Why this priority**: things fail, and an attacker can wait for it or cause it.
**Independent Test**: stop one part at a time and ask.
1. **Given** stored data can't be read, **when** a question comes, **then** it is not treated as "nothing known".
2. **Given** one slow question, **when** others ask, **then** they don't wait for it.
3. **Given** a block that can't be saved, **then** the session is still not allowed to go on.

### US8: Reviews help, and can't be steered (P2)
**Why this priority**: a wrong or garbled AI answer must not change anyone's access.
**Independent Test**: the review with fixed AI answers, good, wrong and unreadable.
1. **Given** any AI answer, **when** the review ends, **then** no block is set, made longer or lifted by the answer alone.
2. **Given** an unreadable or unknown answer, **then** the case waits for a person and says so.
3. **Given** a blocked action, **when** many harmless records come before it, **then** it is still reviewed, and before them.
4. **Given** any stored record, **when** an analyst opens it, **then** the page works and shows it.
5. **Given** an analyst's login, **then** it ends after 12 hours, however they logged in.

### Edge Cases
- An owner with a new device, or without a device number: more proof, not a block.
- Two requests of one session at the same moment: neither undoes the other.
- A restart in the middle of a review: no outcome is carried out twice.
- A user without any history, a very old session, an empty batch, a clock that is wrong by hours.

## Requirements
- **FR-001** Only callers with a valid app key can send events or ask questions.
- **FR-002** A session is started by the app for one user and one device, and serves no other.
- **FR-003** A bad record follows the device or the login attempt into a new session, never the account.
- **FR-004** An answer is valid only for the question it was given to.
- **FR-005** A block stops the session, has a reason and an end, and never stops the account's other sessions (D-033).
- **FR-006** No single sign that a person without a mouse can cause leads to a block.
- **FR-007** Missing or too little information leads to a request for more proof. It never earns trust.
- **FR-008** A new device is remembered only after proof that does not come from trust alone, and trust never makes a new device easier.
- **FR-009** The system learns only from sessions that have proven themselves, and from each sample once.
- **FR-010** Learning works for any amount of typing and any size of batch, and profiles that got stuck work again.
- **FR-011** The profile of who a person is gets created and used in normal use.
- **FR-012** Every input has limits for size and value. What is outside them is refused before anything is stored.
- **FR-013** Every answered question has exactly one record; if it can't be kept, that is an error someone sees.
- **FR-014** Limits on the number of requests count for every caller, blocked ones included.
- **FR-015** The system's own clock decides everything that depends on time.
- **FR-016** No typed characters are logged or stored (D-012).
- **FR-017** "Could not read" is never treated as "nothing there". Without an answer it can trust, the system asks for more proof.
- **FR-018** One slow or large request does not hold up the others, and two at once don't undo each other.
- **FR-019** The AI's answer alone never sets, lengthens or lifts a block. Only known answers are accepted.
- **FR-020** Every block is reviewed, blocked actions first, and an outcome is carried out at most once.
- **FR-021** Every stored record can be opened, whatever it contains.
- **FR-022** Signs that can never appear are repaired or removed, and the docs say which.
- **FR-023** For each fix, the PR says whether it closes the hole or only makes it harder.

## Success Criteria
- **SC-001** 100% of the security tests that failed before M1 pass, and so do all their controls. What can only be made harder is
  listed with the reason.
- **SC-002** The takeover: 0 of 10 strangers allowed, on the same 10 accounts before and after. The count before is saved too.
- **SC-003** The owner in the developer's recording is allowed on their known device, in the same test as before.
- **SC-004** 5 of 5 simulated users type 3,060 keystrokes in small batches without one server error, and go on learning past
  50 samples. Before the fix (`026b149`), 5 of 5 stopped at exactly 50.
- **SC-005** While one question waits for a stopped part, others are answered within 1 second.
- **SC-006** 0 typed sentences found in logs and stored data after the whole test run.
- **SC-007** Every fix has its result before and after, with both commits, in the repo.

## Assumptions
- Some new users will be asked for more proof more often than before. How many real people that concerns is measured in M3 (D-027);
  until then each PR that changes what is judged says so (constitution, Article V).
- `v2.1` stays as it is. Its comparison test for M0 (same input, same decision) ends where a fix changes a decision on purpose; the
  PR lists each one.
- Very good imitations of a person's behaviour stay possible. Knowing where events come from doesn't prove that a person made them.
- The old demo app is not connected again; the payouts app replaces it (M2b).
- The attack tests use made-up typing, except one recording of the developer. They are no detection rates.

## Out of Scope
- The auditor's prompts, policies, models and its measured quality, and attempts to talk the AI into an answer (M1b).
- The published interface, app settings, analysts lifting blocks, the typing challenge (M2a); the payouts app (M2b).
- Better detection (M4), and hosting (the first public version, then M5).
- The new look of the public pages: its own step before the first public version (D-054).
