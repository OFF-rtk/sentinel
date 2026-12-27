# What changed from the earlier planning

**"Kept" was checked** against the old spec, the old decisions and D-014, line by line, after a first version missed some.

The [planning of 2026-12-16 to 18](../../docs/history/v2-planning/README.md) was the starting point for the
[spec](spec.md) and the [design](../../docs/architecture/system-design.md). Where it disagrees with the decisions log, the
log wins. "v2 D-0xx" is a number in the old log. What is not listed was kept.

## Changed
| Earlier planning | Now | Why |
|---|---|---|
| Rebuild from scratch in a new repo | The existing code is reworked | D-008, D-015 |
| Measure before any other work (v2 D-010) | Security fixes, then the payouts app, then the baseline | D-024 |
| v1 against v2 | `v2.1`, `v2.1` with fixes, improved: three versions, same recordings | D-024 |
| Levels L0 to L4, where L3 is a replay and L4 is made-up data | L0 to L5 of the case study; made-up data is tested on its own | D-002, D-024 |
| "A real person at a real browser" is out of scope | In scope and measured (phase D, L5), as the hardest case | D-002; people emptied the accounts in 2022 |
| No money leaves, at any level (old SC-001) | The share of the balance protected is reported, and what the app's own rules stopped is counted apart | A promise without a number; the app's waiting period would hide what Sentinel did |
| Targets of 99% and 90% detection, and 2 actions until detection (old SC-002, SC-005) | Reported, with no target before the baseline | D-012, D-024 |
| Limits counted per action (old DEF-003) | Per session, new users included | Q5; D-027 speaks of users |
| A block stops the account until lifted | The session ends; the account and the device get stricter | Q3 |
| Low risk is allowed, high risk is held | Three rules per action: allow, own proof, hold | Q4 |
| Behaviour data for 30 days, nothing else said | A time for each kind of data; recordings apart | Q6; a 30-day limit would delete the data every later version is measured on |
| A separate login service for people and apps (v2 D-012, D-028) | Login in our own apps; apps use keys | D-019 |
| Models are trained offline only (v2 D-009) | The same for the "is this a human?" model; a user's own profile is built from their verified sessions, versioned | FR-014; a profile can't come from other people's data |
| A full buyer side: listings, checkout, refunds | One simple test checkout, so that money comes in; no refunds | D-003: the payouts dashboard is the point |
| Signup is a protected action | Left out of the payouts app; any app may still declare it | Not part of the 2022 attack |

## Dropped
| Dropped | Why |
|---|---|
| Separate gateway, telemetry stream, feature workers, challenge service, case service, model registry service | Their work stays, inside the engine and the auditor. Each would be one more thing to run and watch, on one laptop, with nothing gained yet (D-038) |
| Sharing anonymous bot patterns between apps (v2 D-023) | D-016 keeps each app's data apart; it needs many apps to be useful |
| A list of every secret with its owner (old FR-032) | Part of the M5 runbook for changing keys (US9) |
| Attack alert within 5 minutes, 15 minutes to change all keys, a write-up for every drill (old SC-012, SC-014, SC-015) | M5 sets its own operating numbers; SC-011 keeps the two that matter now |
| Matching records with the payment provider (old FR-026, SC-010) | Depends on the M2 question (test mode or mock). The entries must still add up (SC-010) |
| Movement data for near-copies in a separate index | It is a table in Postgres (design, section 4) |
| The list of entities | Section 4 of the design says where each kind of data lives |
| The five security capabilities as headings (v2 D-015) | The content is in US8 and US9; the headings decided nothing |

## Added
| New | Why |
|---|---|
| The connecting developer's own stories: quickstart, test mode, settings, replacing keys | D-016 |
| Asking before the app reveals whether a password was right (US2) | The 2022 attackers were testing passwords |
| A decision is tied to one action and its details (US3) | Otherwise an approval for 10 could be used for 10,000 |
| The app reports what happened next (FR-007) | Failed logins and confirmed fraud are only known to the app |
| The owner keeps access during a ban, with a second proof (US3) | D-027 |
| The payouts app's own second proof (FR-035) | Q2, Q3 and Q4 all depend on it (Q8) |
| Recordings that don't enforce decisions (FR-025) | Otherwise a stopped attack can't be measured to its end (Q9) |
| Characters of Sentinel's own challenge sentence may be sent (US8.2) | D-042, an exception to D-012 point 5 |
| Limits per app and session (FR-032) | One app must not slow another |
| Recording, consent and replay (US5, US8) | D-024 |

## Kept, but only visible in the details
| Kept | Where |
|---|---|
| Public typing and mouse data as a second benchmark (D-024) | FR-036, M3 |
| Kinds of bot kept out of tuning (D-014) | FR-037, M4 |
| The review is measured before its rework (D-024) | FR-038, M1 |
| Cost per review | SC-008 |
| Payment provider down | US7.6 |
| A plan for more than 250 sessions at once (D-014) | FR-039, M5 |

## The old open points
| v2 | Now |
|---|---|
| D-022 step-up | Q2 |
| D-023 sharing between apps | Settled by D-016: none |
| D-024 analysts | Q7 |
| D-025 stream, D-026 model storage, D-027 gateway | D-038: Postgres and Redis, which we already run |
| D-028 identity product | Settled by D-019: none |
