# Sentinel remaster: the full list of planned changes

**Status**: Green light from the developer (2026-12-27). Reordered the same day by D-024: the security fixes come
first, then the payouts app and the DraftKings attack, and the baseline is measured on those.
Each milestone still goes through spec → clarify → plan → issues before any code (`.claude/sdlc.md`), so details
can change there. Numbers in brackets are problem entries (`docs/journal/problems.md`), audit IDs
(the document is not in this repo; its findings are in `docs/journal/problems.md`) or decisions (`.claude/decisions.md`).

**Rules for every milestone**
- Today's engine is tagged `v2.1` before anything in `engine/` changes, so it can be measured later on the same
  recordings as every newer version (D-024).
- Detection is compared only on the same recorded sessions. After M3 has a baseline, no change to detection merges
  without before → after numbers (D-024, replacing D-011).
- Every PR that makes an architecture doc wrong updates it (`docs/architecture-docs.md`).
- Every milestone ends with the records updated and a post drafted (D-004 to D-006).

| # | Milestone | The post it gives |
|---|---|---|
| M0 | Foundation | "One repo, full history, a method" |
| M1 | Security fixes | "Fixing the holes my audit found" |
| M2a | The platform (D-041) | "Sentinel is now a product: another app can connect" |
| M2b | The payouts app | "Here's a marketplace using it" |
| M3 | **Baseline on the real attack** | **"I ran the 2022 DraftKings attack against my security engine. Here's what held."** |
| M4 | Detection improvements | "v2.1 vs v3 on the same attack" |
| M5 | Production run | "Deployed, load-tested, traced" |

---

## M0: Foundation (one repo, the method, a clean base)

**Repo and history**
1. ✅ Done 2026-12-27: created `OFF-rtk/sentinel` (public); an older private repo was renamed (D-021).
2. ✅ Done 2026-12-27 (D-022): imported the four repos, three with their git history and the bot without: `engine/` ← sentinel-core, `auditor/` ← sentinel-auditor,
   `attacks/` ← sentinel-bot, `legacy/vault-treasury/` ← vault-treasury (kept only until M2 replaces it).
3. ✅ Done 2026-12-27 (PR 8): **tagged the import as `v2.1`**, before any change to `engine/` or `auditor/` (D-024).
4. ✅ Done 2026-12-27 (PR 8): moved in the workspace records: `.claude/` (decisions, knowledge base, method),
   `docs/journal/` (problems, posts), the case study, the plan, and the recovered v2 spec and design (now
   `docs/history/v2-planning/`). The audit and `how-i-work.md` stay out.
5. ✅ One compose file for the whole system (fixes the clashing container names, X-1). Postgres, Redis and the engine:
   issue 3; the auditor and the dashboard: issue 4.

**Local database (D-017, D-018)**
6. ✅ Issues 3 and 4: Postgres (with `pgvector`) and Redis run as local containers in that compose file; nothing in development or
   CI touches Supabase or Upstash.
7. ✅ Issue 3: database schema as migrations in the repo, one schema and role per service; seed data for the demo.
8. ✅ Issues 3 (engine) and 4 (auditor): replace the Supabase client libraries with plain Postgres drivers: the engine's storage (`persistence/`), the
   auditor's API, and the auditor's policy search (Supabase RPC → pgvector query).
9. ✅ Issue 4 (D-046, polling): the dashboard's Supabase login and live feed are replaced (login per D-019; the live feed by server-sent events
   or polling).
10. ✅ Issues 3 and 4: everything reads `DATABASE_URL` and `REDIS_URL`, so deploying later is a configuration change.

**Clean-up that can't wait**
11. ✅ Done in the import (D-022): bot settings come from the environment.
12. ✅ Removed from history in the import (D-022). Issue 3: optional, added by hand with your own MaxMind key (P-005,
    D-030).
13. ✅ Issue 6: fixed the doc drift (D-1 to D-8): risk fusion described correctly, bug statuses, the Python version of each service, one version
    number for the engine (D-052). Whether the bug fixes work is still open (P-003).

**The method**
14. ✅ Built in issue 2 (D-028): `sentinel-sdlc` tooling adapted from OpsAgent's `opsagent-sdlc`: the skills (milestone, plan, sync, start, run,
    ask, fix, verify, plus review), the constitution, templates, the guard hook (no merging, no pushing to main, bot
    identity), the board helper and the citation check. Sessions as in D-023.
15. ✅ GitHub setup: labels, PR template, the board with the same Status columns as OpsAgent (`.claude/sdlc.md`, The
    board), branch protection, and OFF-rtk-bot as a collaborator.

**CI that doesn't need your accounts**
16. ✅ Issues 5 and 15 (D-050, D-051): unit tests plus integration tests against Redis and Postgres containers, instead of your live Upstash and
    Supabase. Lint and type checks. Required to pass before merge.

