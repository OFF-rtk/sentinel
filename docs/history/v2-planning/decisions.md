# Decisions log: Sentinel v2

Every decision that shapes the system, with what was rejected and why. Newest last.
Some comparisons with v1 are held back in this copy (D-026 of the current log).
IDs are permanent: a decision is never renumbered or deleted. One that is replaced is marked
**Superseded by D-0xx**, and the new entry says what changed.

Status values: **Accepted** (decided), **Proposed** (recommended, waiting for the developer), **Open** (not yet decided).
"Decided by" names who made the call: "developer" means the project owner in chat; "agent" means a recommendation the developer has not yet confirmed.

| ID | Decision | Status |
|---|---|---|
| D-001 | Rebuild from scratch as v2; v1 frozen as the measured baseline | Accepted |
| D-002 | Sentinel is a multi-tenant platform; the demo app is tenant #1 | Accepted |
| D-003 | Demo app is a payments-in, payouts-out marketplace (test mode) | Accepted |
| D-004 | Threat scope: five attacker levels in, three threats out | Accepted |
| D-005 | Authority: engine decides, AI recommends, only humans lift bans | Accepted |
| D-006 | Three paths separated by latency: decision, telemetry, review | Accepted |
| D-007 | The app's backend creates every Sentinel session | Accepted |
| D-008 | Review = deterministic policy engine + LLM explainer | Accepted |
| D-009 | Models trained offline, versioned, loaded by version | Accepted |
| D-010 | Measure first: evaluation harness and red-team bots gate CI | Accepted |
| D-011 | A database schema and role per service | Accepted |
| D-012 | Self-hosted OIDC identity provider | Accepted |
| D-013 | Timing-only telemetry, 30-day retention, deletion on request | Accepted |
| D-014 | Concurrency target 250 sessions on free tier | Accepted |
| D-015 | Five capabilities (Prevent, Detect, Contain, Recover, Learn) as the security measure | Accepted |
| D-016 | Stack: keep languages and frameworks, change libraries and infra | Accepted |
| D-017 | No LangChain; provider SDK plus our own structured-output layer | Accepted |
| D-018 | Monorepo | Proposed |
| D-019 | Portable deployment on free tiers (k3s or compose) | Accepted (host open) |
| D-020 | SDLC: milestone → spec → issues → one PR per issue | Accepted |
| D-021 | Agents may push branches and open PRs; only the developer merges | Accepted |
| D-022 | Step-up: platform typing challenge or app's own factor | Proposed (NC-002) |
| D-023 | Data sharing across tenants: only anonymised bot signatures | Proposed (NC-001) |
| D-024 | Analysts: platform team and per-tenant teams, access logged | Proposed (NC-003) |
| D-025 | Stream technology | Open |
| D-026 | Model registry storage | Open |
| D-027 | Gateway: own component or ingress plus middleware | Open |
| D-028 | Identity provider product: Keycloak or Authentik | Open |

---

## D-001: Rebuild as v2; v1 is the baseline
- **Decided**: developer, 2026-12-16. **Status**: Accepted.
- **Decision**: build v2 from scratch in a new repo with a full agentic SDLC. v1 (five repos) is frozen and only changed to measure it.
- **Rejected**: patching v1 in place; reworking only the AI cores.
- **Why**: v1's flaws are architectural. A rebuild with v1 kept as a measured baseline gives the strongest story: "v1 scored X, v2 scores Y on the same data".

