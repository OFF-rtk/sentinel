# Spec quality self-check: 000-system

Agent self-check after `specify`, 2026-12-16. Not a human gate.

| Item | Result | Note |
|---|---|---|
| No implementation detail | Pass | No technologies named; "payment provider", "AI reviewer", "client" are roles. Threat levels describe attacker behaviour, not our implementation |
| Focused on user value | Pass | Each story has a "Why this priority" tied to an actor |
| Readable by a non-technical stakeholder | Pass | Purpose and stories in plain language; definitions table explains terms |
| Mandatory sections complete | Pass | Scenarios, requirements, success criteria present |
| Requirements testable and unambiguous | Pass with notes | FR-010 ("near-certain") is defined at plan level by the signals allowed to hard-block; the plan must list them |
| Success criteria measurable, technology-agnostic | Pass | All SC have numbers or 0/100% targets; SC-002/003 marked provisional |
| Every story has scenarios | Pass | US1–US8 each have 4–6 |
| Edge cases listed | Pass | 11, including must-not outcomes |
| Scope bounded | Pass | Out of Scope lists the excluded threats, real money, mobile, v1 treasury |
| Assumptions and dependencies listed | Pass | 9 assumptions; agent assumptions labelled |
| Every FR maps to a scenario | Pass with notes | FR-006 (contract versioning), FR-031 (tracing), FR-032 (secret inventory) are covered by US1/US8 independent tests rather than a single scenario |
| Markers ≤ 3 | Pass | NC-001 data sharing, NC-002 step-up contract, NC-003 analyst scope |