**The system spec and design**
17. ✅ Issue 7, approved 2026-12-27 (PR 12): rewrite `specs/000-system/spec.md` from the recovered v2 spec, updated for: Sentinel as a product any app
    connects to (D-016), the payouts dashboard (D-003), the DraftKings case (D-002), the measurement order (D-024),
    production grade (D-012).
18. ✅ Issue 7, approved 2026-12-27 (PR 12): the system design with diagrams, `docs/architecture/system-design.md`, and the
    decisions it needs (D-031 to D-043, all accepted; `specs/000-system/open-questions.md`).
19. ✅ `docs/architecture-docs.md` moved in: the map of every architecture doc and when it must be updated.
20. ✅ Posts live in `docs/journal/posts/<NNN>-<slug>/` (`post.md` + `media/`).

---

## Between M0 and M1: show the holes (D-025)

A separate session, started by the developer, runs security tests on the `v2.1` tag for P-007 to P-011. They are
expected to fail there. The results are the "before" half of the M1 post.

---

## M1: Security fixes (engine and auditor)

> The plan that is followed is [`specs/002-security-fixes/plan.md`](../specs/002-security-fixes/plan.md) (D-054 to D-060). It
> replaces items 21 to 28 where they differ (no signed batches, for example), and moves the auditor's AI (31, 32, 34 and 36) to M1b.
> The attack study behind it: [`attacks/security/`](../attacks/security/README.md).

Fixes that change what the engine sees (21, 23, 24, 28) are marked in their PRs, so M3 can show what they did to
detection by comparing `v2.1` with the fixed version.

**Engine**
21. Service-to-service authentication; the engine sits on a private network; CORS locked down (P-010, ML-6).
22. The app's backend creates every Sentinel session; the client can't pick its session id, IP or device id (V-7).
23. Signed, numbered telemetry batches with a per-session key and server nonce, client and server time cross-checked (P-012).
24. Session state updated atomically, stream and evaluate no longer overwrite each other (ML-1); idempotency returns
    the right response (ML-8).
25. Models: no `pickle` from the database (ML-7); loaded once per request and cached by version (ML-4); a learning
    lock that works across processes, or a storage design that doesn't rewrite a ~1 MB blob every few seconds
    (ML-10, H-001); debug printing off.
26. Handlers stop blocking the server on slow calls (ML-5).
27. A written fail-open or fail-closed rule per action risk tier, replacing today's accidental fail-open (ML-9).
28. Privacy: timing and key categories only, never the characters (P-004); 30-day expiry; delete-my-profile endpoint.
29. Every decision's audit entry records the model, policy and engine versions used.
30. A database schema and role per service; no service holds the master key (X-2). ✅ On the local stack since issue 3 (D-029).

**Auditor**
31. **First, the auditor's own baseline, on `v2.1`**: a hand-labelled set of 150–300 cases including hard ones;
    accuracy, cost, latency, the same verdict across 5 runs, and a prompt-injection suite (expected to fail, P-011).
    The auditor reads logs, not live sessions, so it can be measured before the payouts app exists.
32. Drop LangChain for a thin layer with validated structured output.
33. A deterministic policy engine decides; the LLM explains and recommends; **only a human lifts a ban** (P-011, A-1).
34. Attacker-controlled fields passed as escaped, delimited data; the injection suite's pass rate before → after.
35. A durable queue instead of dropping logs over the rate limit (A-2); fixes A-3, A-4, A-5.
36. Escalation from the small to the large model based on measurable signals, not the model's own confidence.

---

## M2: The platform and the payouts app

*Split in two (D-041): **M2a**, the platform (37 to 40), then **M2b**, the payouts app (41 to 47).*

**Sentinel as a product (D-016)**
37. Tenants: each connecting app has API keys, its own data kept apart, and its own settings (sensitive actions,
    strictness per action, fail-open or closed).
38. A browser SDK published as an npm package, and a server SDK for the app's backend.
39. Developer docs and a quickstart: "protect your first action in 15 minutes".
40. A second tiny demo page as tenant #2, to prove another app can connect.

**The payouts app (D-003), tenant #1**
41. A fictional marketplace: buyers pay in, sellers withdraw. Payment provider in test mode or mocked; bots only ever
    attack our own app with the provider mocked (D-014).
42. A double-entry ledger is the source of truth for balances; every money movement in one transaction with row
    locks and idempotency keys (P-008, V-4).
43. The DraftKings flow, each step checked by Sentinel: log in, add or change payout method, small verification
    deposit, withdraw, change account email.
44. Payout protections: a cooling-off period for new payout destinations, a review threshold for large withdrawals.
45. Server-side guards: one database client per request (P-007, V-1), account status enforced (P-009, V-3),
    step-up enforced on the server (V-2), sliding step-up timeout (V-6), clean logs (V-8), backend tests (V-11).
46. **Session recording built in**: with consent, every session's timing-only telemetry and the decisions taken are
    saved in a replayable format, for M3.
    With tests from the first day that the old app's holes (P-006 to P-009) aren't in it: #83, by 2027-01-08.
47. Retire `legacy/vault-treasury/`; archive the old repos with a link to the new one (*you* archive them).

