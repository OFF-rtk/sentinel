# Knowledge base: Sentinel v2

What an agent needs to know before working on this project. Decisions and their reasons are in
[decisions.md](decisions.md); this file covers what the project is, its vocabulary, where things
live and how work is done. If code and this file disagree, the code wins: fix this file in the same PR.

Last updated: 2026-12-16. No code has been written yet; everything below is design.

## What Sentinel is
A behavioural risk platform for startups that move money. It watches *how* a session behaves
(typing rhythm, mouse movement, navigation), decides at each sensitive action whether to **allow**,
**challenge** (step-up verification) or **block**, and gives analysts an explained, auditable record
of every decision. It is a risk signal and friction for attackers, layered on an app's own
authentication; it is not an authentication factor and does not prove identity (D-004).

The demo marketplace (working name, to be chosen; must not imitate a real company) is its first tenant
and the place where effectiveness is measured (D-003).

**Portfolio aim**: show AI engineering (measured, compared, controlled AI) and integration and
infrastructure work. The developer reviews every PR to be ready for interview questions.

## Actors
| Actor | Who | Uses |
|---|---|---|
| End user | Buyer or seller in a tenant app | Marketplace Web |
| Integrating app and developer | A tenant | SDK, gateway, public API |
| Marketplace operator | Demo app staff; approves held payouts | Marketplace Web |
| Security analyst | Reviews flagged decisions, bans and pardons | Sentinel Console |
| Platform admin | Onboards tenants, manages keys, analysts, policies | Sentinel Console |

## Components (from the system overview)
| Component | Responsibility | Path |
|---|---|---|
| Marketplace Web | Buyer/seller/operator UI; embeds the SDK | — |
| Marketplace API | Listings, payments, ledger, payouts, outbox; calls Sentinel | Decision (as a client) |
| Identity provider | OIDC login for people; client credentials for tenants | All |
| Platform gateway | TLS, tenant auth, rate limits, routing | Decision, telemetry |
| Ingest API | Accepts batched timing-only telemetry with a session token | Telemetry |
| Telemetry stream | Buffers telemetry between ingest and workers | Telemetry |
| Feature workers | Turn telemetry into per-session features | Telemetry |
| Session state | Fast store of features and ban cache | Decision reads, workers write |
| Decision API | Allow / challenge / block within the latency budget; step-up challenges | Decision |
| Model registry | Versioned models; Decision API loads a pinned version | Decision, offline |
| Decision event stream | Every decision published as an event | Review |
| Review service | Policy engine decides, LLM explains (structured output) | Review |
| Cases & bans | Audit log, bans with expiry, human-only lifts | Review |
| Sentinel DB | Postgres, one schema and role per service | All async |
| Sentinel Console | Analyst queue, verdicts, ban lifts, tenant admin | Review |
| Evaluation harness, red-team bots | Measure detection and false rejection; CI gate | Offline |
| Training pipeline | Labelled verdicts → new versioned model | Offline |

Diagram: [docs/architecture/system-overview.mmd](docs/architecture/system-overview.mmd)
(rendered page: [system-overview.html](docs/architecture/system-overview.html)).

## Rules every change must keep
- Nothing slow on the decision path: no LLM, database write or model load inside a decision request (D-006).
- The browser never creates a session; only a tenant's backend does (D-007).
- The AI never lifts a ban or changes a decision; only an analyst lifts a ban (D-005, D-008).
- No typed characters are collected, sent or stored (D-013).
- A service reads only its own schema (D-011).
- Models change only by publishing a new version; no online learning (D-009).
- Money: balances come from balanced ledger entries, never go negative, and webhooks are processed once in effect (FR-020, FR-021).
- Test mode only; red-team traffic never goes to a real payment provider (D-003).

## Definitions
Referenced by the system spec as DEF-###.

| ID | Term | Definition |
|---|---|---|
| DEF-001 | Attacker levels | **L0** fixed timing, no mouse movement; **L1** randomised keystroke timing; **L2** L1 plus human-like curved mouse paths; **L3** replays of recorded genuine human sessions; **L4** fabricated behaviour sent directly, without a browser |
| DEF-002 | Detection rate | Share of automated sessions at a level that are challenged or blocked before the protected action completes |
| DEF-003 | False rejection | Share of genuine sessions' sensitive actions that are challenged (**friction rate**) or blocked (**false block rate**), reported separately |
| DEF-004 | Time to detect | Time and number of sensitive actions from a session's start to its first challenge or block |
| DEF-005 | Blast radius | Value moved out and actions completed by an attack before it is stopped |
| DEF-006 | Decision latency | Time inside the platform from receiving a decision request to returning it |
| DEF-007 | Five capabilities | Prevent, Detect, Contain, Recover, Learn, each measured for protected apps and for the platform itself |

Other terms:
- **Tenant**: a customer app registered on the platform.
- **Sensitive action**: an action a tenant asks Sentinel about (login, signup, change payout destination, withdraw…), each with a **risk tier** that sets behaviour when Sentinel can't decide in time: low tiers fail open, high tiers are held.
- **Step-up**: extra verification after a challenge decision (see D-022).
- **Cooling-off period**: delay before payouts to a newly added payout destination (demo default 24 h).

## Where things live
| What | Where |
|---|---|
| System spec | `specs/000-system/spec.md` |
| Spec self-check | `specs/000-system/checklists/requirements.md` |
| Architecture | `docs/architecture/` |
| Decisions | `decisions.md` |

## How work is done (D-020, D-021)
1. A **milestone** gets a spec in `specs/<NNN-name>/` via specify → clarify → checklist.
2. Its **plan** holds the design and new decision records; decisions are added to `decisions.md`.
3. The plan is split into **GitHub issues** under that milestone.
4. Each issue: branch → tests first → implementation → **one PR**. The developer reviews and merges.
5. Agents may push branches and open PRs; never merge, push to `main` or force-push.
6. Never guess: an unknown that matters is a question for the developer; a reasonable default is written down as an assumption with its reason.

## Status (2026-12-16)
- Done: folder split (v1/v2), system spec drafted, system overview diagram drafted, decisions logged.
- Waiting on the developer: approval of the system diagram; answers to NC-001 to NC-003 (D-022 to D-024).
- Next: system plan with decision records for D-025 to D-028, then milestones and issues.
