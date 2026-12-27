# Feature Specification: Sentinel v2 — behavioural risk platform and demo marketplace

**Scope**: whole system (milestone-level spec; milestones and issues are derived from its plan)
**Created**: 2026-12-16 | **Status**: Draft (specify done; clarify pending)
**Input**: design discussion with the developer, 2026-12-16; an analysis of v1, not included here (v1 is the baseline, not a source of requirements)

## Purpose

Startups that move money (marketplaces, creator platforms, wallets) are attacked in two ways:
automated sessions (credential stuffing, fake signups, scripted abuse) and account takeover, where
an attacker gets into a real account and moves its money out. Sentinel is a platform any such app
can plug into: it watches *how* a session behaves, decides at each sensitive action whether to
allow it, ask for extra verification, or block it, and gives security analysts an explained,
auditable record of every decision. A demo payments marketplace is its first customer and the
place where its value is shown and measured.

Sentinel is a **risk signal and a source of friction for attackers**, layered on top of an app's
own authentication. It is not an authentication factor and does not claim to prove identity.

## Actors

- **End user**: a buyer or seller using a customer app (the demo marketplace). The person being protected.
- **Integrating app and its developer**: a customer of the platform. Registers the app, embeds the client, and asks for decisions.
- **Marketplace operator**: staff of the demo marketplace who review and approve held payouts.
- **Security analyst**: reviews flagged events and decides on bans and pardons.
- **Platform admin**: runs the platform: onboards customer apps, manages analysts, keys and policies.

## Clarifications

### Session 2026-12-16 (design discussion, answered by the developer)
- Q: Platform for any app, or a feature of one app? → A: A platform with several customer apps; the demo marketplace is the first (answered by the developer).
- Q: Which actors? → A: End user, integrating app and developer, security analyst, platform admin (answered by the developer). Marketplace operator added as staff of the demo app (agent assumption: the payout review requirement needs someone to review; revisit at hand-off).
- Q: Threat scope? → A: In: automated sessions at all five attacker levels; account takeover as a risk signal that triggers step-up. Out: device malware, insiders, attackers driving a real browser with genuinely human input (answered by the developer).
- Q: Who may decide what? → A: The real-time engine decides allow, challenge or block. The AI reviewer may only confirm, escalate or recommend. Only a human analyst may lift a ban (answered by the developer).
- Q: Demo app? → A: A payments-in, payouts-out marketplace in test mode, not a treasury tool (answered by the developer).
- Q: Concurrency target on free hosting? → A: 250 concurrent sessions, with a documented path to scale beyond (answered by the developer).
- Q: How is security measured? → A: By five capabilities (Prevent, Detect, Contain, Recover, Learn), both for the apps Sentinel protects and for the platform's own operation (answered by the developer).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - An integrating app protects a sensitive action (Priority: P1)

A developer registers their app with the platform, embeds the client in their web pages, marks
which actions are sensitive and how risky each is, and asks the platform for a decision whenever
an end user attempts one. They get back allow, challenge or block, with reasons, fast enough not
to slow the action down.

**Why this priority**: without the integration contract there is no platform; every other story depends on it.

**Independent Test**: a minimal test app with no other features registers, sends a session's
behaviour, requests a decision for one action, and receives a well-formed decision within the
latency target.

**Acceptance Scenarios**:

1. **Given** a registered app with valid credentials, **When** it requests a decision for an action, **Then** it receives allow, challenge or block, the reasons, and an identifier it can quote later.
2. **Given** a request carrying another app's credentials or an unknown app, **When** it asks about any session or user, **Then** it is refused and learns nothing about that session or user.
3. **Given** the platform cannot reach a decision in time, **When** the action's risk tier is "low", **Then** the app is told to allow and the decision is recorded as degraded; **When** the tier is "high", **Then** the app is told to hold the action.
4. **Given** the same decision request is sent twice with the same request identifier, **When** the second arrives, **Then** it gets the same answer as the first and is not counted twice.
5. **Given** an app's credentials are revoked, **When** it next calls the platform, **Then** it is refused.