**Holes to close before the first public version** (D-156), by 2027-01-15: many accounts fill the memory (#84), strangers keep staff out (#85), one visitor's large batches (#86), two apps that wait (#91), the 5 minutes after a proof (#93),
no speed limit while Redis is away (#95), and the old addresses, once the payouts app uses `/v1` (#97). [All of them](../engine/docs/threat-model.md#what-stays-with-a-date).

---

## M3: Baseline on the real attack

48. **Offline replay harness**: feeds recorded sessions straight into an engine version (fake Redis, in-memory model
    store, controllable clock), so `v2.1` and newer versions see exactly the same input, repeatably. Bot
    recordings run in CI; recordings of people, and what is made from them, only on the laptop (D-036).
49. **Attack scenario `dk-2022`** against the payouts app (`docs/case-study-draftkings-2022.md`):
    - phase A: credential-stuffing bots at L0 (today's bot), L1 (random timing) and L2 (timing tuned to human averages);
    - phase D: a different real human cashing out a victim's account (add payout method, small deposit, withdraw).
    Phases B (evasive bots, L3) and C (replays, L4) come in M4.
50. **Genuine sessions**: you and a few consenting volunteers use the payouts app normally; their sessions are the
    human side of every measurement. Plus the CMU Keystroke Benchmark and Balabit mouse data (licences checked) for
    numbers comparable with published research.
51. **Report, for `v2.1` and for `v2.1` with the M1 fixes**: genuine users wrongly challenged or blocked; attacks
    caught per phase and level at a fixed false-alarm rate; cash-outs stopped before the withdrawal completes;
    simulated balance protected; time and steps until an attacker is stopped; time for a new user to be trusted;
    error rate on the CMU benchmark.
52. **Ablation**: each signal switched off in turn. Settles whether the typing score works (P-003), whether the
    navigator signals ever fire (ML-2, P-013), and how often teleportation hits humans (ML-3).
53. **Speed**: a k6 load test of `/evaluate` through the payouts app.
54. Results saved in `eval/results/` with the commit and engine version; the case study's Results table gets its
    first numbers; README gets its first real numbers. **Baseline post.**

---

## M4: Detection improvements (each change kept only if the numbers improve on the same recordings)

55. Calibrated scoring: each signal turned into evidence on one scale and fused by a small model fitted on the
    recordings, replacing the hand-set weights.
56. Thresholds per action, chosen to hit the friction budget: ≤ 5% of genuine users challenged, ≤ 0.5% blocked.
57. Teleportation becomes evidence, not a hard block; keyboard-activated clicks ignored (ML-3). Navigator signals
    fixed or removed (ML-2). Hard blocks only from integrity failures.
58. Bot detection and identity split: one population "is this human?" model that works from the first session, and
    per-user identity only after enrolment.
59. Step-up challenges with random sentences and target positions, compared key pair by key pair with the user's profile.
60. Replay resistance: near-duplicate search across recorded sessions.
61. Population signals for credential stuffing: failed logins across many accounts, one behaviour across many
    sessions (DraftKings phase A).
62. Learning only from verified sessions; models trained offline, versioned, with rollback.
63. `dk-2022` phases B (L3: human-like mouse curves with tools like `ghost-cursor`) and C (L4: replays),
    behaviour data made up without a browser, and held-out bot families; 2–3 rounds of building a bot to beat the current detector.
    **Known holes with a date** (D-156), by 2027-02-19: honest movements that block (#87), a young model learns from a stranger (#88), made-up and replayed behaviour (#89), an impossible journey in small steps (#90),
    the owner's device made strict and the limit per user used up (#94). M3 measures #87 to #90 first, by 2027-01-29.
64. **Rerun `dk-2022` in full: `v2.1` → fixed → improved, on the same recordings.** Case study Results completed.

---

## M5: Production run

65. Deploy on a free tier, portable between hosts (Postgres to Supabase or another host, D-017): containers,
    infrastructure as code, database migrations.
66. Traces across all services (browser action → app → engine → queue → auditor), metrics dashboard, alerts.
67. Load test at 250 concurrent sessions; the decision speed target proven, not assumed.
68. Security in CI: dependency, code, secret and container scanning.
69. Runbooks: rotating every secret, restoring backups, each one drilled once.
    By 2027-03-12 (D-156): the dashboard's server alone can't act as an admin (#92), and an older signed model can't be put back (#96).
70. README rewritten around the results table, a short card for each model, an honest limitations section; the
    portfolio's Sentinel page updated.

---

## Decisions still needed (asked in the milestone where they matter)

| When | Question | Recommendation |
|---|---|---|
| M2 plan | Payment provider: Stripe test mode or a full mock | Stripe test mode for the real integration, a mock for bot runs |
| M3 plan | How many volunteers, and consent wording for recording | At least 5 people, timing-only data, a clear consent screen. Too few to show the 0.5% limit: see Q5 in `specs/000-system/open-questions.md` |
| M5 plan | Hosting provider | Decided by current free-tier limits, checked at the time |