## D-002: A multi-tenant platform
- **Decided**: developer, 2026-12-16. **Status**: Accepted.
- **Decision**: any app can register, get credentials, embed the SDK and ask for decisions. The demo marketplace uses only the public contract, like any customer.
- **Rejected**: a feature built into one app (v1's shape).
- **Why**: it forces tenant authentication, data isolation and a versioned contract, which are the integration problems the project is meant to show.

## D-003: Payments marketplace as the demo app
- **Decided**: developer, 2026-12-16. **Status**: Accepted.
- **Decision**: buyers pay for listings; sellers accumulate a balance and withdraw to payout destinations. Test mode only. Double-entry ledger is the source of truth.
- **Rejected**: v1's treasury tool (internal, little bot traffic); a secrets manager (telemetry blind spot for CLI access; a home-made vault hurts a security portfolio). A secrets manager may come later as a second tenant.
- **Why**: real bot traffic at login and signup, and the account-takeover → change payout → withdraw pattern. Also brings webhooks, idempotency and reconciliation.
- **Constraints**: no real money or cards; red-team bots attack only our app, with the payment provider mocked.

## D-004: Threat scope
- **Decided**: developer, 2026-12-16. **Status**: Accepted.
- **In**: automated sessions at attacker levels L0–L4 (see DEF-001 in `knowledge-base.md`); account takeover, as a risk signal that triggers step-up.
- **Out**: malware on the user's device, insiders, attackers driving a real browser with genuinely human input.
- **Why**: saying what is not claimed makes the claims credible. Behaviour is a risk signal, not proof of identity.

## D-005: Who may decide what
- **Decided**: developer, 2026-12-16. **Status**: Accepted.
- **Decision**: the real-time engine decides allow, challenge or block. The AI reviewer may only confirm, escalate or recommend. Only a human analyst may lift a ban.

## D-006: Three paths separated by latency
- **Decided**: agent design, approved with the diagram (pending). **Status**: Accepted.
- **Decision**:
  - **Decision path** (synchronous, p95 ≤ 100 ms): reads prepared features, ban state and in-memory models only.
  - **Telemetry path** (asynchronous): batched, onto a stream, turned into features by workers.
  - **Review path** (asynchronous): decision events, policy engine, LLM explanation.
- **Rejected**: v1's shape, where a decision reloaded models from the database and did work inline.
- **Why**: v1's 300 ms flush on two streams at 1,000 sessions is ~6,700 requests/s, beyond a free-tier VM and Redis quota. Batching, precomputing and keeping slow work off the request path is what makes the latency target possible.

## D-007: The app's backend creates every session
- **Decided**: agent design, in the diagram. **Status**: Accepted.
- **Decision**: the app's server, with its secret credential, creates a Sentinel session and hands the browser a short-lived session token. Telemetry is accepted only with that token.
- **Why**: matches how commercial fraud vendors integrate.

## D-008: Review = policy engine + LLM explainer
- **Decided**: developer (via D-005) and agent design. **Status**: Accepted.
- **Decision**: a deterministic policy engine produces the outcome; the LLM writes the explanation as structured output that must cite existing policy IDs. A citation to a missing policy rejects the output and sends the case to an analyst. Routing uses measurable signals, not the model's self-reported confidence.
- **Why**: reproducible outcomes, testable against a labelled set; injection cannot change a decision.

## D-009: Offline, versioned models
- **Decided**: agent recommendation, accepted in the AI-engineering discussion. **Status**: Accepted.
- **Decision**: analyst-verified labels feed a training pipeline; models are published with versions to a registry; the Decision API loads a pinned version; every decision records it. Rollback = pin the previous version.

## D-010: Measure first
- **Decided**: developer, 2026-12-16. **Status**: Accepted.
- **Decision**: build the evaluation harness and red-team bots before reworking detection. Publish detection and false rejection per level, decision latency, the reviewer's accuracy, cost and injection resistance, v1 vs v2. The evaluation runs in CI and blocks regressions.
- **Why**: numbers are the headline result and the résumé line; every other change is judged against them.

## D-011: Schema and role per service
- **Decided**: agent design. **Status**: Accepted.
- **Decision**: each service owns its schema and connects with its own database role; services talk through APIs and events, not each other's tables. Service-to-service calls use least-privilege tokens.
- **Why**: the Contain capability: a stolen credential reaches one service's data only (SC-013).

## D-012: Self-hosted OIDC
- **Decided**: developer, 2026-12-16. **Status**: Accepted.
- **Decision**: one identity provider for marketplace user login, analyst and admin login, and customer-app authentication (OAuth client credentials).
- **Rejected**: Supabase Auth (faster, weaker infrastructure signal).
- **Why**: portfolio value; first-hand knowledge of OIDC flows, token lifetimes, rotation and scopes. Product choice is D-028.

## D-013: Privacy by design
- **Decided**: developer (timing-only) and agent assumption (30 days). **Status**: Accepted; retention period to revisit.
- **Decision**: the SDK sends key categories and timings, never characters. Challenge sentences are known in advance, so key pairs can still be compared by position. Behavioural data is deleted after 30 days and on an end user's request.
- **Why**: typing patterns used to recognise people are biometric data (GDPR, BIPA).

## D-014: 250 concurrent sessions on free tier
- **Decided**: developer, 2026-12-16. **Status**: Accepted.
- **Decision**: load-test target 250 concurrent sessions at p95 ≤ 100 ms; a written capacity model shows how to scale beyond.
- **Rejected**: 1,000 sessions (not credible on free hosting given the request rate in D-006).

## D-015: Five security capabilities
- **Decided**: developer, 2026-12-16. **Status**: Accepted.
- **Decision**: measure Prevent, Detect, Contain, Recover and Learn twice: for the apps Sentinel protects, and for the platform's own operation. See DEF-007 and SC-001…SC-016 in the system spec.

## D-016: Stack
- **Decided**: developer, 2026-12-16. **Status**: Accepted.
- **Decision**: Python + FastAPI + Pydantic for ML and review; NestJS for the marketplace API; Next.js for frontends; plain Postgres with in-repo migrations; Redis for fast state; OpenTelemetry; containers. Model family is chosen by evaluation, not fixed now.
- **Rejected**: changing languages (cost without signal); Supabase client libraries everywhere.

## D-017: No LangChain
- **Decided**: agent recommendation, accepted with the stack. **Status**: Accepted.
- **Decision**: call the LLM provider's SDK directly; our own thin layer for prompts, Pydantic-validated structured output, retries and cost logging.
- **Why**: every prompt, validation and retry is visible and explainable in an interview.

## D-018: Monorepo
- **Decided**: agent recommendation. **Status**: Proposed.
- **Decision**: one repository with workspaces per language; one CI with path filters; shared contracts.
- **Why**: a contract change and its consumers land in one PR; contract tests run on every change.

## D-019: Portable free-tier deployment
- **Decided**: developer, 2026-12-16. **Status**: Accepted; host open.
- **Decision**: containers plus infrastructure-as-code so the system can move between free hosts. k3s or compose, whichever gives fewer problems. Frontends on a free static host with previews.
- **Why**: free platforms change terms or misbehave; moving must not need code changes.

## D-020: SDLC
- **Decided**: developer, 2026-12-16. **Status**: Accepted.
- **Decision**: milestones → a spec per milestone (specify, clarify, checklist) → plan and decision records → issues → one PR per issue, reviewed by the developer. GitHub is the source of truth for state (issues, milestones, labels, PRs). Uses the stage skills and templates adapted from an existing kit, without its multi-person parts.
- **Rejected**: one PR per milestone (too large to review well).

## D-021: Agents' GitHub permissions (this project only)
- **Decided**: developer, 2026-12-16. **Status**: Accepted.
- **Decision**: agents may push feature branches, open PRs, and create and edit issues and labels on the OFF-rtk repository. Agents never merge, push to `main`, force-push, or change branch protection or secrets. Branch protection on `main` enforces this on the server.
- **Scope**: this personal project only.

## D-022: Step-up verification (NC-002)
- **Status**: Proposed. **Recommended**: both: the platform's typing challenge, or the app's own factor (for example a passkey) with the result reported back. Also provides the accessible alternative (US7-4).

## D-023: Data across tenants (NC-001)
- **Status**: Proposed. **Recommended**: profiles and decisions strictly per tenant; only anonymised signatures of automated sessions shared platform-wide.

## D-024: Who the analysts are (NC-003)
- **Status**: Proposed. **Recommended**: both platform analysts and per-tenant analysts; platform access to a tenant's data is logged and visible to that tenant.

## D-025: Stream technology
- **Status**: Open. **Options**: Redis Streams; a Postgres-based queue (pgmq). **Weigh**: free-tier command quotas (a polling consumer can exhaust Upstash's), delivery guarantees, operational load.

## D-026: Model registry storage
- **Status**: Open. **Options**: object storage with a metadata table; a table in Postgres.

## D-027: Gateway shape
- **Status**: Open. **Options**: a separate gateway service; the cluster ingress plus middleware in each service.

## D-028: Identity provider product
- **Status**: Open. **Options**: Keycloak; Authentik. **Weigh**: memory footprint on a free VM, client-credentials support, admin API.