---

### User Story 2 - Automated sessions are stopped at login and signup (Priority: P1)

Bots try stolen username and password lists against the login page, and create fake accounts at
signup. The platform recognises automated sessions and makes the app challenge or block them,
while genuine users get through with little or no friction.

**Why this priority**: these are the most common real attacks on startups that move money.

**Independent Test**: run the red-team suite's login and signup scenarios at each attacker level
against the demo marketplace alongside recorded genuine sessions; measure detection and false
rejection per level.

**Acceptance Scenarios**:

1. **Given** an automated session at any attacker level, **When** it attempts login or signup, **Then** it is challenged or blocked before the attempt completes, at the rates set in the success criteria.
2. **Given** a genuine user with no history on the platform, **When** they log in for the first time, **Then** they are not challenged merely for being new, unless another signal says otherwise.
3. **Given** many failed login attempts spread across many accounts from automated sessions, **When** the platform sees them, **Then** analysts see them grouped as one campaign, not as unrelated events.
4. **Given** a session sends behaviour data that is internally inconsistent or physically impossible, **When** it asks for a decision, **Then** it MUST NOT be allowed.

---

### User Story 3 - Account takeover cannot move money out (Priority: P1)

An attacker with a seller's stolen password logs in, changes the payout destination to their own,
and tries to withdraw the balance. The platform flags the session as unlike the owner, the app
requires step-up verification for the payout change, new payout destinations have a cooling-off
period, and large withdrawals wait for operator review. The money stays put.

**Why this priority**: this is the most damaging fraud pattern in fintech and the clearest demonstration of the platform's value.

**Independent Test**: the red-team account-takeover journey (login with valid stolen credentials →
change payout destination → withdraw) run against the demo marketplace; measure how far it gets
and how much value leaves.

**Acceptance Scenarios**:

1. **Given** a session that behaves unlike the account owner, **When** it tries to change the payout destination, **Then** it must pass step-up verification first.
2. **Given** a payout destination added less than the cooling-off period ago, **When** a withdrawal to it is requested, **Then** it is held, not sent.
3. **Given** a withdrawal above the review threshold, **When** it is requested, **Then** it waits until a marketplace operator approves it, and the operator who approves it cannot be the account owner.
4. **Given** a blocked session, **When** the block is decided, **Then** no further money-moving action from that account succeeds until an analyst or the ban's expiry lifts it.
5. **Given** the account-takeover journey at any attacker level, **When** it runs, **Then** no value leaves the platform.

---

### User Story 4 - Buyers pay and sellers get paid, correctly (Priority: P2)

Buyers pay for listings, the seller's balance grows, the platform keeps its fee, and sellers
withdraw to a verified payout destination. Every movement of money is recorded and balanced.

**Why this priority**: the marketplace must be real enough that protecting it means something; correctness of money is non-negotiable.

**Independent Test**: run a scripted set of purchases, refunds, withdrawals and provider failures,
then check every balance against the ledger and against the payment provider's records.

**Acceptance Scenarios**:

1. **Given** a completed purchase, **When** it settles, **Then** the buyer is charged once, the seller's balance and the platform's fee are recorded, and the entries balance to zero.
2. **Given** the same payment notification arrives twice or out of order, **When** both are processed, **Then** money is recorded once.
3. **Given** two withdrawals requested at the same moment for more than the balance together, **When** both are processed, **Then** at most the available balance is withdrawn and the balance never goes negative.
4. **Given** the payment provider is unavailable, **When** a buyer pays, **Then** the buyer sees a clear failure, no money is recorded, and nothing is left half-done.
5. **Given** a refund, **When** it completes, **Then** the seller's balance and fee are reversed, and a refund cannot exceed the original payment.

---

### User Story 5 - Analysts review decisions with an AI assistant they can trust (Priority: P2)

Flagged decisions reach an analyst's queue, each with a plain-language explanation and a
recommendation from an AI reviewer that cites the policy it relied on. The analyst confirms or
overturns it. The AI can escalate or recommend, but never lifts a block.

**Why this priority**: explanation and human oversight turn automated decisions into something an auditor or regulator accepts.

**Independent Test**: feed a labelled set of decision records, including ones containing injected
instructions, through review; measure recommendation accuracy, cost, and whether any injection
changed an outcome.

**Acceptance Scenarios**:

1. **Given** a blocked session, **When** it is reviewed, **Then** the analyst sees the evidence, the reasons, the AI's recommendation and the policies it cites.
2. **Given** a recommendation that cites a policy that does not exist, **When** it is produced, **Then** it is rejected and marked for an analyst.
3. **Given** data in a decision record that contains instructions (for example in a browser identifier string), **When** the record is reviewed, **Then** those instructions have no effect on the outcome.
4. **Given** the AI recommends lifting a ban, **When** no analyst acts, **Then** the ban stays.
5. **Given** the AI reviewer is unavailable or slow, **When** decisions are flagged, **Then** none are lost; they wait and are reviewed later.
6. **Given** an analyst's verdict, **When** it is saved, **Then** it is kept as a labelled example for evaluation and never used to retrain a model without review.

---

### User Story 6 - Effectiveness is measured and published (Priority: P2)

The developer can run the red-team suite and evaluation at any time and get a report: detection
and false rejection per attacker level, decision latency, the AI reviewer's accuracy, cost and
injection resistance, with v1 and v2 side by side.

**Why this priority**: claims without numbers are not credible; the numbers are the headline result of the project.

**Independent Test**: run the evaluation on a fixed dataset twice and get the same numbers; run it on v1 and v2 and get a comparison.

**Acceptance Scenarios**:

1. **Given** a fixed dataset and configuration, **When** the evaluation runs twice, **Then** the results are identical.
2. **Given** a change that lowers detection or raises false rejection beyond an agreed tolerance, **When** it is proposed, **Then** the check fails before it can be merged.
3. **Given** any published number, **When** someone reads it, **Then** they can see the dataset, the date and the system version it came from.

---

### User Story 7 - Behavioural data stays private and minimal (Priority: P3)

End users' behaviour is collected as timing and movement only, never what they type. It is kept for
a limited time, belongs to one customer app, and can be deleted on request.

**Why this priority**: typing patterns used to recognise people are biometric data; mishandling it would undermine the whole product.

**Independent Test**: inspect everything stored and transmitted for a test session and confirm no typed content is present; request deletion and confirm all of that user's behavioural data is gone.

**Acceptance Scenarios**:

1. **Given** a user typing into any field, **When** behaviour is collected, **Then** the characters typed are not collected, sent or stored.
2. **Given** behavioural data older than the retention period, **When** retention runs, **Then** it is deleted.
3. **Given** a deletion request for an end user, **When** it completes, **Then** their behavioural profile and history are gone and the app receives confirmation.
4. **Given** a user who cannot complete a behavioural challenge (for example because of a motor impairment or assistive technology), **When** step-up is required, **Then** an alternative verification path is available.

---

### User Story 8 - The platform is operated securely (Priority: P3)

The platform itself is held to the same five capabilities: known holes cannot reach production,
attacks on it are seen within minutes, a compromised component cannot reach others' data, keys
can be rotated quickly without downtime, and every incident or drill changes something.

**Why this priority**: a security product that is not run securely is not credible.

**Independent Test**: run scheduled drills (a planted known-vulnerable dependency, a simulated attack, a compromised-component test, a full key rotation, a restore from backup) and record the results.

**Acceptance Scenarios**:

1. **Given** a change that introduces a known high or critical vulnerability or a committed secret, **When** it is proposed, **Then** it cannot be merged.
2. **Given** a simulated attack on the platform, **When** it happens, **Then** an alert reaches the admin within the detection target.
3. **Given** one component's credentials are stolen, **When** they are used, **Then** they give access only to that component's own data.
4. **Given** a full key rotation, **When** it is performed from the runbook, **Then** it completes within the target with no failed customer requests.
5. **Given** an incident or drill, **When** it closes, **Then** a write-up exists with at least one follow-up action recorded.

---

### Edge Cases

- A session sends no behaviour at all (API-only client, scripted call, blocked script, accessibility tool): the decision is based on the remaining signals and the action's risk tier, never an automatic allow on a high tier.
- Behaviour data arrives late, twice, out of order, or replayed from another session.
- Behaviour data is fabricated to look human (attacker level L4) and sent without any browser.
- A genuine user switches device, browser or network mid-session, or uses touch input.
- A user pastes a password or uses a password manager (no typing to observe).
- Many sessions from one source, or one account targeted from many sources.
- The platform, the AI reviewer, or the payment provider is down or slow.
- A user is banned while a withdrawal of theirs is in flight.
- A deletion request arrives while that user has an active session or open review case.
- An analyst overturns a block after its money-related consequences (holds) are already in place.
- What must NOT happen: a decision about one customer app's user being influenced by, or revealing, another app's data (subject to NC-001); the AI reviewer lifting a ban; money recorded twice; a balance going negative.

## Requirements *(mandatory)*

### Functional Requirements

**Integration and tenancy**
- **FR-001**: The platform MUST let a platform admin register a customer app and issue it credentials that can be rotated and revoked.
- **FR-002**: A customer app MUST be able to declare its sensitive actions and give each a risk tier that sets its behaviour when the platform cannot decide in time.
- **FR-003**: The platform MUST return allow, challenge or block for a decision request, with machine-readable reasons and a decision identifier.
- **FR-004**: Decision requests MUST be idempotent per request identifier.
- **FR-005**: The platform MUST NOT let one customer app read or affect another app's sessions, users, decisions or data, except as decided in NC-001.
- **FR-006**: The integration contract MUST be published and versioned; a breaking change MUST be detectable before release.

**Detection and decisions**
- **FR-007**: The platform MUST detect automated sessions at the five attacker levels defined below.
- **FR-008**: The platform MUST assess whether a session behaves like the account's owner once enough history exists, and treat the result as a risk signal, not proof.
- **FR-009**: Every decision MUST record the evidence, reasons, and versions of the models and policies that produced it, so it can be reproduced.
- **FR-010**: Only signals that are near-certain may block outright; all others MUST add to risk, leading to challenge or block through the combined assessment.
- **FR-011**: The platform MUST support step-up verification when the decision is challenge, as decided in NC-002, including an accessible alternative (US7-4).
- **FR-012**: Behavioural models MUST learn only from sessions that passed verification, and every model change MUST be versioned and reversible.
- **FR-013**: Bans MUST have an expiry, MUST be liftable only by an analyst, and every ban and lift MUST be recorded with who and why.

**Review**
- **FR-014**: Flagged decisions MUST reach an analyst queue with evidence, reasons and an AI recommendation that cites existing policies.
- **FR-015**: The AI reviewer MUST be able only to confirm, escalate or recommend; it MUST NOT lift a block or change a decision on its own.
- **FR-016**: Content in decision records that originates from end users or their devices MUST NOT be able to change review outcomes.
- **FR-017**: No flagged decision may be dropped because of load or an unavailable reviewer; review is delayed, never skipped.
- **FR-018**: Analyst verdicts MUST be kept as labelled examples.

**Demo marketplace**
- **FR-019**: Buyers MUST be able to pay for listings through a payment provider in test mode, and sellers MUST accumulate a balance net of the platform fee.
- **FR-020**: Every movement of money MUST be recorded as balanced entries; balances MUST be derived from those entries and MUST NOT go negative.
- **FR-021**: Payment notifications MUST be processed exactly once in effect, regardless of duplicates or order.
- **FR-022**: Sellers MUST be able to add payout destinations; a new destination MUST have a cooling-off period before payouts to it.
- **FR-023**: Changing a payout destination and withdrawing MUST be sensitive actions protected by the platform.
- **FR-024**: Withdrawals above a review threshold MUST wait for approval by a marketplace operator who is not the account owner.
- **FR-025**: Login and signup MUST be sensitive actions protected by the platform.
- **FR-026**: The marketplace's records MUST reconcile with the payment provider's, and any mismatch MUST be reported.

**Privacy**
- **FR-027**: Behaviour collection MUST NOT capture typed characters.
- **FR-028**: Behavioural data MUST be deleted after the retention period, and on an end user's deletion request.

**Measurement and operations**
- **FR-029**: The red-team suite MUST cover login, signup and the account-takeover journey at all five attacker levels.
- **FR-030**: The evaluation MUST be reproducible and MUST run as a gate before changes to detection or review are merged.
- **FR-031**: Every request across the platform and the demo app MUST be traceable end to end by one identifier.
- **FR-032**: The platform MUST keep an inventory of every secret, where it is used and who owns it, with a rotation runbook.
- **FR-033**: Changes MUST NOT reach production with known high or critical vulnerabilities or committed secrets.

### Key Entities

- **Customer app (tenant)**: an integrating app; its credentials, sensitive actions and risk tiers.
- **End user**: a person known to one customer app by a pseudonymous identifier.
- **Session**: one end user's visit, with its behaviour stream and running assessment.
- **Behaviour sample**: timings and movements from a session; never content.
- **Behavioural profile**: what the platform has learned about one end user's normal behaviour, versioned.
- **Decision**: the outcome for one sensitive action: verdict, reasons, evidence, versions, latency.
- **Ban**: a restriction on an end user, with scope, expiry, origin and lift history.
- **Review case**: a flagged decision, the AI recommendation, and the analyst's verdict.
- **Policy**: a rule the reviewer cites, with an identifier and version.
- **Marketplace**: buyer, seller, listing, payment, refund, ledger entry, balance, payout destination, withdrawal, operator approval.

### Definitions and Decisions

| Metric or rule | Definition used | Source |
|---|---|---|
| Attacker levels | **L0** fixed timing, no mouse movement; **L1** randomised keystroke timing; **L2** L1 plus human-like curved mouse paths; **L3** replays of recorded genuine human sessions; **L4** fabricated behaviour sent directly, without a browser | DEF-001, [knowledge-base.md](../../knowledge-base.md) |
| Detection rate | Share of automated sessions at a level that are challenged or blocked before the protected action completes | DEF-002, [knowledge-base.md](../../knowledge-base.md) |
| False rejection rate | Share of genuine sessions' sensitive actions that are challenged (friction rate) or blocked (false block rate); reported separately | DEF-003, [knowledge-base.md](../../knowledge-base.md) |
| Time to detect | Time and number of actions from a session's start to its first challenge or block | DEF-004, [knowledge-base.md](../../knowledge-base.md) |
| Blast radius | Value moved out and actions completed by an attack before it is stopped | DEF-005, [knowledge-base.md](../../knowledge-base.md) |
| Decision latency | Time inside the platform from receiving a decision request to returning it | DEF-006, [knowledge-base.md](../../knowledge-base.md) |
| Five capabilities | Prevent, Detect, Contain, Recover, Learn, each measured for protected apps and for the platform itself | DEF-007, [knowledge-base.md](../../knowledge-base.md) |

## Success Criteria *(mandatory)*

Targets set 2026-12-16; none measured yet. Detection and rejection targets are provisional until the v1 baseline is measured (see Assumptions).

### Measurable Outcomes

- **SC-001 (Prevent, protected apps)**: in the account-takeover journey at every attacker level, no value leaves the platform.
- **SC-002 (Detect, protected apps)**: detection rate ≥ 99% at L0–L2, ≥ 90% at L3, and reported (no target yet) at L4.
- **SC-003**: friction rate ≤ 5% and false block rate ≤ 0.5% of genuine sessions' sensitive actions.
- **SC-004**: v2 beats v1 on detection at an equal or lower false rejection rate, on the same dataset.
- **SC-005**: median time to detect an automated session ≤ 2 sensitive actions.
- **SC-006**: decision latency p95 ≤ 100 ms and p99 ≤ 250 ms at 250 concurrent sessions, measured by load test.
- **SC-007**: the AI reviewer's recommendations agree with analyst labels on ≥ 90% of a labelled set; the cost per review is reported.
- **SC-008**: 0 of the injection test cases change a review outcome.
- **SC-009**: 0 flagged decisions lost in a test where the reviewer is unavailable for an hour.
- **SC-010**: the ledger reconciles with the payment provider with 0 unexplained differences after the scripted correctness run.
- **SC-011 (Prevent, platform)**: 0 known high or critical vulnerabilities in production.
- **SC-012 (Detect, platform)**: a simulated attack on the platform raises an alert within 5 minutes.
- **SC-013 (Contain, platform)**: a compromised-component test reaches no other component's data.
- **SC-014 (Recover, platform)**: all secrets rotated in ≤ 15 minutes with 0 failed customer requests; a backup restore completes and is checked.
- **SC-015 (Learn)**: 100% of incidents and drills have a write-up and at least one follow-up issue.
- **SC-016**: no typed characters found in any stored or transmitted behaviour data for a test session; deletion requests complete within 24 hours.

## Open Questions

- **NC-001** [NEEDS CLARIFICATION: Does behavioural data stay strictly inside one customer app, or may the platform share anonymised bot signatures across apps? Recommended: profiles and decisions are strictly per app; only anonymised signatures of automated sessions (no end-user data) are shared platform-wide.]
- **NC-002** [NEEDS CLARIFICATION: When the decision is challenge, who performs step-up: only the platform's own typing challenge, or may the app satisfy it with its own factor (for example a passkey) and report the result? Recommended: both. The platform offers its typing challenge; the app may use its own factor and report the outcome, which also gives the accessible alternative in US7-4.]
- **NC-003** [NEEDS CLARIFICATION: Who are the analysts: the platform's own team reviewing every customer app, each app's own team seeing only its app, or both? Recommended: both, with platform analysts' access to an app's data logged and visible to that app.]

## Assumptions

- All payments run in the payment provider's test mode; no real money or card details are ever handled. The red-team suite attacks only the demo marketplace with the payment provider mocked; no automated attack traffic is sent to a real provider.
- Behaviour is collected from web browsers only; native mobile apps are out of scope and touch input gets the accessible alternative.
- Hosting uses free tiers, so availability is best effort and stated honestly; the system can be moved between hosts without code changes.
- 250 concurrent sessions is the free-tier target; a written capacity model shows how to scale beyond it.
- Detection and rejection targets (SC-002, SC-003) are provisional and will be revisited once the v1 baseline is measured (agent assumption; revisit at hand-off).
- Retention period: 30 days for behavioural data (agent assumption, from the design discussion; revisit at hand-off).
- Cooling-off period for new payout destinations and the withdrawal review threshold are configurable per app; demo defaults are 24 hours and an amount set in the plan (agent assumption).
- The demo marketplace's name is a working name to be chosen later; it must not imitate a real company.
- Genuine-session data comes from recordings by the developer and a small number of volunteers who consent; this limits how general the results are, and that limit is stated with every number.

## Out of Scope

- Malware on the user's device, insider attacks, and attackers controlling a real browser with genuinely human input (excluded by the developer, 2026-12-16).
- Real money, real card data, real identity verification or regulatory licensing.
- Native mobile apps and touch-based behavioural models.
- The treasury app from v1 (replaced by the demo marketplace, decided by the developer, 2026-12-16).
