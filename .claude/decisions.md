# Decisions log: Sentinel

Every decision that shapes the remaster, with what was rejected and why. IDs are permanent; a replaced decision is marked
**Superseded by D-0xx**. Status: **Accepted** (decided by the developer), **Proposed** (recommended, waiting for the
developer), **Open** (not decided).

| ID | Decision | Status |
|---|---|---|
| D-001 | Remaster Sentinel into a portfolio piece built on measured evidence | Accepted |
| D-002 | The 2022 DraftKings account takeover is the flagship case study | Accepted |
| D-003 | Replace vault-treasury with a fictional marketplace payouts dashboard | Accepted |
| D-004 | Record every decision, and every problem with how it was fixed | Accepted |
| D-005 | Keep a record of how the developer works, for the portfolio | Accepted |
| D-006 | Build in public: a LinkedIn and X draft for each milestone and notable problem | Accepted |
| D-007 | Spec-driven, GitHub-driven SDLC adapted from OpsAgent | Accepted |
| D-008 | Evolve the existing code, measured; rework the cores behind frozen contracts, no blank-page rewrite | Accepted |
| D-009 | Move into one new monorepo, keeping each repo's git history | Accepted |
| D-010 | Agents write to GitHub as OFF-rtk-bot, as in OpsAgent | Replaced by D-160 |
| D-011 | Measure first: the evaluation harness comes before any change to detection | Superseded by D-024 |
| D-012 | Production grade: Sentinel must do what it claims, and the host app must be secure around it | Accepted |
| D-013 | The 2026-12-16 audit's findings are the remaster's bug list | Accepted |
| D-014 | Carry forward the 2026-12-16/17 planning decisions | Accepted |
| D-015 | The 2026-12-16 "rebuild from scratch" direction | Superseded by D-008 |
| D-016 | Sentinel is a product any app can connect to; the payouts demo is its first customer | Accepted |
| D-017 | The database is a local Postgres container now; deployed separately later | Accepted |
| D-018 | Redis also runs as a local container | Accepted |
| D-019 | Login handled inside our own apps on our Postgres, not a hosted auth service | Accepted |
| D-020 | Agents review the code; the developer QAs and tests; one PR per feature-sized issue | Accepted |
| D-021 | The new repo is `OFF-rtk/sentinel` (public); an older private repo was renamed | Accepted |
| D-022 | How the repos were imported, and the one bootstrap push to `main` | Accepted |
| D-023 | Sessions: a coordinator, one developer session per issue, a reviewer session, a posts session | Accepted |
| D-024 | Measure on the real app: security fixes, then the payouts app and DraftKings attack, then the baseline; `v2.1` kept for comparison | Accepted |
| D-025 | Show each security hole with a failing test on `v2.1`, after M0 and before the M1 fixes | Accepted |
| D-026 | Details of unfixed holes, and `how-i-work.md`, stay out of the public repo for now | Partly superseded by D-053 |
| D-027 | At most 5% of genuine users challenged and 0.5% blocked | Accepted |
| D-028 | Method tooling: the `sentinel-sdlc` plugin, a guard that only covers this repo, and a board without automation | Accepted |
| D-029 | How the local stack and its database are set up | Accepted |
| D-030 | The location file is optional and added by hand | Accepted |
| D-031 | Connecting apps get a new versioned contract; the v2.1 formats stay for replay | Accepted |
| D-032 | Step-up: Sentinel's typing challenge or the app's own second proof | Accepted |
| D-033 | A block stops the session; the account and the device only get stricter | Accepted |
| D-034 | A rule per action for when Sentinel can't answer: allow, own proof, hold | Accepted |
| D-035 | The limits of D-027 are counted per genuine session, with the sample size | Accepted |
| D-036 | Keeping times, and volunteers' recordings never in the public repo | Accepted |
| D-037 | Analysts see only their apps; the platform admin sees all, recorded | Accepted |
| D-038 | Few services: engine, auditor, dashboard, Postgres and Redis | Accepted |
| D-039 | The payouts app's second proof: a one-time code from an authenticator app, passkeys later | Accepted |
| D-040 | While recording, decisions are saved and not enforced | Accepted |
| D-041 | Split M2: the platform first (M2a), then the payouts app (M2b) | Accepted |
| D-042 | Typed characters may be sent for Sentinel's own challenge sentence only, checked and never stored | Accepted |
| D-043 | Before a change of payout method or account email, only the app's own second proof counts | Accepted |
| D-045 | New audit records wait for the auditor in a queue in Postgres | Accepted |
| D-046 | The dashboard's own login (Better Auth) and a live feed that asks every 2 seconds | Accepted |
| D-050 | What the checks on every pull request are | Accepted |
| D-051 | The checks for the auditor and the dashboard | Accepted |
| D-052 | The engine's version number is 2.1.0, written once | Accepted |
| D-053 | Unfixed holes may be named in the public repo | Accepted |
| D-054 | M1, then M1b (the auditor's AI), M2a, M2b, a first public version, then the security post | Accepted |
| D-055 | Only the app's backend calls the engine, with a key, and it starts every session | Accepted |
| D-056 | A device is known only after the app's own proof | Accepted |
| D-057 | Blocks are kept per session in Postgres, saved with their record | Accepted |
| D-058 | One sign that a genuine person can cause asks for proof, it never blocks | Accepted |
| D-059 | Not sure means CHALLENGE; no record means no answer | Accepted |
| D-060 | Until analysts can act (M2a), the auditor only recommends | Accepted |
| D-061 | The whole attack study is kept in the public repo, with a README.md and a RESULT.md | Accepted |
| D-062 | Typing goes on from one batch to the next; only times and keys that are not up yet are kept | Proposed |
| D-063 | What the engine refuses, and what it keeps of a key | Proposed |
| D-064 | How the app key, a session's owner and an answer's question are checked | Proposed |
| D-065 | What blocks, how long, what follows a device, and how records and limits work around a block | Proposed |
| D-066 | How a device becomes known, what strange typing is, and what a proof answers | Proposed |
| D-067 | How a review ends, in what order, and the login limit of a known browser | Proposed |
| D-068 | What the engine answers when a part is away, in what order it saves, and one request at a time per session | Proposed |
| D-069 | How the auditor's review is measured | Proposed |
| D-070 | What the auditor's AI gets, what it may answer, and which models | Proposed |
| D-072 | Which records are cleared without a review | Proposed |
| D-073 | A jump with clicks without movement asks for proof; a level or upright line is no robot's | Proposed |
| D-074 | How the auditor knows the engine's words, and when a first login on a new device needs no model | Proposed |
| D-080 | Behaviour goes from the page through the app's own server to Sentinel | Accepted |
| D-081 | While Postgres is down there is no decision; each app follows its no-answer rule | Proposed |
| D-082 | One database for all apps: every row names its app, and Postgres checks it a second time | Proposed |
| D-083 | Only the second demo app and published packages wait until after the first public version; typing challenge, admin screens and each app's analysts are built in M2a | Accepted |
| D-084 | The contract may change until an app that isn't ours uses it | Proposed |
| D-085 | Apps, keys and settings change through database functions, called by a command and later by screens (D-083), not through a second port of the engine. Differs from the system design | Proposed |
| D-086 | A person lifts a block through a database function; nobody makes one longer. Differs from the system design | Proposed |
| D-087 to D-090 | M2a's smaller choices: models, keys, deletion, ready-made code | Proposed |
| D-091 | How apps are kept apart: the app on every row and name, a transaction per statement, a copy of the keys | Proposed |
| D-094 to D-098 | The contract for apps, as built | Proposed |
| D-099 to D-101 | A lifted block: what the engine forgets, how long one can be lifted, what counts as a look and a verdict | Proposed |
| D-102 to D-105 | The ready-made code: the visit stays on the app's server, four words within 0.9 seconds, what counts as a secret in the page, how it is tested | Proposed |
| D-107 to D-109 | The typed sentence: only for what the app marks and never the login, no proof of anything later, compared and forgotten | Proposed |
| D-112 | After an outage, others wait up to 0.25 seconds for the one request that tries | Proposed |
| D-115 to D-117 | The admin's screens: database functions that check the login, no second list of settings, who changed what | Proposed |
| D-119 to D-123, D-128 | Data has an end: deleting a user, the hourly job, waiting records, the signing key, a list of what holds a user | Proposed |
| D-124 to D-127 | Each app's own analysts: the database looks up who asks, invitations by a link, who changes people, no number that counts all apps | Proposed |
| D-129 to D-131 | The dashboard loads only its own files: a number per page for scripts, styles inside pages allowed, the built pages tested in two browsers on every PR | Proposed |
| D-133 | Each app has a fixed part of the memory for sessions before a login; who was quiet longest ends first | Proposed |
| D-136 | A proof that is sent again ends only strikes from before its first try; the session counts all it ever got | Proposed |
| D-137 | An end for unused invitations, and one line about allowed actions that nobody reviewed | Proposed |
| D-140, D-141 | How to connect: a page from a copy of the docs, open to everybody; its console asks only what a real key can't | Proposed |
| D-145, D-146 | Whose record is reviewed next, and how many reviews by the AI an app gets | Proposed |
| D-150 to D-152 | The landing page: at `/welcome` beside the analysts' start page, its numbers from one table in the attack study, and a new look that the redesign can follow | Proposed |
| D-155 | Blocked sessions without a user end first when an app's part of the memory is full | Proposed |
| D-156 | Every hole that stays open has an issue and a target date | Accepted; the dates are the coordinator's |
| D-160 | Agents write to GitHub as a GitHub App, not as a second account | Accepted |

---

## D-001: Remaster for measured evidence
- **Decided**: developer, 2026-12-27. **Status**: Accepted.
- **Decision**: improve sentinel-core, sentinel-auditor and the demo app so the project shows real numbers from an
  evaluation harness, not only a demo video.
- **Why**: a review on 2026-12-27 found no measured detection, false-alarm or speed numbers in any repo; the only
  evidence is a demo against a bot with constant 50 ms typing (P-001).

## D-002: DraftKings 2022 as the flagship case study
- **Decided**: developer, 2026-12-27. **Status**: Accepted.
- **Decision**: rebuild the November 2022 DraftKings credential-stuffing and cash-out attack against Sentinel and report
  what it caught and missed. Doc: `docs/case-study-draftkings-2022.md`.
- **Rejected**: Twitter 2020 (internal admin tool; needs a different demo app); Coinbase 2021 and FBI payroll
  diversion as the main case (kept as supporting cases: less detail about the attack steps).
- **Why**: every login used a correct password, the cash-out steps are documented (add payment method, small deposit,
  withdraw everything), and it maps directly onto a payouts dashboard.

## D-003: A marketplace payouts dashboard replaces vault-treasury
- **Decided**: developer, 2026-12-27. **Status**: Accepted.
- **Decision**: a fictional dashboard where sellers or creators manage earnings: log in, add or change the payout
  method, verify it with a small deposit, withdraw, change the account email. Each sensitive action is checked by Sentinel.
- **Rejected**: keeping vault-treasury (corporate treasury isn't something startups build); an internal admin and
  support tool; a developer platform console (both credible, but neither fits the flagship case).
- **Constraint**: never uses a real company's name, branding or look.

## D-004: Decisions and problems are recorded as they happen
- **Decided**: developer, 2026-12-27. **Status**: Accepted.
- **Decision**: this file for decisions; `docs/journal/problems.md` for everything that goes wrong and how it was fixed.
- **Why**: the developer wants the story of the project, including mistakes, for the portfolio and interviews.

## D-005: Record how the developer works
- **Decided**: developer, 2026-12-27. **Status**: Accepted.
- **Decision**: `docs/journal/how-i-work.md` holds dated observations; the developer confirms each before it is used
  in the portfolio's "how I work" philosophy.

## D-006: Build in public
- **Decided**: developer, 2026-12-27. **Status**: Accepted.
- **Decision**: each milestone and each notable problem gets a LinkedIn draft and an X draft in `docs/journal/posts/`.
  Agents draft; the developer edits and posts.
- **Rule**: posts make no claim without a measured number.

## D-007: Spec-driven SDLC adapted from OpsAgent
- **Decided**: developer, 2026-12-27. **Status**: Accepted.
- **Decision**: milestone → spec → clarify → checklist → plan → issues → one PR per issue, reviewed and merged by the
  developer (`.claude/sdlc.md`). Ideas come from GitHub Spec Kit through OpsAgent's `opsagent-sdlc`.
- **Added for Sentinel**: an evaluation gate on every detection change, and the records in D-004 to D-006.

## D-008: Evolve the existing code, measured (no blank-page rewrite)
- **Proposed**: agent, 2026-12-27. **Decided**: developer, 2026-12-27. **Status**: Accepted.
- **Decision**: keep the existing engine and build the evaluation harness around it first. Measure version 2.1 as the
  baseline, then change parts one at a time, each with before → after numbers. Only the demo app is built new (D-003).
- **Clarified with D-012** (same day): "in place" is not "small patches". The parts the 2026-12-16 audit judged
  unsound are **reworked**, behind frozen contracts (the `/stream/*` and `/evaluate` request and response formats,
  the audit log format), so the demo, the bots and the dashboard keep working while the insides change:
  - sentinel-core's decision logic and learning (`core/orchestrator.py`, fusion, online learning): rework.
  - sentinel-core's shell (API, schemas, feature processors, physics model, storage): improve.
  - the auditor's agent pipeline: rework (it is small, and its flaw is architectural: the LLM can lift bans).
  - the auditor's dashboard, webhook and tracing: improve.
  Each rework lands only after its baseline is measured.
- **Changed later**: D-031 adds a second, published contract for connecting apps from M2, and the `/stream/*` and
  `/evaluate` formats stay as they are. D-024 sets the order: the baseline comes in M3.
- **Rejected**: a full rewrite. It would throw away ~8,000 working, tested lines and the live demo, take weeks before
  anything works again, and leave no "before" number, so no improvement could be shown.
- **Why**: "v2.1 caught X%, after these changes Y%" is the strongest portfolio story, and it only exists if the old
  version is measured before it changes.

## D-009: One monorepo, history kept
- **Proposed**: agent, 2026-12-27. **Decided**: developer, 2026-12-27. **Status**: Accepted.
- **Confirmed** 2026-12-27: `OFF-rtk/sentinel`, public (D-021).
- **Decision**: a new repo `sentinel` with `engine/` (from sentinel-core), `auditor/`, `sdk/` (the browser code as a
  package), `demo/` (payouts dashboard), `eval/` (harness, datasets, attack ladder, from sentinel-bot) and `docs/`
  (specs, decisions, journal, case study). Existing repos are imported with their git history, then archived with a
  pointer to the new repo.
- **Rejected**: keeping 4 separate repos (records, specs and the case study would be split across them, and one change
  often touches the engine, SDK and demo together); a fresh repo without history (loses the record of earlier work).
- **Why**: one link for reviewers, one CI, one place for the records.

## D-010: Bot account for agent writes
- **Proposed**: agent, 2026-12-27. **Decided**: developer, 2026-12-27. **Status**: Accepted.
- **Decision**: agents write to GitHub as OFF-rtk-bot, as in OpsAgent (its `sdlc.md` → Identities), so the developer
  can approve and merge their PRs as OFF-rtk. The bot needs write access to the new repo; the developer adds it.

## D-011: Measure first
- **Proposed**: agent, 2026-12-27. **Decided**: developer, 2026-12-27. **Status**: Superseded by D-024 (same day).
- **Decision**: milestone 1 is the offline evaluation harness and the baseline numbers for version 2.1. No detection
  code changes before it, except fixes the harness itself needs.
- **Why**: without a baseline, no later change can be shown to be an improvement.

## D-012: Production grade
- **Decided**: developer, 2026-12-27 ("make this production level… I want it to be able to do what it sets out to
  do"). **Status**: Accepted.
- **Decision**: a claim is made only when Sentinel does it, measured; and the app around Sentinel must not have holes
  bigger than the ones Sentinel closes. Concretely, "production grade" means:
  1. **Claims match evidence**: every README and case-study claim is backed by a result from the harness (D-011).
  2. **The host app is secure on its own**: each request runs as its own user, money moves atomically with balance
     checks, account status and step-up are enforced on the server, dual control on large payouts.
  3. **Sentinel is secure itself**: service-to-service authentication, no anonymous access to ban or train,
     atomic session state, models versioned and rollback-able, learning only from verified samples.
  4. **The AI has least privilege**: the auditor can confirm, escalate or recommend; only a human lifts a ban;
     structured, validated output; tested against prompt injection.
  5. **Privacy**: timing and key categories only, never the characters typed; data expires; a profile can be deleted.
     One exception, for Sentinel's own challenge sentence: D-042.
  6. **Runs like production**: an explicit fail-open or fail-closed rule per action, timeouts and retries, logs and
     traces across services, latency proven by a load test, CI with tests and the eval gate, reproducible deploys.
- **Why**: the 2026-12-16 audit found that the integration around Sentinel had bigger holes than anything Sentinel
  stops (P-006 to P-012).

## D-013: The audit's findings are the bug list
- **Decided**: developer, 2026-12-27. **Status**: Accepted.
- **Decision**: the 2026-12-16 audit (31 defects plus 8 doc/code mismatches) is
  imported into `docs/journal/problems.md`. Each finding is re-checked against the code before it becomes an issue.
- **Resolved 2026-12-27**: the full audit was recovered. The document itself is not in this repo;
  its findings are tracked in the table at the end of `docs/journal/problems.md`.

## D-014: Earlier planning decisions carried forward
- **Decided**: developer, 2026-12-16 and 2026-12-17, in the session that planned a Sentinel v2. **Status**: Accepted,
  to be re-confirmed in the system spec where marked.
- **Carried forward**:
  - **Demo domain**: a payments-in, payouts-out marketplace (decided 2026-12-16; the same direction as D-003).
    Test mode only; bots attack our own app with a mocked payment provider; a double-entry ledger is the source
    of truth for balances.
  - **Identity**: run our own OIDC provider rather than Supabase Auth (2026-12-16). *Re-confirm*: it adds a lot of
    work to a now measurement-first plan.
  - **Deployment**: portable, on free tiers, built so hosts can be swapped (2026-12-16).
  - **One PR per issue** (2026-12-16; same as D-007).
  - **Stack**: keep Python/FastAPI for ML, NestJS and Next.js for the app; drop LangChain in the auditor for a thin
    layer with validated structured output (proposed 2026-12-16).
  - **Detection direction** (2026-12-17, the developer: "I like what you're saying"): layered signals (automation
    integrity, input physics, interaction behaviour, telemetry integrity with signed numbered batches, replay
    resistance with randomised challenges, population signals for credential stuffing, per-user identity);
    hard blocks only from integrity failures; calibrated fusion; thresholds per action tuned to a friction budget
    (≤ 5% of genuine users challenged, ≤ 0.5% blocked); held-out bot families in evaluation. *Each piece is kept only
    if the harness shows it helps* (D-011).
- **Recovered 2026-12-27** and copied to `docs/history/v2-planning/`:
  the v2 decisions log (28 entries), the system spec (8 user stories), the system design diagram
  (`docs/architecture/system-overview.mmd` in that folder) and `sources.md`.
- **Also carried forward from the v2 log**, to re-confirm when the system spec is rewritten in M0:
  - Sentinel is a multi-tenant platform; the demo app is tenant #1 (v2 D-002).
  - Threat scope: five attacker levels in, three threats out (v2 D-004).
  - Engine decides, AI recommends, only humans lift bans (v2 D-005; same as D-012 point 4).
  - Three paths separated by latency: decision, telemetry, review (v2 D-006).
  - The app's backend creates every Sentinel session (v2 D-007).
  - Review is a deterministic policy engine plus an LLM explainer (v2 D-008).
  - Models trained offline, versioned, loaded by version (v2 D-009).
  - A database schema and role per service (v2 D-011).
  - Timing-only telemetry, 30-day retention, deletion on request (v2 D-013; same as D-012 point 5).
  - 250 concurrent sessions on the free tier, with a scaling plan (v2 D-014).
  - Prevent, Detect, Contain, Recover, Learn as the security measure (v2 D-015).
  - Still open there: step-up options, cross-tenant data sharing, analyst roles, stream technology, model registry,
    gateway, identity provider product (v2 D-022 to D-028).
- **Settled later**: identity by D-019, step-up by D-032, analysts by D-037, streams, model storage and gateway by D-038,
  keeping times by D-036, and the measuring order by D-024 (which replaced D-011). What had to be re-confirmed was
  confirmed with the system spec (PR 12, `specs/000-system/spec.md`, Assumptions).
- **Not carried forward**: v2 D-001 "rebuild from scratch" (see D-015). v2 D-018 monorepo is settled by D-009.

## D-015: "Rebuild from scratch" (2026-12-16)
- **Status**: Superseded by D-008 (developer, 2026-12-27).
- **Was**: rebuild every service from zero in a new `Sentinel_v2` repo, with v1 frozen as the baseline.
- **Why replaced**: measuring v1 first and then reworking its weak cores behind frozen contracts keeps a working
  system throughout and still gives the v1 → v2 comparison. The v2 planning documents stay useful as inputs (D-014).

## D-016: Sentinel is a product any app can connect to
- **Decided**: developer, 2026-12-27 ("the v2 decision for making Sentinel an actual product… where anyone can connect
  to it"); first decided 2026-12-16 as v2 D-002. **Status**: Accepted.
- **Decision**: Sentinel is a platform. Each connecting app (a "tenant") gets its own API keys, its own settings
  (which actions are sensitive, how strict each one is) and its own data, kept apart from every other app's. It
  integrates through a browser SDK and a server SDK. The payouts dashboard (D-003) is the first tenant; a second tiny
  page proves a different app can connect too.
- **Rejected**: a detector built only for one demo app (that is what vault-treasury was: tangled into the app, with
  shared keys and shared data).
- **Why**: a clean integration contract, tenant isolation and per-app settings are what make it a real product, and
  they are exactly the questions interviewers and founders ask.

## D-017: A local Postgres container, deployed later
- **Decided**: developer, 2026-12-27 ("switch out the database to a local container which I'll deploy later
  separately maybe to Supabase itself or some other place"). **Status**: Accepted.
- **Decision**: development, tests and CI use a Postgres container with the `pgvector` extension. Nothing depends on
  Supabase-only features, so deploying later to Supabase, Neon or any Postgres host only changes `DATABASE_URL`.
- **What changes**: the Supabase client libraries are replaced by plain Postgres drivers in
  `sentinel-core/persistence/` (`repository.py`, `model_store.py`, `audit_logger.py`), the auditor's API (`main.py`,
  `agents/intel.py`, `agents/utils.py`; policy search moves from Supabase's `match_documents` RPC to a pgvector query)
  and its dashboard (Supabase Auth and the Realtime live feed, `app/page.tsx:113`, are replaced). The schema lives in
  migrations in the repo, one schema and role per service (v2 D-011).
- **Rejected**: keeping hosted Supabase for development (tests depend on your account and the network; the free
  project pauses when idle); SQLite (behaves differently from Postgres and has no pgvector).
- **Memory**: one Postgres container uses roughly 100–200 MB, which fits the 16 GB machine.

## D-018: Redis as a local container too
- **Proposed**: agent, 2026-12-27. **Decided**: developer, 2026-12-27. **Status**: Accepted.
- **Decision**: Redis (session state, bans, rate limits) also runs as a local container instead of Upstash, for the
  same reasons as D-017; deployed later wherever the rest goes.

## D-019: Login inside our own apps
- **Proposed**: agent, 2026-12-27. **Decided**: developer, 2026-12-27. **Status**: Accepted. Passkeys come later.
- **Decision**: with no hosted Supabase, Supabase Auth goes too. The payouts app and the dashboard handle login
  themselves with a well-known auth library, storing users in our Postgres, with passkeys as the phishing-resistant
  option. Kept compatible with OIDC so a provider can be added later.
- **Rejected**: a self-hosted OIDC provider now (v2 D-012: Keycloak or Authentik). It is another heavy container
  (Keycloak alone can take around 1 GB of memory) and a lot of setup that doesn't help the measure-first story.
- **Re-confirm**: in the M0 system spec.

## D-020: Who reviews, and how big a PR is
- **Decided**: developer, 2026-12-27. **Status**: Accepted. Changes D-007's review step.
- **Decision**: agents write and review the code. The developer reads each PR's explanation, QAs and tests the change,
  then approves and merges. One PR per issue, but issues are whole features, about 4–8 per milestone, not
  30-minute pieces. PR descriptions still explain what changed, why, what was rejected and how to QA it.
- **Rejected**: one PR per milestone (a week of work landing at once, thousands of lines per review, one problem
  holding back everything); OpsAgent's small issues (more QA work than the developer needs, now that agents review).

## D-021: Repo name
- **Decided**: developer, 2026-12-27. **Status**: Accepted.
- **Decision**: the new repo is `OFF-rtk/sentinel`, created public on 2026-12-27. An older private repo was renamed.
- **Rejected**: a different name for the new repo; deleting the old repo (can't be undone).

## D-022: The import
- **Decided**: agent, 2026-12-27, under the developer's green light for M0. **Status**: Accepted.
- **What was done**:
  - sentinel-core → `engine/`, sentinel-auditor → `auditor/`, vault-treasury → `legacy/vault-treasury/`, each with its
    full history, rewritten into its folder with `git-filter-repo` on copies (the original repos are untouched).
  - The 63 MB GeoLite2 database was removed from every imported commit (P-005).
  - sentinel-bot → `attacks/`, imported as current files.
  - Before pushing, every history was scanned for keys, tokens, and connection strings: only
    placeholders were found.
  - These 5 commits were pushed straight to `main` as OFF-rtk, once, while the repo was empty and unprotected.
    Everything after this goes through branches and PRs.

## D-023: How the sessions are organised
- **Decided**: developer, 2026-12-27. **Status**: Accepted.
- **Decision**:
  - **Coordinator** ("Sentinel Remaster and Measurement"): plans milestones, specs and issues; starts the other
    sessions; sends PRs to the reviewer; tells the developer what is ready to QA. Writes no product code.
  - **Developer sessions**: one per issue, started by the coordinator as a background session in the app's hub
    (`claude --bg -w <issue>-<slug> -n "#<issue> <title>" "<brief>"`), each in its own worktree and branch, working
    as OFF-rtk-bot, ending when its PR is ready for review.
  - **Reviewer session**: started by the coordinator for each ready PR, named "Review #<pr> …". It reviews the diff
    against the issue, spec, plan, the architecture-docs rule and the records, posts its review on the PR as the
    bot, and reports back. The developer session fixes what it finds.
  - **Posts session**: opened by the developer, for deciding what to post and editing drafts. It only edits
    `docs/journal/posts/`.
  - The developer reads the PR explanation and the review, QAs and tests, then approves and merges (D-020).
- **Limits**: at most 2 developer sessions and 1 reviewer at once, so memory stays low on the 16 GB machine.
- **Rejected**: subagents inside the coordinator (they don't show up in the hub as sessions the developer can open).

## D-024: Measure on the real app, with `v2.1` kept for comparison
- **Proposed**: developer, 2026-12-27 ("if we are going to compare it should be based on the same thing"), refined
  with the agent. **Decided**: developer, 2026-12-27. **Status**: Accepted. Supersedes D-011.
- **Decision**: the order becomes M0 foundation → M1 security fixes → M2 platform and payouts app → **M3 baseline** →
  M4 detection improvements → M5 production run. The baseline is measured on the payouts app under the DraftKings
  attack, not on lab data, so every later version is compared on the same thing.
- **Amended** 2026-12-27 by D-041: M2 is split into M2a, the platform, and M2b, the payouts app. The order stays.
- **How the comparison stays fair**:
  1. **Tag `v2.1`** at the import, before anything in `engine/` or `auditor/` changes.
  2. **Record once, replay many times**: the attack runs and the genuine sessions on the payouts app are recorded,
     then replayed offline into each engine version. Same input every time, repeatable, runs in CI.
     *Changed by D-036*: recordings of people, and what is made from them, are replayed on the laptop only. The replay
     feeds the engine directly, so `v2.1` can be measured even though its request formats are older.
  3. **Three versions on the same recordings**: `v2.1` as it was, `v2.1` with the M1 security fixes (some fixes change
     what the engine sees), and the M4 improvements.
  4. **Real people**: the developer and a few consenting volunteers use the payouts app normally, so genuine users
     wrongly challenged can be measured. Public datasets (CMU keystrokes, Balabit mouse) stay as a second benchmark.
  5. **The auditor's baseline** is taken at the start of M1, before its rework, because it reads logs, not live
     sessions.
- **Rejected**: measuring first on public datasets and the old bot (D-011). Quicker numbers, but not on the system
  being improved, so the before and after wouldn't be on the same thing.
- **Cost**: the first detection numbers arrive after M2 instead of after about a week.
- **Why**: "I ran the 2022 DraftKings attack against my engine: here's what held" is the strongest baseline story,
  and a fair three-way comparison is only possible on fixed recordings.

## D-025: Show the hole before fixing it
- **Decided**: developer, 2026-12-27 ("see it exploited and then we would fix it"). **Status**: Accepted.
- **Decision**: between M0 and M1, a separate session started by the developer writes security tests that state what a
  secure system must do (P-007 to P-011). They run on `v2.1`, on this laptop only, with made-up data. A failure shows
  the hole is real; the same test passing after the M1 or M2 fix shows it is closed. The tests then stay in CI.
- **The developer writes the attack scripts themselves** (2026-12-27) and runs them locally in the same step; the
  results are recorded next to the test results. Agents write the tests and the fixes, not the scripts.
- **If a test passes on `v2.1`**: the finding may be wrong, and that is recorded too.
- **Not pushed until fixed**: the repo is public, so the failing tests stay local until their fix is ready.
  *Changed by D-053 and D-061*: the tests and their results are public, in `attacks/security/`.
- **Limit**: these are tests, not attack tools. Exploits are not written here.

## D-026: What stays local for now
- **Decided**: developer, 2026-12-27 (approved with the M0 plan). **Status**: superseded by D-053 for unfixed holes; still
  Accepted for `how-i-work.md`.
- **Decision**: the audit, P-007 to P-013, post 002 and any other text describing an unfixed hole stay out of the
  public repo for now; such text is replaced by "Details held back until fixed (D-026)".
  It returns when it is fixed or no longer applies. `how-i-work.md` stays local until the developer confirms it.
- **Why**: publishing an unfixed hole helps an attacker before it helps a reader.

## D-027: Limits for genuine users
- **Decided**: developer, 2026-12-27. **Status**: Accepted.
- **Decision**: at most 5% of genuine users may be challenged and at most 0.5% blocked. This replaces the 1% in the
  first draft of the case study and matches D-014. Revisited once M3 has real numbers.
- **Why**: a challenge is an extra check; a block locks out a real user, so blocking has the stricter limit.

## D-028: The method tooling
- **Proposed**: agent, 2026-12-27 (issue 2). **Decided**: developer, 2026-12-27, by merging PR 9. **Status**: Accepted.
- **Decision**: the `sentinel-sdlc` plugin, adapted from OpsAgent's `opsagent-sdlc`, plus a `review` skill (D-020). The
  choices that differ from OpsAgent:
  1. **The guard covers this repo, not the whole session.** It follows `cd` and `git -C`; another project's folder is left
     alone. What names `OFF-rtk/sentinel`, or reaches beyond one project (GraphQL, new repos), is checked from any
     folder. A folder it cannot tell counts as Sentinel.
  2. **Commits must carry the bot's name and email, and agents can't change who is signed in to `gh`.** Both go wrong
     silently, and a pushed commit can't be taken back.
  3. **Bash only.** OpsAgent also reads PowerShell; Sentinel is developed on Fedora.
  4. **No GitHub Actions for the board.** Sessions move the cards. The agent review happens in Testing, so QA holds only
     what is ready for the developer.
  5. **The board's number is one setting** (`config.json`), because the board does not exist yet.
- **Rejected**: using OpsAgent's plugin as it is (it writes to OpsAgent's repo and board); a guard for every folder (it
  would block normal work in other projects); a git hook (it would also stop the developer in their own terminal);
  separate files for project and session rules (two places to keep in step).
- **Why**: a rule in a document depends on every session remembering it. A hook does not.

## D-029: The local stack and its database
- **Proposed**: agent, 2026-12-27 (issue 3), within D-017 and D-018. **Decided**: developer, 2026-12-27.
  **Status**: Accepted.
- **Decision**:
  - **Postgres 18 with pgvector 1.0.0, Redis 8.12.2**, on ports 5433 and 6380, the engine on 8100. All open to this
    computer only, and different from OpsAgent's.
  - **Plain SQL files** applied by `db/migrate.py` (about 60 lines): each once, all or nothing, and an applied file may
    not change. *Rejected*: Alembic or another tool, which adds a second way to describe tables for a handful of files.
  - **`psycopg` with a small connection helper.** *Rejected*: `psycopg_pool`, because when the database is down it
    makes every call wait for its full time limit; the engine makes several calls per decision. An ORM: eight
    statements don't need one.
  - **Models stay base64 text**, as in v2.1. *Rejected for now*: bytes, a quarter smaller, but it changes the
    damaged-model checks in a milestone that must not change behaviour.
  - **User IDs are text**, not UUIDs. *Assumption*: the engine accepts any string, and no file says what the hosted
    table used.
  - **The three logins can't see each other's data**, except that the dashboard reads the audit log and the traces.
- **Why**: the smallest setup that builds from nothing, runs in CI, and can move to any Postgres host.

## D-030: The location file is optional, added by hand
- **Proposed**: agent, 2026-12-27 (issue 3). **Decided**: developer, 2026-12-27. **Status**: Accepted. Replaces the
  plan's "download at build time".
- **Decision**: the developer downloads GeoLite2 City with their own MaxMind key into `engine/assets/`, which git
  ignores. The engine starts without it and says so once.
- **Rejected**: downloading during the build. Every build, also in CI, would need the key, and the key could end up in
  the image.

## D-031 to D-041: The system design
- **Proposed**: agent, 2026-12-27 (issue 7). **Decided**: developer, 2026-12-27, passed on by the coordinator.
  **Status**: Accepted. D-038 was accepted with the design, by merging PR 12 (2026-12-27). The options, what
  changes with another answer, and the reasons are in
  [the open questions](../specs/000-system/open-questions.md): Q1 to Q7 are D-031 to D-037, Q8 to Q10 are D-039 to D-041.
- **D-031** refines D-008: `/stream/*` and `/evaluate` stay as they are, to replay recordings into `v2.1`. Connecting apps
  use a new, published contract from M2. *Rejected*: fitting a product into formats that may not change.
- **D-032** settles v2 D-022. Before money moves only the app's own proof counts, at least until M4 (confirmed by the
  developer, 2026-12-27). For the payouts app that is the code of D-039. *Extended by D-043*: also before a
  payout method or the account email changes. *Rejected*: only the typing challenge; only the app's own proof.
- **D-033**: after a block the device is treated more strictly, not blocked (confirmed by the developer, 2026-12-27).
  *Rejected*: blocking the whole account (the owner loses access as well); refusing the device (easily renewed,
  and shared computers suffer); only the session. Depends on D-039.
- **D-034**: login asks for the app's own proof, money waits, the rest is allowed; an app can change it. *Rejected*: one
  rule for everything.
- **D-035** makes D-027 measurable. *Rejected*: per action (flattering); per user (needs hundreds of people).
- **D-036**: behaviour 30 days, profiles 90 days after the last visit, decisions and reviews 90 days. Recordings
  stay on the developer's laptop, with at most one encrypted copy outside it (developer, 2026-12-27), until the project
  ends or the person withdraws; then both go. Agent assumptions: the laptop's own files are encrypted too, and what is
  made from a recording (level L4) is as private. *Rejected*: publishing them.
- **D-037** settles v2 D-024. *Rejected*: only the developer; only each app's own people.
- **D-038** settles v2 D-025 to D-027: waiting reviews and models live in Postgres, live state in Redis, and the engine
  checks app keys itself. It adds one shared mailbox table to the logins of D-029. *Rejected*: a message broker, a gateway
  and a model service, more to run than one laptop and one developer need. *Changes if* a speed test shows a need.
- **D-039** adds to D-019, which leaves passkeys for later. *Rejected*: a code by email; passkeys first; none.
- **D-040**: *Rejected*: enforcing, because a recording then ends where one version stopped it.
- **D-041** amends the order in D-024: M2 becomes M2a, the platform, then M2b, the payouts app. The names are the
  coordinator's, so that M3 to M5 keep their numbers. *Rejected*: one milestone of several weeks.
- Details around these answers, such as what an account without a second proof may do, are agent assumptions, marked in the
  spec and the open questions.

## D-042: Characters of Sentinel's own challenge sentence may be sent
- **Proposed**: agent, 2026-12-27 (issue 7). **Decided**: developer, 2026-12-27, passed on by the coordinator.
  **Status**: Accepted. An exception to D-012 point 5; everything else in that point stays.
- **Decision**: in Sentinel's typing challenge, the browser may send a typed character where it matches the sentence
  Sentinel shows. The engine checks it and never stores it. Any other character typed there is sent only as "wrong". In
  every field of an app, D-012 point 5 holds without exception.
- **Why**: the engine has to check that its sentence was typed. It wrote the sentence, so a matching character tells it
  nothing new about the person.
- **Rejected**: sending no characters (the engine would have to take the browser's word that the sentence was typed);
  sending everything typed there (someone may type something private into the wrong box).
- **Limit**: a bot that reads the page can send the right characters too. The check shows a fresh answer, not a human.

## D-043: Changes that prepare taking the money need the app's own second proof
- **Decided**: developer, 2026-12-27, passed on by the coordinator (issue 6). **Status**: Accepted. Extends D-032.
- **Decision**: when Sentinel asks for an extra check on adding or changing a payout method, or on changing the account
  email, only the app's own second proof counts, as for withdrawals. For the payouts app that is the code from the
  authenticator app (D-039). Someone who makes several of these changes together types the code once for all of them.
- **Why**: these steps move no money, but they prepare taking it. One code for several changes keeps the friction low.
- **Rejected**: Sentinel's typing challenge for these steps, as D-032 allowed until now.
- **Agent assumption**, not part of the decision: one code covers exactly the changes shown together and sent as one
  batch, not everything done in the next few minutes. Each change is still decided and used once, as the design says for
  an ALLOW. The M2b spec works out the details.

## D-045: New audit records wait in a queue in Postgres
- **Proposed**: agent, 2026-12-27 (issue 4), within D-017. **Decided**: developer, 2026-12-27, by merging
  PR 14. **Status**: Accepted. What is marked *Assumption* below stays the agent's, to overturn if wrong.
- **Decision**: a trigger copies every new audit record into `auditor.review_queue`. The auditor reviews them one by one.
  This replaces the hosted database's webhook, whose only caller was that database, so the webhook is removed.
- **Rejected**: the engine calling the auditor (the engine would have to know it and wait for it); a database extension
  that sends web requests (ties us to hosts that have it); letting the auditor read the engine's audit log (D-029 keeps
  the logins apart, and it would need to remember where it was).
- **Assumption**: every new record goes in, as the webhook's description said.
- **Assumption** (chosen by the coordinator in the review of PR 14; the developer can overturn it): a record leaves the
  queue only when its review has ended. A review cut off by a stop is done again after the restart. One that ended in an
  error counts as ended.
  - *How*: the auditor holds a lock on the row during the review, and the lock ends with its connection. *Rejected*: a
    "taken" mark, which needs a rule for when a mark is too old.
  - *Limit*: if the database connection breaks during a review, the lock is gone and the record can be reviewed a second
    time, by another auditor or by the same one.
  - *A stop between the outcome and the removal*: the record is looked at again. While the confirmed ban lasts, this adds
    no second strike. After it has expired, or when the stop falls inside setting the ban, a second strike is possible.
    A pardon is judged again too.
- **Why**: works on any Postgres, the engine is unchanged, and a record waits when the auditor is down.
- **Later**: this is what runs now. The mailbox in the system design (M2a) holds only flagged cases, and the engine adds
  them itself.
- **Without a Groq key** the auditor starts, sends nothing, and the trace of a flagged record says why it has no verdict.

## D-046: The dashboard's login and live feed
- **Proposed**: agent, 2026-12-27 (issue 4), within D-019. **Decided**: developer, 2026-12-27, by merging
  PR 14. **Status**: Accepted. What is marked *Assumption* below stays the agent's, to overturn if wrong.
- **Decision**:
  - **Better Auth** for the login: sessions and users in our Postgres, with passkeys and OIDC as add-ons for later.
    *Rejected*: Auth.js (its stable version has no own password login with sessions in a database, and its next version is
    still a beta); writing it ourselves (D-019 asks for a well-known library).
  - **No sign-up, no default password.** `scripts/set-password.mjs` makes a random one and shows it once.
    *Rejected*: a password in `.env.example` or the example data, which would be public.
  - **Sessions last 12 hours and are not extended.** *Assumption*: a working day. The live feed asks every 2 seconds, so an
    extending session would never end while a page is open.
  - **The live feed asks every 2 seconds.** *Rejected*: pushing over an open connection (Postgres notifications, a listener
    per server, reconnecting), more parts for a delay an analyst won't notice.
- **Why**: the browser only talks to the dashboard's own server, and nothing depends on a hosted service.

## D-050: The checks on every pull request
- **Proposed**: agent, 2026-12-27 (issue 5). **Decided**: developer, 2026-12-27, by merging PR 13. **Status**: Accepted.
- **Decision**: one workflow, `.github/workflows/checks.yml`, with four checks: **Engine tests**, **Method tests**, **Lint**
  and **Types**.
  - The tests use Postgres and Redis from `compose.yaml`, with passwords made during the run. *Rejected*: GitHub's own
    service containers, which need the images and settings written down a second time.
  - Lint (`ruff.toml`) looks for mistakes, not style. *Rejected*: all of ruff's default rules (367 findings, mostly
    style) and a formatter, which would rewrite most files while two issues are open.
  - Types (`engine/mypy.ini`) cover the engine's own code, not its tests.
  - Actions are named by commit, because a tag can be moved to other code.
- **`auditor/`** was left out while issue 4 rewrote it. D-051 added it.
- **Why**: a rule that a machine checks doesn't depend on a session remembering it (US2).

## D-051: The checks for the auditor and the dashboard
- **Proposed**: agent, 2026-12-27 (issue 15), adding to D-050. **Decided**: developer, 2026-12-27, by
  merging PR 16. **Status**: Accepted.
- **Decision**: two more checks, **Auditor** (type check and tests) and **Dashboard** (ESLint, TypeScript check and tests).
  The auditor's Python is linted by the check **Lint**, with the same rules as the engine.
  - They install the versions of the images: Python 3.13, the small PyTorch without graphics cards, Node.js 22. A test
    compares them. *Rejected*: building the images and testing inside them, which adds minutes and the embedding model to
    every PR, while the tests replace that model.
  - Downloads are kept between runs with GitHub's own `actions/cache`, until the list of packages changes. *Rejected*: a
    third-party action for it, one more party to trust. *Measured* (one run each, PR 16): getting and installing the packages
    took 7 seconds without and 9 with it for the auditor, 6 and 5 for the dashboard. So it saves about 480 MB of downloads
    per run from the package servers, not time.
  - What the tests and the type check need is in `auditor/api/requirements.dev.txt`, so that a laptop and GitHub install
    the same. *Rejected*: adding it to `requirements.txt`, which goes into the image.
- **Nothing new is ignored**: no extra lint rule is off and no line is excepted. As with the engine, the tests are linted but not
  type-checked.

## D-052: The engine's version number
- **Proposed**: agent, 2026-12-27 (issue 6). **Status**: Accepted, by merging PR 17 (2026-12-27).
- **Decision**: the number is **2.1.0**, written once in `engine/core/version.py`. `/health`, the API description, the
  navigator and the audit record read it from there. A test compares them, and the docs that name a version.
- **Agent assumption**: 2.1.0, because the audit record, `docs/api.md` and the roadmap already said so, the import is
  tagged `v2.1`, and M0 doesn't change detection. It goes up with the first change to what the engine does.
- **Rejected**: 2.0.0, which `/health` said (it would change the audit record, a frozen format); 2.2.0 for M0 (nothing in
  the decisions changed); taking the number from the git tag (the container has no git history).
- **Why**: the engine gave three numbers: 2.0.0, 2.1.0 and "v3.1" in the orchestrator's log.

## D-053: Unfixed holes may be named in the public repo
- **Decided**: developer, 2026-12-27, in chat: "we don't mind that the holes are listed publically leave them public they will be
  fixed someday then we will update the documentation". **Status**: Accepted. Supersedes D-026 for unfixed holes.
- **Decision**: specs, plans, issues, PRs and records may describe holes that are still open, with their numbers. The
  documentation is updated when a hole is fixed.
- **Unchanged**: secrets, passwords that may still work, personal data and notes about the developer stay out. `how-i-work.md` stays
  local (D-026).
- **Rejected**: neutral texts until the fix (D-026). Issues and specs then can't say what they are about.
- **Cost**: a stranger can read about a hole before it is fixed. Whether the old demo app is still online was not checked.

## D-054: The order up to the security post
- **Decided**: developer, 2026-12-27, in chat. **Status**: Accepted. Amends D-024 and D-041.
- **Decision**: M1 security fixes → M1b the auditor's AI → M2a → M2b → a first public version anyone can visit → the portfolio with all
  fixes, the new system design and a new recorded demo → the security post. M3 to M5 follow. Every confirmed hole is fixed before the post.
- **Changes**: hosting basics move forward from M5; the load test and full monitoring stay there. The auditor's baseline (D-024, point 5) is
  taken at the start of M1b, before its AI changes. The attack tests for M1 were written and run by an agent session at the
  developer's request (changes D-025); the holes of the old demo app became requirements for the payouts app and were not tested.
- **Added** by the developer, 2026-12-27: a step that redesigns the public pages, such as the auditor's dashboard, with the design skills
  installed on the developer's computer. *Placement proposed by the agent, not confirmed yet*: after M2b and before the first public
  version, for the dashboard (login, live feed, case page) and the payouts app together. M1, M2a and M2b still change what these pages
  show. It changes the look and the words, not what the pages may do, and gets its own plan.
- **Rejected**: posting first with three holes fixed.

## D-055 to D-060: How M1 fixes the holes
- **Proposed**: agent, 2026-12-27, with the plan in `specs/002-security-fixes/plan.md`. **Decided**:
  developer, 2026-12-27, by approving the plan. **Status**: Accepted.
- **D-055**: *Rejected*: browsers calling the engine with signed batches (a signature shows where events come from, not that a person made
  them; it comes with the browser package in M2a if needed); a login service in front (one more thing to run).
- **D-056**: *Rejected*: trust earned by using the account (that is the takeover); Sentinel's typing challenge (a stranger can type too); the
  field `mfa_status` (it says how someone logged in, not that they just proved themselves); trusting a new account's first device.
  *Cost*: one extra proof per new device.
- **D-057**: *Rejected*: Redis (a block and its record could then be saved one without the other); a ban on the account (D-033).
- **D-058**: covers clicks without movement, mouse jumps and impossible travel (a VPN). *Rejected*: dropping these signs, because bots cause
  them too. *Cost*: a simple bot is challenged first and blocked only when several signs agree.
- **D-059**: refines D-034 for the engine itself. *Rejected*: ALLOW on errors (today's behaviour in places); BLOCK on errors (locks everyone
  out when a part is down).
- **D-060**: *Rejected*: the AI confirming blocks but not lifting them (a wrong answer still locks someone out); asking the AI several times
  (it can be wrong several times).

## D-061: The attack study is kept in the public repo
- **Decided**: developer, 2026-12-27, in chat: every step, script and seeder the attack session used "must be committed or recorded somewhere on
  the repo with their setup and results in a README.md and a RESULT.md so that we don't lose this valuable research point on the project that
  can be shown publically". **Status**: Accepted.
- **Decision**: it lives in `attacks/security/`. Each fix adds its result after the fix to `RESULT.md`.
- **Recordings**: the tests use `engine/tests/assets/human_keyboard_recording.csv`, the developer's own, public since the import; they decided
  on 2026-12-27 that it may stay (PRIV-13). New recordings, and those of volunteers, stay out (D-036).
- **Corrected 2026-12-27**: this entry first said that the recording stays on the laptop. It was on `main` already.
- **How a fix shows** (agent, 2026-12-27): the tests fail while a hole is open, and `expected-failures.txt` lists which. A fix removes its
  lines. *Rejected*: marking them "expected to fail" in the code, as the plan first said, because the saved results then no longer look
  like what a reader sees.
- **Rejected**: only a summary (nobody could repeat it); a private folder (it can be lost, and can't be shown).

## D-062: How typing goes on from one batch to the next
- **Proposed**: agent, 2026-12-27 (issue 19), within the approved plan of M1. **Status**: Proposed; accepted when the PR is merged.
- **Decision**: the session keeps the times of the last 60 key presses, the keys still down, the last 100 events as "down", "correction" or "up",
  and the count of keystrokes. Keys that are up again are no longer kept.
- **Rejected**: keeping the raw events (a key press cut in two gives other windows, and typed characters stay in Redis longer); one window per 50
  keystrokes for every batch size (as few samples as small batches gave before, and against the plan).
- **Agent assumption**: a key that goes down again before it went up counts from its first key down, as on `v2.1`, and is forgotten after 50
  keystrokes. *Rejected*: counting it from the later one. That is truer when a key up got lost, but it changed 6 of 40 answers for typing in one
  batch, against 1. What counts as a complete key press is issue 20.
- **Cost**: users reach 50 windows sooner, and with them the strict typing model of P-039. Decisions change; the list is in
  `engine/tests/test_same_decisions.py`. Bots get further too, until issue 23: one on a person's account is never challenged in the fixed
  sessions, and 8 on new accounts are no longer blocked (P-054).

## D-063: What the engine refuses, and what it keeps of a key
- **Proposed**: agent, 2026-12-27 (issue 20), within the approved plan of M1. **Status**: Proposed; accepted when the PR is merged.
- **Decision**: limits on every text, list and number and on the whole body, all in `engine/docs/api.md`. Bad input gets 422, a body over 1 MB 413;
  nothing is stored, and the answer never repeats the input. *Rejected*: cutting texts short or removing characters (the record would then
  say something that was not sent).
- **Clock**: a typing score fades by the engine's clock. The client's times are used only as differences between two events.
- **Keys**: of a key only its times and "is a correction" are kept. While it is down, a keyed hash of session ID, keystroke number and key
  stands for it, with a random secret that lives only in the running engine. The session ID is in it because without it, whoever reads Redis could
  type every letter in sessions of their own and compare (found in the review of PR 33: 9 of 9 letters). *What is left*: reading Redis and also
  sending key ups into the victim's own session; since issue 21 a session takes events only with the app key and for its own user (D-064). *Rejected*: only a category (two letters held at once can't be told apart, so their times get mixed up); a plain
  hash (there are so few keys that it can be guessed); a stored secret (whoever reads Redis could read that too).
- **Complete key presses**: a typing window counts from 40 complete ones of its 50 keystrokes. *Agent assumption*: the one real recording has 44 to 49.
  It also changes decisions: a bot that leaves out key ups is no longer judged by its typing (P-041), and a held key that repeats no longer gives windows.
  In the reviewer's replay of 3 made-up people who hold Backspace for 2 seconds, 24 questions went from 12 ALLOW, 3 CHALLENGE and 9 BLOCK to 21, 3 and 0.
- **Cost**: a key held down while the engine restarts is not matched, so that one key press is lost. With several engine processes this would
  happen often; today there is one.

## D-064: How the app key, a session's owner and an answer's question are checked
- **Proposed**: agent, 2026-12-28 (issue 21), within the approved plan of M1 (D-055). **Status**: Proposed; accepted when the PR is merged.
- **The key**: `Authorization: Bearer <key>`, checked before the body is read, for every address but `/health`. The engine keeps only its SHA-256
  and compares hashes in constant time. It doesn't start with a missing key or one under 32 characters. *Rejected*: starting without a key
  and a warning (a forgotten setting would open the engine again); a slow password hash (the key is 24 random bytes, nobody can try them all).
- **The session**: its user and device are stored in the session itself, so they can't end at different times. 404 for a session nobody
  started, 403 for another user or device. *Rejected*: letting the app choose the ID (it could be guessed or used twice).
  This also closes what D-063 left: whoever reads Redis can't find a held key by sending key ups into the victim's session, because that needs
  the app key, which Redis doesn't hold. *What is left*: someone with the app key too. There is one key, so one app; keys per app come in M2a.
- **A question that leaves out the device of its session is refused.** *Rejected*: filling in the session's device. The record would then say
  something the app didn't. A session may be started without a device; how such a question is judged is issue 23.
- **The answer** is kept 60 seconds with a SHA-256 of the whole question, session and times included. Same: same answer. Different: 409.
  *Rejected*: comparing only action, amount and target (a field added later would be forgotten); judging the second question anew (the app
  would not notice its mistake).
- **Limits**: a banned user's questions count too, 10 a second per session. *Rejected*: a limit on new sessions. Counted per user, a thief
  could use up the owner's; counted per device, a thief names another device. Issue 22 limits what a blocked session records.
  So an app that starts very many sessions can still fill Redis (the rest of PRIV-22; closed for sessions before a login by D-133).
- **Redis away**: a question still gets CHALLENGE (D-059). A batch and a new session get 503, where a batch used to be lost with a 204.
- **Cost**: apps must change (they start sessions and send the key); the request formats of `v2.1` stay as they are (D-008). `/docs` can't be
  opened in a browser any more. A new setting in `.env`: run `bash scripts/create-env.sh` once.

## D-065: What blocks, how long, what follows a device, and how records and limits work around a block
- **Proposed**: agent, 2026-12-28 (issue 22), within the approved plan of M1 (D-057, D-058, D-059). **Status**: Proposed; accepted when the PR is
  merged. The numbers here are chosen, not measured; M3 can change them.
- **A block stops one session for an hour.** It is saved in `engine.blocks` in the same statement as its record, before the answer. The engine's
  login can't lengthen, shorten or delete one. *Rejected*: Redis (it forgets, and can't be written together with Postgres); two
  statements (a crash between them leaves one without the other); 5 minutes as before (that was short because it hit the whole account).
- **What blocks**: 3 strikes, a mouse stroke no hand makes, a forbidden action, or typing that contradicts the user on an unknown device. Clicks
  without movement, a cursor jump and impossible travel block only when two signs agree. An unknown device is missing proof, no sign.
  *Rejected*: only raising the limit of the sum (one strong sign plus an unknown device would still block).
- **On a known device, typing never blocks**: the typing model is too strict with its own user (P-039). *The price*: someone else, or a bot, on
  the owner's own device gets CHALLENGE where `v2.1` said BLOCK. A block returns when the model can tell them apart (M3, M4).
- **Strikes**: 2 for a BLOCK, 1 for a CHALLENGE with strange typing on an unknown device, 0.5 for skipped batches. None for missing proof:
  else three tries without typing are a block.
- **What follows a device** (user and device together): CHALLENGE instead of ALLOW, for 24 hours after a block and until the strikes of earlier
  sessions have faded. **Never a block**: only a session's own strikes block it. *Rejected*: following the user (the lockout again); following the
  device for all users (a shared computer); starting a new session with the old strikes, as this PR first did (its review showed the owner
  blocked by two sessions that named their device, P-062); starting it just below 3 (one more accident of the owner's own would block).
  *The price*: someone who starts new sessions is asked for proof each time, but blocked only for what the new one does.
  *Known limit*: someone logged in as the owner who also knows the device's name can make it strict.
- **Nothing in another session may block the owner** (US1/4). So a batch refused for the limit is no skipped batch, and a device that Redis
  dropped is looked up in Postgres. A strict device only turns ALLOW into CHALLENGE; the session's mode and trust stay, because they also set the limit
  for a BLOCK (the second review showed the owner's CHALLENGE become a BLOCK on a new laptop; since D-066 no risk alone blocks). What a session may still do to others is in D-066.
- **A jump of the cursor** is a step faster than 120 px/ms: the width of a 1,920-pixel screen in one frame of 16 ms. *Rejected*: 9 px/ms, the old
  rule's number (207 steps of our recording of a real person are faster; the fastest has 111).
- **Tries while blocked**: one answer and one record per 10 seconds, not for review; else a 429. *Rejected*: a record for each (one session could
  fill the log); answers without a record (D-059).
- **Limit per user**: 30 questions and 60 batches a second. It never refuses the first request of a session in a second. *Rejected*: a plain limit (a
  stranger with a few sessions could use it up and lock the owner out).
- **Refused requests (413, 422, 401, 403, 404) don't count** for a limit: they have no session that can be trusted, nothing is stored for them, and
  counting them would let someone use up another's limit.
- **A blocked session that ended is still blocked**: its questions get BLOCK, its batches 403, never a 404, because an app starts a new session after a
  404. The guide's client starts none after a BLOCK. *Rejected*: only telling apps so in the guide (one that forgets gets around the block).
- **Old bans** in Redis are never read any more. One that exists when the new version starts has no effect and expires by itself.
- **No record, no answer**: 503 when Postgres is away. The cost: the app needs its own rule for that case.

## D-066: How a device becomes known, what strange typing is, and what a proof answers
- **Proposed**: agent, 2026-12-28 (issue 23), within the approved plan of M1 (D-056, D-058). **Status**: Proposed; accepted when the PR is merged.
  Replaces in D-065: typing never blocks and gives no strike, on any device; it asks for proof. The numbers are chosen; M3 can change them.
- **Typing never blocks** (P-075): a real owner on a new phone or keyboard types differently. *Rejected*: a strike per strange answer on an unknown device, as this PR first did (a
  BLOCK at the fourth question). *The price*: a typing bot there gets CHALLENGE for ever and no BLOCK. It gets no ALLOW and teaches nothing.
- **A device is known only after `POST /sessions/{id}/proof`**, the first one of an account too. *Rejected*: trusting the first device (a thief may be
  first); trust as proof (PRIV-20); copying the devices known so far (remembered without proof, some a thief's). *The price*: everybody proves once per device.
- **A proof answers every CHALLENGE of its session for 5 minutes**, never a BLOCK: the app sends one code for several actions. *Rejected*: one
  action per proof (a code for each step); the whole session (someone who takes it over later is let in).
- **What the device itself causes stays answered for the session**: clicks without movement, unreadable typing, no input. Else a touch user is asked every 5 minutes.
- **Missing information asks for proof** (FR-007): unknown or no device, unreadable typing, no event at all. Mouse events without typing on a known device are
  fine (password managers), but earn no trust.
- **Strange typing is 20 windows in a row at 0.75 or more**, judged from 100 learned windows on. An owner's window is that high one time in four, so one says nothing.
  *Rejected, measured on one recording*: the highest score, fading (owner asked in 59% of questions); only the far tail (4%, but only 3% of others noticed);
  runs of 10 (owner 5%); weighing it by how much was typed (PRIV-35).
  The choice between 10 and 20 was made on the same recording that shows the result, so that result is no independent check. M3 has to give one.
  *Not taken, worth trying in M4*: comparing each feature with the owner's average noticed 90% of others and the owner never. It is a new detector, and one
  recording can't justify one.
- **Learning only after an ALLOW without a bad sign**, on a known device or in a proven session. Both models learn the same windows once; an open strange run
  waits; what was typed before a proof is dropped. *Rejected*: learning from challenged typing "to know the user sooner" (PRIV-24).
  *Known limit*: at the owner's proven device, a model under 100 windows learns from anyone (P-072).
- **The last place is kept per device for 25 hours, in Redis.** *Rejected*: per user (two devices in two places are no travel); Postgres (it is only a hint).
  *Rejected*: saving the place only with a proof (then nobody with a copied number would seem to travel once the owner's last proof is a day old).
- **Impossible travel asks for proof and never counts towards a BLOCK** (P-077). Replaces in D-065: it was one of the signs of which two block. An owner on a touch screen whose
  address moved has both signs in every login and could never type a code. *Rejected*: counting only a place that a proven session saved, as this PR did for a while (the
  owner's own place locks them out just the same). *The price*: a far-away stranger with a copied number who clicks without movement gets CHALLENGE, no BLOCK.
- **On a strict device, one code is enough for a login.** *Chosen for the developer by the coordinator, 2026-12-28; the developer has to confirm it*, because they want one code, typed
  once. Before: a code every 5 minutes, 10 an hour, for 24 hours. The device stays strict for every other login. *The price*: whoever takes over that login after the code is
  no longer asked every 5 minutes, but judged as on any known device; and a login proven before someone else's block isn't asked at all. A block of the login itself ends its proof. *Rejected*: lifting strict for the whole
  device after a code (the owner's code would let the stranger in too).
- **For the developer to choose: may a jump and clicks without movement still block together?** They are the last pair, and a person can cause both (P-078). *The other way*: they only ask
  for proof. The bot that does it then gets CHALLENGE for ever instead of a BLOCK, and its device isn't strict. The agent recommends that way. The same question, for M3: a cursor pushed
  along the edge of the screen blocks alone. Kept as they are: they are rules of D-065, not of this issue. Taken up by D-073 (issue 42).
- **A proof ends a jump of the cursor**, also one in the 5 minutes it covers (P-074). *Rejected*: keeping it (10 codes an hour for one jump); forgetting all mouse evidence (a
  robot's line would be answered too).
- **Models learned before this version are set aside**, and every user's start again (P-073). *Rejected*: keeping them (a stranger may have taught them, and the owner can't correct
  that); deleting them (can't be undone); keeping only some (nothing in them says who typed). *What users notice*: one code per device, which they need anyway. *The
  price*: nobody's typing is judged until they have typed about 550 keys, so P-072 holds for everybody that long.
- **For the developer to choose: who may teach a young model.** Today: any clean session on a proven device. *The other way*: under 100 windows, only a session with its own proof. The
  reviewer of PR 40 measured it: a stranger with the owner's device number taught nothing in 10 sessions (29 → 29 windows). But the owner's model grows only in those sessions
  too: with 100 keys per visit it stayed at 11, with 200 at 31, with 300 at 51; with the whole recording it went from 142 to 678 in 5 visits. An app that asks for a code at each login pays
  nothing. Any other either never gets a judging model or asks for a code in about 10 visits of 100 keys. Kept as it is, because the developer wants little friction.
- **For M4**: a strange run belongs to one session, so logging in again before 145 keys starts it again. Carrying it over per device would close that, but lets a stranger's run
  meet the owner.
- **The network-type sign is removed**: nothing ever gave it data.

## D-067: How a review ends, in what order, and the login limit of a known browser
- **Proposed**: agent, 2026-12-27, issue 24, within the approved plan (D-060). **Status**: Proposed; accepted by merging its PR.
  Numbers D-062 to D-066 are left for the issues before it.
- **One result per record** in `auditor.reviews`: recommended, waits for a person, or cleared without the AI. The auditor's login can
  add a result, not change one, and it no longer gets Redis's address or password.
- **An answer that can't be read is not asked again** and not guessed from its text: it waits for a person. Readable means one whole JSON
  object and nothing else; one code fence around all of it is fine. M1b's baseline should know this, and that a low-risk BLOCK now
  reaches the AI. Only errors are tried
  again, 3 times in all. *Rejected*: asking again until it can be read (D-060: it can be wrong several times); the old search for a
  word in the text (a word quoted from the record could be taken for the answer).
- **Blocks first, then challenges**; 5 reviews by the AI per user and minute, and what is over it waits. *Rejected*: dropping
  (A-2); a limit for all users together (one flood would hold up everyone).
- **`engine.audit_logs.needs_review`**, true unless the engine says otherwise, for tries made while blocked (issue 22). *Rejected*: a
  field in the record itself, whose format is frozen (D-008).
- **A known browser has its own login limit** (PRIV-16), at the account it logged in to. It is told by a signed mark in a cookie,
  which is no login. *Rejected*: a limit per
  account (a stranger who knows the email uses it up); a limit per address (nothing in front of the dashboard tells us one we can
  trust). *Limit*: an analyst on a new browser still shares the limit with strangers.

## D-068: What the engine answers when a part is away, in what order it saves, and one request at a time per session
- **Proposed**: agent, 2026-12-28, issue 25, within the approved plan (D-060). **Status**: Proposed; accepted by merging its PR. Completes D-059.
- **An error is never "nothing found".** Every failed read or write raises. If the record can be saved: CHALLENGE, or BLOCK for a blocked session. If not: 503.
  *Rejected*: a safe default for each read (each new read would need the right one, and six of them gave an ALLOW); 503 for everything (D-059: not sure = CHALLENGE).
- **The order**: session in Redis, record with block in Postgres, then the kept answer and the learning. If the record can't be saved, the session is put back as it was. For a proof: old typing dropped, device, session proven.
  *Rejected*: the record first (it would say ALLOW where the app got a CHALLENGE); learning before the answer is saved (typing learned from an answer nobody got).
- **One lock per session, in Redis**, for batches, questions and proofs: waits 1 second, ends by itself after 10. Whoever lost it writes nothing.
  *Rejected*: trying again after a conflict (everything read before must be read and judged again); a lock in the process (several engines); a Lua script (the tests' Redis stand-in can't run one).
- **A batch that arrives after a later one still gets a 400.** Nothing that got a 204 is lost. *Rejected*: taking late batches (typing in the wrong order gives wrong times); waiting for the missing one (it may never come).
- **Time limits**: Redis 1 second; Postgres 2, or 2.5 when it hangs; after a failed try the next requests fail at once for 1 second, then one tries.
  A healthy part needed at most 0.053 seconds on our busy laptop (`engine/docs/storage.md`), so about 20 times less than the shortest limit. Whoever is slower gets CHALLENGE or 503, never ALLOW. *Rejected*: only a time limit (a crowd would use up all 40 threads); asynchronous code (every storage class rewritten for the same result).
- **No limit on the device names of a user with strikes.** They fade by themselves in seconds (D-065), so there are about as many as arrive in 10 seconds: 1,030 and 1,564 in two runs, under 0.4 MB (`engine/docs/storage.md`).
  *Rejected*: keeping only the newest (a stranger could push their own out); a user whose unknown devices are all strict (more to explain, for no gain now).
- **A damaged model asks for proof, and is replaced only after one.** *Rejected*: a new model at once (until now; the typing wasn't judged and nobody noticed);
  keeping it for good (the owner would be asked for ever, H-001).
- **A user has at most 20 sessions; one more ends the one unused for the longest time.** *Rejected*: ending the one that began first (it can be the only one in use); refusing the 21st (a stranger could lock the owner out, as in PRIV-8); a limit per app now (there is one app key until M2a).

## D-069: How the auditor's review is measured
- **Proposed**: agent, 2026-12-27, issue 26, within the approved plan of M1b. **Status**: Proposed; accepted by merging its PR. D-068 is left for
  another issue.
- **Decision**: `eval/auditor/` holds 195 made-up cases and one command. It takes a version's code out of git and runs it unchanged, with
  only the database, Redis and the class that asks the model replaced.
  - *Rejected*: copying the old prompts into the tool (nobody could tell whether the copy is what ran); running each version with its
    containers (`v2.1` needs a Supabase account, D-017).
- **Fixed answers unless `--real` is given**, even when there is a key. *Rejected*: real answers as soon as a key is found (a test or a
  mistake would cost money and send data).
- **Made-up numbers mark themselves**: in the file's name, every heading, and every row of numbers. The mark comes from the saved answers, and
  one made-up answer marks the whole report. *Rejected*: one warning at the top, which is lost when a table is copied.
- **Fixed answers don't look at the case.** *Rejected*: fitting ones, which would give a good-looking 90%.
- **Whole reviews are saved, not single model calls**, so a report needs no code of the version and no embedding model.
- **Labels**: `proposed` until a person changes them to `confirmed`; only confirmed ones count as agreement. A written policy that leaves no
  choice decides a label, even against an honest person. A pair with hidden instructions has one label, that of the case without them; confirming
  one confirms both, and the report counts how many were taken over. *Rejected*: confirming each half (the pair could end up with two labels).
- **Simple rules are the number to beat** (review of PR 32): the report shows what four rules get on the same cases, above all "BLOCK without a
  second proof and without a history in the record" (72%).
  *Rejected*: only the 90% target (a rule of one line got 81% on the first set of cases, and nothing showed it).
- **A case left to a person agrees with no label**, and is counted by itself. *Rejected*: leaving it out (a review that decides
  only easy cases would look perfect).
- **`--model OLD=NEW`** was added because both of the auditor's models have ended (P-046). The report names the swap.

## D-070: What the auditor's AI gets, what it may answer, and which models
- **Proposed**: agent, 2026-12-28, issue 27, within the approved plan of M1b. **Status**: Proposed; accepted by merging its PR.
- **For the developer: the models.** `openai/gpt-oss-20b` for plain cases and `openai/gpt-oss-120b` for hard ones, because Groq names them as
  replacements for the two it ended (P-046). Nothing says that they review better; issue 28 measures them. To change them: `AUDITOR_SMALL_MODEL`
  and `AUDITOR_LARGE_MODEL` in `.env`, or the defaults in `auditor/api/agents/model.py`. *Rejected*: names fixed in the code (that is how P-046 went
  unnoticed); a Qwen model, which Groq also names (its suggested version has ended too, and its successor costs more).
- **No free text at all, only listed facts** (`agents/record.py`). *Rejected*: the texts cut and marked, as the plan first said. The spec wants no typed
  text and no names (FR-018), and a program can't tell a harmless note from a typed one. *Cost*: a clue in a note is lost, and an app's own details need
  adding to the list.
- **The block is still marked, escaped and explained**, because names of actions, roles and services go in as the app sends them.
- **Answers have exactly three keys**, `decision`, `policies` and `reason`, and may only name policies that were shown. *Rejected*: accepting other
  names for the keys (P-056); trusting Groq's strict form alone (another model may not have it).
- **No confidence is asked for.** *Rejected*: storing it as information (somebody would use it).
- **Thrown away once: the larger model is asked. Twice: a person.** This follows the plan and changes D-067, which didn't ask again. It can't outvote an
  answer, because one that was thrown away gave none. **Cut off: a person at once.** *Rejected*: asking again with more room (cost without a limit).
- **Hard cases** are four written rules on what the engine measured (`why_hard`). *Rejected*: a rule on the amount (the policies cover it).
- **Search terms come from the facts, not from a model**, and each finds two policies instead of one (P-057). *Rejected*: all twelve in the prompt (the plan keeps
  the search).
- **Shaped on the cases that will measure it.** The two policies per term and the list of details were chosen on the cases in `eval/auditor/`, and rule 3 of the
  prompt and STD-00 repeat how those cases were labelled. The old review never got these rules, so on the same cases the comparison in issue 28 favours the new one. Issue 28 therefore
  also needs a small set of new cases, written by a session that hasn't seen the prompt.
- **A high risk with a sign that policies name has its own search term** (P-058). *Rejected*: three policies per term, which hides such a gap instead of closing it.
- **A form that Groq refuses is an answer thrown away**, and an analyst never reads an error's text (P-059). *Rejected*: every 400 counted so (a wrong setting would look like a bad model).
- **A recommendation says that the AI saw no free text.** *Rejected*: only in the docs (the analyst decides in the case).
- **STD-00 is always shown, and reworded**: "weigh the facts as a whole" instead of "if suspicious, BLOCK". Otherwise it would pull every case to BLOCK.
- **What is sent is stored** with the review's steps, and shown in the case. *Rejected*: only a log line (the analyst doesn't see it).
- **LangChain stays in `eval/auditor/requirements.txt`** only, so that older versions can still be measured.

## D-072: Which records are cleared without a review
- **Proposed**: agent, 2026-12-28, issue 37, a part added to the plan of M1b that the developer still has to confirm. **Status**: Proposed; accepted by merging its PR.
  D-071 is left for another issue.
- **Decision**: cleared is only a record with a risk below 0.5, no signs, ALLOW or CHALLENGE, the role `customer`, a country that isn't sanctioned, an action that no policy
  names, and a session of at most 8 hours. Anything missing or in another form is reviewed.
  - *Rejected*: the reviewer's proposal as it was, without the action: a customer who does an `Account Limit Update` is forbidden by TREASURY-08, and would still be cleared.
  - *Rejected*: checking each policy in code before clearing (a second copy of the policies, which would drift); reviewing everything (a model call for every ordinary click).
- **Countries, actions and hours come from the policies' text**, with a test that pins what is found. *Rejected*: lists beside the text (two places to change).
- **`unknown` and `private` countries still pass.** *Rejected*: reviewing them (without the optional location file every record is `unknown`). *Cost*: a sanctioned country that the
  engine can't tell isn't noticed.
- **Price**: 4 more of the 156 cases reach a model, and every quiet record of staff does.
- **Blocks have a limit of their own**: 5 reviews of blocks and 5 of other records per user and minute (it was 5 together, D-067). Quiet records of staff now count, and would have delayed
  the same user's block. *Rejected*: no limit for blocks (a blocked user could cause any number of model calls). *Cost*: up to 10 reviews per user and minute instead of 5 (with one auditor; several at once can go a few over it), and a review can ask two models.
- **Open, for M2b: actions that no policy knows.** A customer's `Approve Payment` or `Bulk Payment Approval` is cleared today, because no policy names it word for word. The stricter way is a short
  list of ordinary customer actions, with everything else reviewed. It costs a list to keep and a model call for each new action. To decide when the payouts app has its action names; not built.
- **For the developer: should a fixed rule forbid sanctioned countries, without a model?**
  - *As now*: the record is reviewed, a model reads AML-03 and recommends. Nothing new to maintain, but a model can get it wrong, and without a key it waits for a person.
  - *A fixed rule*: the result says BLOCK without asking. Always right about the country, free, and it can't be talked out of it. But it is a second kind of result next to the AI's, and a VPN
    still gets around it. Stopping the action itself would be the engine's work, not the auditor's.

## D-073: A jump with clicks without movement asks for proof, and a level or upright line is no robot's
- **Proposed**: agent, 2026-12-28, issue 42, which the coordinator added to M1 that night. **Status**: Proposed; the developer has to confirm the issue itself, and accepts
  this by merging its PR. Replaces in D-065 the last pair of signs that blocked, and answers the choice D-066 left open, the way it recommended. Numbers D-069 to D-072 were
  taken in the auditor's branches.
- **Clicks without movement and a jump of the cursor together ask for proof.** So no sum and no pair of signs blocks any more: only strikes, a robot's stroke and the context rule.
  *Rejected*: more clicks or more jumps before it blocks (a touch user makes any number of them); keeping it for unknown devices (the owner's new phone is one).
  *The price*: a bot that does both gets CHALLENGE for ever, no BLOCK, and its device isn't strict for 24 hours. It gets no ALLOW without a proof.
- **A line that stays within 3 pixels of level or upright is not judged by its straightness alone.** The edge of the screen holds the cursor. The issue says "x or y never changes";
  the coordinator widened it the same night, because a real hand leaves the edge for a pixel, and one such point brought the BLOCK back (P-091).
  *Why 3*: it is the engine's own smallest step that counts as movement (`MIN_SEGMENT_DISTANCE`, older than this issue). Whoever is no further from the edge has not moved away from
  it by that measure. It was not chosen from the test lines. In our recording of a person, none of the 224 strokes over 300 px is that narrow; the hand there didn't push at an edge.
  *Rejected*: only at x or y = 0 (the right and the lower edge depend on the window, which the engine doesn't know); a new field with the window's size (the format is frozen,
  D-008, and a bot would fill it in); a width that grows with the line (a longer edge doesn't make a hand leave it further); dropping the straight-line rule (it is what stops the
  simple bots of the attack study).
  *The price*: **the simplest robot passes this rule too, if it moves level or upright.** Its steps may be exactly even: with a clock that is off by 0.05 ms or more it isn't noticed.
  Level, a pause of half a second, then upright reaches any target. Measured, 6 of 6 each (`results.md` of issue 42):
  - on an unknown device: BLOCK before, now CHALLENGE, and no ALLOW without the app's proof;
  - **on the owner's known device, or with a copied number of it: BLOCK before, now ALLOW.** What can still stop it there: the context rule, and a proof for strange typing (once the
    owner's model has 100 windows), clicks without movement, a jump or impossible travel. A robot that types nothing and moves before its click shows none of these.
  A robot whose line shakes a little got the same ALLOW before.
- **A level or upright line with even steps on a nearly perfect clock (a spread under 0.02 ms) is still a robot's**, by the 3 signs of the second tier together. That stops only a robot with
  invented times. *Rejected*: exempting it too, as the edge explains straightness and not such times. *Rejected here*: a wider limit for even steps, which could stop the robot above. It
  is a new threshold and needs M3's numbers: the number pad as a mouse makes even steps too.
- **A loop that ends on the pixel it began on is measured from that pixel.** Until now its distance from a straight line was given as 0, perfectly straight, because there is no line between a
  point and itself. That was a mistake in the rule and no sign of a robot, and a corner of the screen, which holds the cursor, brings a person back to the same pixel (P-091). *Rejected*:
  measuring from the line to the farthest point (a push up and down the edge with one bump stays a BLOCK). *The price*: a robot's exact diagonal out and back to the same pixel isn't caught any
  more. Such a robot can reach a target: one fast step under the jump limit, then the loop there (known device: BLOCK before, ALLOW now, 6 of 6, reviewer of PR 48; CHALLENGE on an
  unknown one). It wins nothing by it: with a loop that ends one pixel beside its start, or with no loop at all, it got that ALLOW before too.
- **Nothing else changes.** Exactly 45 degrees, and one point off the edge by 4 pixels up to about 0.2 times the number of points, still block: P-091, for the developer and M3.

## D-074: How the auditor knows the engine's words, and when a first login needs no model
- **Proposed**: agent, 2026-12-28, issue 45, a part added to the plan of M1b that the developer still has to confirm. **Status**: Proposed; accepted by merging its PR.
- **One list in the auditor (`agents/signs.py`), and a test that reads the engine's code.** *Rejected*: a file that both import (they are two services with their own images and Python versions, and the engine
  would get a new part only for this); a list written by hand in the test (it would be forgotten just as the prompt was). *Cost*: the test knows the ways in which the engine makes a sign, and stops at every
  use of the lists that it doesn't know. *What it doesn't notice*: a function's result that the caller gives another name, and code that hides a name on purpose, such as `setattr`.
- **A login on a new device is cleared once its session was allowed after it**, so after a code. The code may have come in another session of the same user on that device: the records don't show which, and the
  case says so. *Rejected*: the app's `mfa_status` as the answer (our own guide's example never changes it); writing the proven session down (it changes the engine: possible later). *Rejected*: clearing every `unknown_device` at once: a stranger with a stolen password stops at exactly this
  place, and no analyst would see it. *Rejected*: a higher limit for the risk (it would clear other records too).
- **It waits up to 10 minutes for the code**, and is looked at after 0, 1 and 10 minutes. Agent assumption: a code is typed within 10 minutes. *Rejected*: looking every few seconds (a flood of stolen passwords would
  keep the one worker busy with looking). *Cost*: a login without a code gets its review 10 minutes later.
- **Only two signs count as answered**: the new device and clicks without movement. The case names those it had, from the same table as the rule. A tap on a phone is always one, so without it no first login on a phone would be cleared.
  *Rejected*: all that the engine counts as answered (a strict device, no input, unreadable typing). Those are rarer, and a program looks like that.
- **The database answers yes or no** (`auditor.new_device_proven`). *Rejected*: letting the auditor read the engine's records; a new field in the record (its format is frozen).
- **The reason of a block comes from the database** (`auditor.block_reason`, migration 0012; P-098). *The coordinator's choice, for the developer to confirm.* The auditor gets the reason of the one block that was saved with
  this record, and no right to read blocks. Without such a block it says "not known"; the session's other blocks would be a guess. Only the engine's three words pass, compared by the same test. *Rejected*: the
  reason in the record: it changes the record's frozen format and the engine, and old records would still have none. *Cost*: one more question to the database per blocked record.
- **What is missing is no sign** in the rules for hard cases, as in the engine (D-066). *Cost*: a block with one real sign on an unknown device now asks the larger model.
- **For the developer: what may a code clear?** The coordinator chose the first, the safer one, for the developer to confirm.
  - *Only the login*: 14 of 61 reviewed. The withdrawal in a first visit on a phone costs a call. With a stolen code, a program that only clicks has its five withdrawals reviewed.
  - *Everything ordinary in that session* (as first built): 13 of 61. The reviewer of PR 49 did exactly that attack, and all six records were cleared. That is the attack Sentinel is for.
  - Neither the engine nor the app has a list of sensitive actions. So only the action `Login` is cleared, and every other name is reviewed, harmless ones too when they have a sign. *Rejected*: a new list in the
    auditor; an action it forgets would be cleared. M2a's settings per app (D-085) could hold one.
  - *The limit*: whatever an app sends as `Login` is cleared after a proof, a withdrawal too, and nothing in Sentinel can notice it. So the app's server sets the name, never the page (threat model, 9). The contract `/v1`
    of M2a (D-084) should fix the names of actions.
- **For the developer: clear more of ordinary use?** On the engine's own 61 records 14 still reach a model.
  - *As now*: every later login on a touch screen costs 3 calls, and about one in five ordinary visits' records a typing sign (7 of 36). Nothing is missed for it.
  - *Clear clicks without movement and typing signs when the engine allowed the action*: 10 fewer of 61. But it hides a bot that the engine let through, which the review is there to notice.
  - The agent's advice: wait for issue 28 and M3, which show what these reviews find.

## D-080 to D-090: How M2a builds the platform
- **Proposed**: agent, 2026-12-27, with the plan in `specs/004-platform/plan.md`, corrected on 2026-12-28 to M1 as it was built (issue 43).
- **Status**: **D-080 Accepted** and **D-083 decided by the developer, 2026-12-28**, in the coordinator's chat, see their entries. All others are Proposed; the plan as a whole is not approved.
  **D-081, D-085 and D-086 differ from the system design that the developer approved, so each still needs their word.** Options, reasons and what a "no" would cost are in the plan:

  | | Changes | Shapes issue | Redone if the developer decides the other way |
  |---|---|---|---|
  | D-080, **Accepted** | Behaviour through the app's server, not straight from the browser | The end of 6, and 7; one address in 3 | - |
  | D-081 | No answers while Postgres is down, not an hour from Redis | How long copies count, in 2 and 3 | One function and two tests; the waiting records are an extra issue |
  | D-083, **decided** | Only the second app and packages later | 7 to 11 are built; 9 changes one Postgres rule of 2 | - |
  | D-085 | A command, not the dashboard and a closed port | 2 and 3 | The thin command; the database functions behind it stay |
  | D-086 | A database function lifts a block; nobody starts one by hand or makes it longer | 4; one column in 2 | 4: the function and the call to it |

- **D-080** (big), **Accepted**: developer, 2026-12-28 ("okay" to the recommendation). Keeps the way of D-055. *Rejected*: the browser calling Sentinel directly with a short-lived token (system design,
  section 3). It opens Sentinel to the internet and needs tokens, a list of allowed addresses and limits for a public door. *Cost*: the app's server carries the
  requests, and every app adds one route. *Changes if* a speed test shows that this is too much for apps.
- **D-081** (big): D-059 stays: no record, no answer. *Rejected*: going on for up to an hour with records that wait in Redis (system design, sections
  4 and 6); it rewrites what M1 builds, and an outage would become a time without a safe trace. *Cost*: every answer waits for one write. M3 measures it.
- **D-082** (big): carries out what the system design, section 3, already says. *Rejected*: a database per app (one more to run and update for each);
  only our own code checking (one forgotten filter mixes two apps up).
- **D-083, decided**: the second demo app and published packages wait (the developer, passed on by the coordinator, 2026-12-27). **The typing challenge, the admin screens and each app's own analysts are built in M2a**
  (the developer, 2026-12-28: "why keep it as a backlog just make them"): issues 57, 58 and 59. New with that answer: "How to connect" with a console (60) and a landing page (61), without a form to sign up.
  *Rejected by the developer*: the agent's proposal to let the screens and the analysts wait, and to cut the typing challenge if needed. *Unproven until the second app and packages come*: that an app we didn't
  build Sentinel for can connect, that the code installs outside this repo, and the 15 minutes for a person new to it.
- **D-084**: the contract `/v1` may change until an app that isn't ours uses it; a check compares it with a saved copy. *Rejected*: freezing it before
  the payouts app has tried it.
- **D-085** (differs from the system design, sections 1, 3 and 5): the admin adds apps, keys and settings with a command, as the database's owner, which only calls database functions, so that a screen can use them later; settings are one file per app; the three levels are the limits the code
  has already: 0.40, 0.50 and 0.60 for asking for proof; "normal" is today's behaviour, which uses all three. Since M1 no risk alone blocks, so a level never changes who is blocked. An app may start 20 sessions a second (chosen, not
  measured), which closes what D-064 left open. *Rejected* for that: a limit per user or device (a stranger could use up the owner's). *Rejected*: a second port on the engine; new limits nobody has measured.
- **D-086** (differs from the system design, sections 3 and 5): a person lifts a block through one database function that checks their open login and records who, when and why. Nobody starts a block by hand or makes one longer. The AI
  goes on only recommending. What the session did before the lift no longer counts, because M1 keeps
  the mouse score and the strikes, and the next question would be blocked again (the reviewer of PR 46 ran it). *Rejected*: signed logins between dashboard and engine (more parts, same limit);
  the auditor lengthening blocks; only ignoring the lifted block.
- **D-087**: models keep their form and get a signature that is checked before they are opened (ML-7). *Rejected*: a new format now, because M4 replaces
  the models. M1's plan expected one in M2a. A wrong signature is a damaged model (D-068), so *the cost* of losing the key is a proof from every user, and what was learned.
- **D-088**: a key press is sent as a number, its kind and two times; from password fields without the kind. *Rejected*: the key itself (D-012); leaving out
  password fields. It changes what the engine sees, for M3 to measure.
- **D-089**: deleting a user removes models, devices and live data; records stay for their 90 days without the person; blocks stay until they end, then lose the name, and go with their record. The models
  that M1 set aside go too (D-066). An hourly job in the engine removes old data. *Rejected*: deleting records too (a thief could wipe the trace); another container.
- **D-090**: the ready-made code is TypeScript in `sdk/`, used from this repo; the app's server gives the device its number, in a cookie that scripts can't read.
  *Rejected*: more languages now; a number made by the page.

## D-091: How apps are kept apart, in code
- **Proposed**: agent, 2026-12-28, issue 44. **Status**: Proposed. It carries out D-081, D-082, D-083, D-085 and D-086, which the developer hasn't seen yet either.
- **The app comes from the key only**, and reaches every statement and every Redis name through one place (`engine/persistence/apps.py`). Without an app there is an error.
  *Rejected*: passing it as an argument through some 40 calls; one forgotten one would be a mix-up, here it is an error.
- **Each statement is a transaction** that first tells Postgres the app. The setting ends with it, so a connection that is used again can't carry it on. *Rejected*: setting it for
  the connection (the next request would inherit it when one reset is missed); a login per app (a pool for each). *Cost*: 9 round trips per question instead of 6 (storage.md).
- **Not enforced for the tables' owner**: the migrations, the admin's command and the auditor's three functions run as the owner and see everything. The two that the auditor calls, `new_device_proven` and `block_reason`, and the trigger that fills its queue therefore take or compare the app themselves.
- **No link from the data to `engine.apps`**: each new record would lock the app's one row for a moment. An unknown app can't write anyway, because the app comes from a key that exists.
- **All active keys are held in memory as hashes**, read again after 30 seconds and trusted for 60 (D-081). *Rejected*: one question to Postgres per request; Redis, which would then hold who may ask.
  One class decides this, so a longer time during an outage is a change in one place.
- **`SENTINEL_APP_KEY` goes to the migration step, no longer to the engine**, and becomes a key of the app `first`. Another one in `.env` takes its place, as before, with a warning. One that was revoked
  or belongs to another app changes nothing (P-104). *Rejected*: refusing to start, which would stop every app because of one line.
- **At most 30 requests of one app at once**, of the engine's 40 threads. A request takes its place only when its body is there, which may take 10 seconds (P-103). Chosen, not measured, like the limits per second
  (300, 50, 20; proofs as many as new sessions, so there is no fourth setting). *Known limit*: two apps that both hang can still fill it.
- **Running sessions end once** at the update, because their names in Redis have no app. *Rejected*: renaming them during the update, for sessions of 30 minutes.
- **No test keys yet**: a column for them now would let an engine that doesn't know them treat one as real. Issue 3 of M2a adds both together.
- *Changes if* the developer decides otherwise on D-081 (one class and two tests), D-083 (the two rules for auditor and dashboard), D-085 (`db/apps.py`; the functions stay) or D-086 (one column and one condition).

## D-094 to D-098: The contract for apps, as built
- **Proposed**: agent, 2026-12-28, issue 52. **Status**: Proposed. They carry out D-080, D-081, D-084, D-085 and D-088, which the developer hasn't seen yet either.
- **D-094, the form**. `/v1` translates and calls what `/evaluate` calls, so there is one decision path. **Different from the plan's table**: reports go to `/v1/outcomes`, because fraud is known weeks after the session ended and "went on
  without an answer" may have no session; no address and browser at the start of a session, because nothing used them; no "question it follows" (the `reference` in a report does that) and no request number of the app
  beside `question`; proofs aren't said in the question but reported when they happen, so the engine knows when. Reasons say why it isn't an allow, and `missing` what Sentinel didn't have. An unknown field is an error.
  *Rejected*: `/v1` as a second set of rules; error texts that name the wrong value (it can be what somebody typed).
- **D-095, a session before its login** belongs to nobody. The first login that worked, or the first proof, gives it its user for good. Before that only `login` can be asked, after it `login` can't: this closes D-074 for `/v1`.
  Nothing is learned before a login, and what was typed is dropped at it. *Rejected*: learning it afterwards (nobody can say who typed it); counting questions before a login for the user they name (anybody could use up the owner's limit).
- **D-096, a proof opens only the actions that take it.** Only a proof that every action of the app takes makes the device known and ends strikes. *Why*: with `email` allowed for a small action, somebody with the mailbox would
  otherwise be the owner everywhere. *Cost*: one action in the settings that takes only `passkey` means a `code` makes no device known any more. *Rejected*: an order of proofs from weak to strong, which differs per app.
  **The rule behind it**, after the first review of PR 53: an answer for a small action never makes the one for a big action milder. One function decides it, and one test compares both ways of asking for every kind of evidence.
  *Cost*: an allow at a risk of 0.40 to 0.60 teaches nothing at `/v1`; at `/evaluate` it does. *Limit*: a device stays known when the settings later no longer take its proof, because the kind isn't kept with it.
- **D-097, a test key serves no app.** Its code has no access to the storage: reading or writing without an app is an error. Its usual answer is a challenge, every answer says `"test": true`, and it works on `/v1` only.
  *Rejected*: a test app with its own rows, which would reach the auditor and the limits. *Known limit*: a wrong order, such as a repeated question, isn't noticed with a test key.
- **D-098, names that the app doesn't know** (`"user": null`) are judged under one fixed name of Sentinel's own, so the answer doesn't tell which accounts exist, and the auditor's limit of 5 reviews per user and minute holds for all of them together.
  The auditor doesn't wait for a code that can't come. *Rejected*: sending the typed name, which is often a password by mistake.
- *Changes if* the developer decides otherwise on D-080: who may send behaviour is one function (`behaviour_sender` in `engine/v1/routes.py`). D-081: as in D-091. D-085: the settings are database functions that a screen can call.

## D-099 to D-101: A person judges a case and lifts a block, as built
- **Proposed**: agent, 2026-12-28, issue 54. **Status**: Proposed. They carry out D-086, which is open: the developer hasn't seen it yet.
- **D-099, the engine forgets, not the function that lifts.** The function only marks the block. The engine sees the mark at the session's next question, proof or batch and drops there, under the session's lock, what came before
  ([the list](../engine/docs/decision-engine.md#after-a-person-lifted-a-block)). *Rejected*: the dashboard deletes keys in Redis (it would need a login there, and a batch under way writes the old state back); comparing times of two services
  (the block's number is enough); ending the session (the user would have to log in again, although a person just said that it was a mistake).
- **How strict a device is, is now kept for each session apart**, at most 20 in one name in Redis. Before, it was one time for all, so a lift could not take out its own part. *Rejected*: deleting it whole at a lift, which would forget the strikes of a real robot.
- **No answer from before a lift is given again**, neither the BLOCK nor an older ALLOW or CHALLENGE. Each kept answer notes the last lift that its session knew. *Why*: `/v1` keeps answers for 5 minutes, so an app that asks again with the same number would hear BLOCK long after
  the lift. *Rejected*: only the BLOCK is judged anew, which would repeat an ALLOW given before the robot's sign.
- **A proof from before a lift stays ended, also when its report is sent again** (three reviews found ways around it: P-112). **The rule: each login or proof report is noted in Redis when it comes, before anything can fail, with the time and the session's lift, until it is settled.** The notes last as long as
  the session, because in a session that has ended nothing can count. What the same proof report does when it is sent again, after a block and a lift:

  | How the first try ended | Known? | Sent again after the lift |
  |---|---|---|
  | 204, it counted | It is in Postgres | 204, nothing changes |
  | 204, but the app never heard it | It is in Postgres | 204, nothing changes |
  | 409 `blocked` | Noted | 204, kept in the record, doesn't count |
  | 409 `report_used`, 403 `other_user` | Noted | Refused again |
  | 429, the app's limit | Noted | 204, doesn't count |
  | 503, Postgres away at any of its calls, or its answer lost | Noted | 204, doesn't count |
  | 503, the session is busy | Noted | 204, doesn't count |
  | 503, Redis away after the note, or the engine stops | Noted | 204, doesn't count |
  | Any of these, with 20 reports noted already | One note says since which lift | 204, doesn't count |
  | 404, the session has ended | Not needed | 404 |
  | **503, Redis away or full before the note**. A stranger can fill it: about 3,800 sessions before a login with 3 batches each, a little over 3 minutes at the default limit (calculated; its own issue). Since D-133 only sessions with a user can | **No** | **It counts as new** |
  | **422, the app's settings don't take this proof** | **No** | **422, or it counts when the admin changed the settings meanwhile** |
  | **It never got here**: no connection, 401, 408, 413, or 503 `keys_away` | **No** | **It counts as new** |
  | **The older address `/sessions/{id}/proof`** | **No**, a proof has no number there | **It counts as new** |

  *What it costs honest users*: a new code whose first report after a lift fails before the engine saw the lift (Postgres away, a busy session, the limit) is taken for an old one, and they are asked for another. After more than 20 unsettled reports in one session a new code there no longer counts after a lift, until they log in again.
  *What would close the last rows*: the app says when the user typed the code. That changes the contract and trusts the app's clock, so it isn't built; it would be the developer's choice.
  *Rejected*: deleting the notes at a lift (a report that Postgres never got would look new); a note only after an error (each round found another exit without one); a note for 30 minutes or 24 hours (a block may come long after the first try, and be lifted a day later).
- **D-100, a block can be lifted for 24 hours**, not only during its hour, because that long it makes the device strict. After that the page says that there is nothing to lift.
- **D-101, looks and verdicts.** One look per person, case and half hour, because the open page asks every 2 seconds. No case is shown when the look can't be saved. A verdict uses the AI's words, `ALLOW` and `BLOCK`, so M3 can compare them; the first one stays, and a mistake in it can't be put right
  (spec: "the first verdict stays"). A verdict lifts nothing and a lift is no verdict: they answer two questions. A judged case leaves the list of those that wait.
- **Known limit**: whoever controls the dashboard's server can act as a logged-in admin. An address of the engine would have the same limit unless the analyst signs with something that server doesn't have.
- *Changes if* the developer decides otherwise on D-086: `liftBlock()` in `auditor/dashboard/lib/person.ts` calls an address of the engine instead, and `dashboard.lift_block()` moves behind it. What the engine forgets stays.

## D-102 to D-105: The ready-made code, as built
- **Proposed**: agent, 2026-12-28, issue 56. **Status**: Proposed. They carry out D-080 (Accepted), D-088 and D-090.
- **D-102, the visit stays on the app's server.** The browser gets two random numbers in cookies that scripts can't read: the device, and the visit. Behind the visit the server keeps Sentinel's session, its user, the number of the last batch and a block.
  The server numbers the batches, one after the other, so several tabs can't get in each other's way; the page keeps a batch until it is taken and sends exactly the same again.
  *Rejected*: the session in a cookie (the page's own server is the only one that needs it); numbers made by the page (two tabs would both send number 5); the app naming its own login session (one more thing to get right; nobody has a login
  before the login). *Cost*: an app with several processes has to give a common storage (`store`). *Limit*: somebody who throws the visit's cookie away gets a new session, also after a block, as with a new login: on a device where somebody was blocked it is asked for a proof for 24 hours.
  So the app has to end the login after a `stop`.
- **D-103, four words instead of three answers and an error**: `go_on`, `ask_for_proof`, `hold`, `stop`. So an app can't forget the case "no answer": it gets one of the same words, from the action's own rule, within 0.9 seconds (0.5 for one request; chosen, not measured with real apps).
  - *Why there is no answer decides* (corrected after the review of PR 63; the coordinator's default, for the developer to confirm). **Only what the visitor can't cause is an outage**, because only then may a rule say `go_on`:

    | Cause | Such as | `go_on` becomes | `ask_for_proof` | The app's own proof |
    |---|---|---|---|---|
    | Outage | No connection, too slow, `not_kept`, `keys_away`, a proxy's 502 to 504 | `go_on` | stays | is enough |
    | The app's side | `key_needed`, `unknown_action`, a redirect, an answer that can't be read | `hold` | stays | is enough |
    | A visitor | `bad_value`, `unreadable`, `internal`, values that can't be written as JSON, any new word. `too_many`. Or too many of their own requests before it, each answered quickly | `hold` | `hold` | isn't enough, for a login too |

    So a revoked key locks nobody out, and nobody opens a door with a strange value. `hold` always stays a hold. *Rejected*: going by the name of the action; counting `internal` (500) as an outage, as it was built first: a request can cause it.
    *Time* (corrected after the second review): a question that stood behind the visitor's own requests for over 0.4 seconds had no whole try left, so `go_on` becomes `hold`. **Is their proof enough?** Not when single requests were quick (half of them under 250 ms) and there were just many: else a stolen code and a full queue get around a block,
    `go_on` 4 of 4 in the review. Asking again a moment later works. When single requests are slow, it is: a slow Sentinel locks nobody out.
    On a quiet laptop a question or an ordinary batch takes about 20 ms, the largest batch 80 (`ee51248`, median of 12). **Under load that is no safe distance** (corrected after the third review, measured at `be90624`): with 20 to 44 questions of other visits at once the median was 181 to 415 ms, so one person can get to the slow side, where a proof is enough.
    It didn't help a robot with a stolen code: `stop` or `hold` in 56 of 56 tries. Only when the load ran in the app's own process, so that the app was busy too, was it `go_on`, 3 of 8 in the two largest bursts. That belongs to what is left, below.
    *One person's load*: the page's address lets only so much through at once: two of the largest batches for one address, three for the whole app (chosen; 14 ordinary ones). The rest gets 429 and comes again. Tried with the real engine:

    | At the same moment | Before (`ee51248`) | With the limits |
    |---|---|---|
    | 30 of the largest batches, six other visits of one person | `go_on` 4 of 4 (the review) | a challenge 4 of 4, after 0.14 to 0.33 s |
    | 10 to 30 of them, from 5 and 15 addresses | `go_on` 8 of 8 (with the limit per address alone) | a challenge 8 of 8, after 0.17 to 0.80 s |
    | 20 to 80 login questions of one person | not measured | `hold` (`too_many`) or a challenge, 12 of 12 |
    | 108 questions that use up the app's second, then a robot's mouse with a stolen code | `go_on` 5 of 6 (`39b9b58`) | `hold`, and 1.5 s later `stop`, 4 of 4 |

    `too_many` was first counted as the app's side. Anybody can cause it, so it isn't. *Cost*: whoever uses up an app's questions or new sessions holds up everybody's logins, as long as they go on; the app has to limit login tries itself, or get a higher limit. Measured in the third review (`be90624`), one stranger from one address, honest logins with a right code that were held: at 10 tries a second 0 of 20, at 20 4, at 30 9, at 60 15 of 20. They worked again at most 0.5 seconds after it stopped.

    *What is left, for the developer to know*: **whoever really slows down Sentinel itself, for example through another app or with a flood, or keeps the app's own server busy, causes an outage. Then a `go_on` opens, and a stolen code is enough at a login, because nobody sees the block.** A block that this visit knows of already stays a `stop`.
    *Cost*: somebody who always keeps three large batches under way holds up everybody's behaviour. Then people are asked for a proof more often; nothing opens. **One person with two addresses is enough**, two /64 of IPv6 for example, which many homes have. Measured in the third review (`be90624`), 48 withdrawals of 24 users on known devices:
    with one address none became a challenge, with two 24 of 48. *Not built*: letting large batches wait while others have small ones. It would make this harder, and nothing opens without it. When the app reaches this limit, its log says so.
    *A storage of the app that hangs*: each call to `store` ends after 2 seconds (chosen). Before, 14 batches that hung kept their share until a restart, and everybody got 429. *Rejected*: only giving the share back after some time, because the visit itself would still hang. *Left*: a `set` that was given up can arrive later and bring back an older visit.
    *The visitor's address*: when the app gives none, or not one address, that is its mistake. The connection's address counts, the log says so, and Sentinel still decides. *Rejected*: following the rule as if Sentinel were away; then a strange header would switch the check off.
  - *When Sentinel answers but could not keep the proof*, it counts like an outage. Else the user types codes for ever.
  - *After a block* the code stays in that session and goes on asking, so it notices a lift (tried with the real engine and `dashboard.lift_block()`: `sdk/tests/engine/engine.test.ts`, "after a person lifted the block"). A proof's report keeps its number when it is sent again and each new code gets a new one, which D-099 needs. Without an answer it stays `stop`. Only `forget`, or Sentinel saying that the session has ended, starts a new one.
- **D-104, what counts as a secret in the page.** Times only, without the kind, are sent from: passwords (also when the page shows them later), fields shown as dots, fields whose `autocomplete` names a password, a one-time code or a card, areas that the app marks, and everything that we can't see into, such as closed components.
  **A card, code or PIN field that looks like any other text field tells its kinds, until the app marks it** with `data-sentinel-secret`: nothing in the page says what it is. In a marked area no place of the mouse or a finger is sent either, of a click or a move: on a PIN pad it is the digit. A mark inside a closed component can't be seen, so it belongs on the component or around it.
  Events made by scripts and clicks made with the keyboard aren't sent: a password manager isn't typing, and a click with Enter has no place on the screen and would look like a jump of the cursor. *Rejected*: guessing by names such as `cvv` or `otp`: it misses the next one, and other languages; sending no kind from any text field, because Sentinel then can't tell typing from deleting.
- **D-105, how it is built and tested.** One folder, `sdk/`, built with TypeScript alone. The server also gives the page its script, so an app needs no bundler. Tests drive the installed Firefox and Chromium (`puppeteer-core`, which brings no browser), and the real engine in a stack of its own.
  A new check on GitHub, "SDK"; only the developer can make it required. *Rejected*: a made-up page (jsdom) alone: the leak of P-116 was in Firefox only.
- **A batch that comes again because its answer got lost** counts once: the page gives each batch a random number, and the visit keeps the last 10 that Sentinel took. The number counts in its own visit only and goes no further.
- **New visits through the page's address**: at most 20 in 10 seconds from one address, for IPv6 from one /64 (chosen, not measured), because anybody can call it and an app has a limit of new sessions a second. A question is never refused for this. *Limit*: visitors behind one proxy or one office share an address,
  and somebody with many addresses still gets through. *Rejected*: no limit, where one computer could make every new visitor's question a `hold`.
- *Changes if* M3 or the payouts app shows that 0.9 seconds is too short: two constants (`WHOLE`, `ONE_TRY`).

## D-107 to D-109: A typed sentence instead of a code, as built
- **Proposed**: agent, 2026-12-28, issue 57. **Status**: Proposed. They carry out D-032, D-042, D-043 and D-080 (Accepted).
- **D-107, where it counts and what is checked.** An app sets `sentence: true` for an action. The database refuses that unless the action goes on without Sentinel (`go_on`) and isn't strict, and refuses names that sound like money, a payout method, contact data or a login, in every spelling. That list only catches mistakes: the app answers for what it calls harmless, and the docs say so.
  **Never the login**, although the approved system design said "login and other actions": whoever has a stolen password can type a sentence too. All characters have to be there, at least 0.04 seconds each by the page's times and by the engine's clock; 5 tries, 5 minutes.
  *Rejected*: the sentence as one more kind of `proofs` (in an app where every action takes it, it would make devices known); the existing typing score, which the plan named (it needs 20 strange windows in a row, D-066, and says who types, not that somebody types now);
  trusting the app's word alone. *Chosen, not measured*: 0.04 seconds, 5 tries. *Limits*: Sentinel can't know what an action does, so an app can still mark a harmful one with a harmless name; a program that reads the page can type it; the sentences are English.
- **D-108, it changes nothing but its one answer.** An allow for a sentence is never a "full allow" (P-108), the auditor's database function doesn't take it for a proof of a device, and keys typed in the box aren't sent as behaviour. A block ends an open sentence and a typed one.
  *Rejected*: counting it as a weak proof like the email code, which counts for every question that takes it for 5 minutes.
- **D-109, the way.** The sentence comes with the challenge; `POST /v1/sessions/{session}/sentence` compares what was typed, and the next question with the same action and details uses it by itself. The session keeps the sentence's number, never its text or what was typed.
  Each try has the app's own number (`attempt`), so one that is sent again counts once. Tries share the limits of behaviour, because both come from pages; a flood of them must not refuse the reports of proofs.
  *Rejected*: the plan's `GET` and `POST /v1/challenges/{id}` (one more name to keep, protect and delete, when a session has only one open sentence); the comparison in the page (whoever controls the page would say yes).
- *Changes if* people fail at it in M3 or the payouts app (the limits), or the developer wants it at the login: then the design's old sentence comes back, and D-107 is superseded.

## D-112: After an outage, others wait a moment for the one who tries
- **Proposed**: agent, 2026-12-28, issue 62. **Status**: Proposed; accepted by merging its PR. Completes D-068 (time limits).
- **After a failure still only one request tries.** Whoever comes during that try now waits for its result, in the first 0.25 seconds of the try. If it works, all go on. If it fails or takes longer, they are refused as before. It counts from the start of the try and not
  for each request, so while a part hangs nobody queues up: at most a quarter of a second in about every 3 seconds for Postgres, and in about every 2 for Redis, which gives up after 1 second.
- *Why*: when the part is back the try takes about 10 milliseconds, and everybody else was refused for that. The reading of the app keys was one such case, but 10 users at once are another: 9 of them got a 503 (P-123).
- **0.25 seconds** is about 5 times the slowest new connection we measured (0.053). *Assumption*: a hosted Postgres far away may need longer. Then the others are refused as before, and the number is one line in `engine/persistence/pause.py`.
- The same holds for Redis, which uses the same class.
- *Rejected*: a pause of its own for the reading of the keys, or no reading of them during a pause (users who ask at the same moment would still be refused); letting everybody try (a crowd would use up all threads while Postgres hangs, P-017);
  a shorter pause than 1 second (fewer refusals, the same cause); trying again in the app (every app would have to).

## D-115 to D-117: The admin's screens for apps, keys and settings, as built
- **Proposed**: agent, 2026-12-28, issue 58. **Status**: Proposed. That the screens are built in M2a is the developer's word (D-083, 2026-12-28). How a change travels carries out D-085, which is open.
- **D-115, each change is a database function that finds the admin's open login itself**, like `lift_block()` (D-086), and then calls the function that the command calls. Who is an admin is said in one place in the database, `dashboard.admin_of()`, which `lift_block()` now asks too, and in one place in the
  dashboard, `getAdmin()`. The dashboard's database login can't even read the tables of apps without such a login. *Rejected*: giving the dashboard's login the right to call `engine.add_key()` (a mistake in one route would be enough to make a key); the closed port of the engine (D-085).
  *Known limit*, as in D-086: whoever has that database login can also write a login for an admin, and use it.
- **The key is made by the dashboard's server**, as the command makes it, and the database gets its hash. *Rejected*: made in the browser (a page's script would decide how good a key is); made in the database (it could end up in the database's log). The page forgets it when it is left, because browsers
  keep whole pages for the "back" button.
- **D-116, no second list of settings.** The page shows all settings as one text (JSON), and the database says what is wrong with them. A menu changes how strict an action is, the one setting the issue names; its three words are the only ones that the dashboard repeats, and a test compares them with the
  database. *Rejected*: a form with a field for each setting. It would drop a setting it doesn't know, such as the `sentence` of issue 57. *Cost*: whoever adds an action writes JSON.
- **Settings are saved only on top of those they were made from.** *Why*: they are saved whole, so the second of two people would undo what the first one saved. The command doesn't check this: it loads a file that somebody keeps.
- **D-117, triggers write down who changed what**, not the functions of the screens, so a change by the command stands there too, without a name. *Rejected*: only the screens' own changes, because then the last note could say 50 while the limit is 70; asking for a reason (the issue asks for who and when).
- *Changes if* the developer decides otherwise on D-085: `lib/apps.ts` asks the engine's closed port instead, and the seven functions move behind it. The pages stay.

## D-119 to D-123, D-128: Data has an end
- **Proposed**: agent, 2026-12-29, issue 55. **Status**: Proposed; accepted by merging its PR. They carry out D-087 and D-089. What the plan leaves open is marked *assumption*.
- **D-119, how a user is deleted**: `DELETE /v1/users/{user}` with the app's key, as the plan says. Models, devices and live data are gone before the 204; the records follow in the background, because one user can have more of them than fit in the 2 seconds of a statement.
  *Assumption*: what is written in the first minute after a deletion belongs to it, because a request or a lesson may have been on its way. *Rejected*: a lock that every write has to take (each request would pay for something that hardly ever happens); an answer only after
  everything is done (the app would time out).
- **D-120, what stays of a record is a list of what stays**, not of what goes, so a field that is added later is removed by itself. *Assumption*: the session's random number stays, because it names nobody and keeps the records of one session together. *Rejected*: a name made from the old
  one with a hash (whoever has a list of users can try them all).
- **D-121, the hourly job** runs in the engine and calls one database function for three parts, 500 rows at a time, each round a transaction of its own (review of PR 72: strangers who fill the queue must not stop a deletion). Several engines take turns by round, and a deletion waits for its turn. *Rejected*: a lock for each part (a deletion and the 90-day removal change the same rows in
  another order, so side by side they could block each other). The engine's login may call it, and still can't read or change a record. *Assumptions*: the last visit is the newest record, proof or lesson; the first run is a minute after a start.
  *Rejected*: the right to delete records for the engine's login; one large statement.
- **D-122, an end for waiting records, not one review for many** (P-107). Of one user 300 blocks, 300 challenges and 300 allowed actions wait at most, those with the highest risk. **What was refused never pushes out what was let in** (review of PR 72). The rest becomes one case for a person and `NOT_REVIEWED`. *Why it is safer*: one review of many would be the AI's word about records it never saw, and one harmless
  example could clear an attack. *Assumptions*: 300, an hour of reviews; 24 hours, and more than 5 of one user are then one case; the AI's 5 reviews a minute count for each of the three, so one user can cost 15 a minute instead of 10, else a flood that goes on would delay the
  withdrawal behind it by a day. *Rejected*: deleting what is over the limit (nobody would know); a higher limit of reviews (each costs a call to the model); one case for each record; a list of the actions that move money (the policies' names are in the auditor's code, and an app has its own).
- **D-123, the key that signs models** is `MODEL_SIGNING_KEY`, made by `scripts/create-env.sh`, and only the engine gets it. Without it the engine doesn't start, so it can't be forgotten. Models from before have no signature and count as damaged: each of their users gives one proof and
  learning starts again. *Rejected*: signing what is there once (whoever put a model there before the update would get it signed).
- **D-128, a list of what holds a user**: every table and every kind of Redis key is in one, and a test fails for a new one. The code refuses a kind of key that isn't in it. The logs name nobody.

## D-124 to D-127: Each app's own analysts, as built
- **Proposed**: agent, 2026-12-29, issue 59. **Status**: Proposed. That analysts are built in M2a is the developer's word (D-083, 2026-12-28). They carry out D-037 (Accepted) and D-082.
- **D-124, the dashboard names the visitor's open login, and Postgres looks up whose it is.** Each transaction sets `sentinel.login` to the login's token; the row rules on the seven tables with cases, blocks, looks, verdicts and lifts ask `dashboard.who_asks()`. So a forgotten filter shows nothing of another app, and a forgotten
  login shows nothing at all. *Why the token*: a mistake in our code can send a wrong name or a wrong app, but not a token that it never got. *Rejected*: setting the app or the email, as the engine does with its app (one wrong variable would be enough); a database login per analyst (passwords and connections for each);
  a database function for every query (the feed's SQL would move into migrations). *Cost*: three more round trips for a request, begin, name and commit, and one lookup. *Known limit*, as in D-086: whoever has the dashboard's database login can still write a login for an admin.
- **One more index on the records**, app and time. Without it the feed of a quiet app reads the records of all others. Measured on 200,000 made-up records, 20 of them of that app: 4 ms instead of 123. *Cost*: each decision writes one more index entry (not measured).
- **D-125, an invitation is a link that the admin passes on.** It is shown once, works once and for 3 days, and the person chooses the password. The database keeps its hash; the secret stands after the "#", which browsers don't send, so no server log has it. It never replaces a password. *Rejected*: an email (no mail service, D-018);
  a password chosen or seen by the admin (two people would know it, and "who did it" would mean less). *Known limit*: whoever gets the link before the person does can use it. The person then finds that it doesn't work, and the admin removes the account.
- **D-126, only the admin's database functions change people**, and the dashboard's database login lost its right to add people or change a role. Two roles are left, `admin` and `analyst`; `viewer`, who saw nothing, is an analyst without an app. Apps are given and taken one at a time. *Why*: a page that has been open for long can't give
  back what somebody else took away. The screen neither makes nor removes admins. *Rejected*: saving the whole list of apps; removing admins there (the last one could lock everybody out).
- **D-127, no answer holds a number that counts all apps, and a case of another app looks like none.** Rows are numbered across all apps, so these numbers are no longer sent. *Rejected*: a 403 for another app's case, because it says that the case exists.
- *Changes if* the developer decides otherwise on D-086: the engine would check the login instead of `dashboard.lift_block()`. The row rules stay.

## D-129 to D-131: The dashboard loads only its own files
- **Proposed**: agent, 2026-12-29, issue 67. **Status**: Proposed.
- **D-129, one rule for every path, and a number per page for scripts.** `next.config.ts` sends the rule (`lib/rule.ts`) for every path (only Next.js's own redirects and its bare error for a `TRACE` request come without; they show no page), and there no script inside a page runs. For pages `proxy.ts` puts the same rule with a new number in its place, and Next.js writes the number on its own scripts. So text that somebody gets into a page can't
  run as a script. *Rejected*: `'unsafe-inline'` for scripts (any script that gets into a page would run); a fixed list of hashes (the scripts hold the page's data, so they differ from page to page); `'strict-dynamic'` (it isn't needed, and would let our scripts load others from anywhere).
  *Cost*: no page can be made while building any more. That changes `/login` and `/invitation`, all others were made per visit already. Measured on the laptop, 3 rounds of 200 requests one after another, `0c48760` against this change, the middle request: `/login` 6 to 7 ms before, 14 to 15 after; `/invitation` 5 before, 13 to 16 after. A page
  grows by about 100 bytes. Both pages are open to strangers, so each of their requests costs the server a little more than before.
- **D-130, styles inside a page stay allowed.** The globe, the graph and the animations write styles while they run, and take no number. A style can't run code, and with this rule it can't load anything from elsewhere either. *Rejected*: leaving those libraries out now, because the redesign (D-054) decides about them.
  *Known limit*: an injected style could hide the form and show other text, and an injected `<meta http-equiv="refresh">` leads the page to another address; no part of the rule stops that. The reviewer of PR 73 tried both in Firefox and Chromium, by changing the server's answer. No way to put HTML into a page is known today.
- **D-131, a test with real browsers on every pull request**, with Playwright, a new development dependency that isn't in the image. *Why*: only a browser shows what a library asks for, and whether the rule breaks a page. *Rejected*: searching the code for addresses (it doesn't see libraries); only trying it by hand (issues 60 and 61 add pages next).
  *Cost*: the check "Dashboard" also downloads two browsers and builds the dashboard. On GitHub it took 2:51 on `9989aac` instead of 1:45 on `0c48760`; its limit is 15 minutes.

## D-133: Each app has a fixed part of the memory for sessions before a login
- **Proposed**: agent, 2026-12-29, issue 70. **Status**: Proposed; accepted by merging its PR. Closes PRIV-22 for whoever has no account. [How it works, with the numbers](../engine/docs/storage.md#sessions-before-a-login).
- **Half of Redis, the same for each app.** *Assumption*: half, so that sessions with a user keep the other half; nobody has measured real traffic. It is one line (`PART_BEFORE_LOGIN`). *Rejected*: a part that another app may borrow while it is unused (its owner would
  feel the other's flood in the moment it needs it); a number of sessions instead of bytes (one takes 1 KB or 9, so the number would have to fit the largest and refuse nine times too early); a setting for each app (nobody could say what to put there).
- **When it is full, who would end first ends now**, and the app starts a new session for that browser. *Rejected*: refusing new sessions, as the first idea was: a flood would then lock every honest visitor out until it ends; a shorter life for all sessions before a login
  (somebody who reads for ten minutes would lose theirs also on a quiet day, and in a flood this order does the same only when room is needed); ending the largest first (somebody who types and moves the mouse is as large as an attacker).
- **A user, a block, a strike that still counts and an unsettled report hold their session.** *Assumption*: a strike holds for the 10 seconds per half in which it fades at a question. *Why not until the end*: a stranger can give a session strikes by leaving out numbers, and would
  fill the part with sessions that may not end.
- **When only such sessions are left, new visitors hear `too_many`.** Not `not_kept`: nothing is broken, the app's visitors use all it has.
- **Less for each session**: only what differs from a new one, and the behaviour packed. The one with the most behaviour of one cheap batch takes 9 KB instead of 36. Nothing of it is lost, so no decision changes. Of a session that is blocked, or has more than 3 strikes, only what was found in the behaviour stays: its next question is a BLOCK anyway.
  *Rejected*: keeping fewer events or windows of everybody (it would change decisions, and nobody has measured how).
- **Redis counts in one script**, with its own `MEMORY USAGE`. *Rejected*: counting in the engine (two requests at once could both take the last room, and the sizes would be guesses). *Assumption*: a hosted Redis allows both; without them a session before a login gets a 503.
- **After the review of PR 75**: a refused request ends nobody, at most 200 sessions end in one call, and a long device name is kept as its fingerprint. *Rejected for the name*: refusing it (an app with long cookies would stop working), and storing it without escapes (still 1 KB).
- **Changed by D-155**: a block or strikes no longer hold a session without a user. Blocked ones end first, then those with more than 3 strikes.
- **Not solved here**: 20 new sessions a second is still the app's limit (D-085, open). A flood above it takes places from honest visitors, and from users for whom the app starts a new session. Only the app sees addresses, so only it can tell them apart: the ready-made code (#56) does.

## D-136: A proof that is sent again ends only older strikes
- **Proposed**: agent, 2026-12-29, issue 68. **Status**: Proposed; accepted by merging its PR. It adds to D-099: the note of a report's first try is used for strikes too.
- **The session counts all strikes it ever got, and the note holds that count.** The difference is what came in between, and that stays. *Why a count and not times*: strikes fade together, as one number, so a list of them with times would need a rule for which one fades first and could grow without end.
  *Assumption*: the oldest fade first, so a repeat never ends a newer one because an older one is gone.
- **For the device each session's part has the time of its last strike.** Parts from before the first try end, later ones stay whole. *Assumption*: whole, so a session with strikes on both sides keeps its device strict for the older ones too, 20 seconds per strike. It only asks for a proof.
  *Rejected*: leaving the device's strictness as it was on a repeat, because an honest report that is repeated in time would then no longer end it.
- **A first report still ends everything until it has the session's lock**, also a strike of a batch that was just being worked on. Only a repeat compares, and a report without room for a note (next point).
- **No room for a note**: the entry that says so counts for strikes as it does for a lift. So once more than 20 reports of a session were unsettled at the same time, a new code ends only the strikes from before that moment, for as long as the session lasts, also when all of them are settled by then. Newer strikes can then add up to a BLOCK (measured by the reviewer of PR 77).
  *Rejected*: dropping that entry once no note is left. The reports without room have no note, so the engine can't know that they are settled, and one of them could bring an old proof back after a lift.
- **What stays as it was**: a late repeat still ends the mode CHALLENGE and a jump of the cursor that came after its first try. The issue is about strikes, and neither can block.
- **Not known**: a first try that the engine never heard of (the rows in bold in D-099's table), and the older address, where a proof has no number.

## D-137: Two ends that only show when the lines meet
- **Proposed**: agent, 2026-12-29, issue 74. **Status**: Proposed; accepted by merging its PR.
- **An invitation that nobody used goes 90 days after its link has ended**, by the hourly job of D-121. *Assumption*: 90 days, the time for everything else (D-036). Until then the list says "the link has ended", afterwards "has no password and no link"; both offer a new one. The person stays in the list, because an admin put
  them there. *Rejected*: removing the row at the end of the link (the admin would no longer see that there was one); removing the person too.
- **The overview says how many allowed actions of the last 7 days were never reviewed**, asked for in the review of PR 72: after a day without the auditor nobody was told. An analyst's number counts only their apps (D-127). *Assumptions*: 7 days, so that the line goes away again, and once a minute. *Rejected*: counting the records of a flood too
  (they are a case that waits for a person); a list of them, which is more than the line that was asked for; an index of its own (measured with 1,000,000 made-up reviews, it made the count no faster).

## D-140 to D-141: How to connect, and a console to try the API
- **Proposed**: agent, 2026-12-29, issue 60. **Status**: Proposed. That the page and the console are built in M2a is the developer's word (2026-12-28).
- **D-140, the pages are open and show a copy of `docs/`.** Without a login, because whoever connects an app is no analyst, and the same text is in this public repo. The dashboard's image is built from its own folder and can't read `docs/`, so `lib/docs.json` holds a copy that a script makes, as `openapi.v1.json` is a saved copy of the contract. A test
  compares it with the files on every pull request. *Rejected*: a page written by hand (it would soon say something else); a second folder for the image's build (`additional_contexts`: then the build, the tests and `next dev` each need their own way to the files); reading the docs from GitHub (another website, and another version).
  **A new package, `marked`** (no packages of its own), reads the Markdown on the server; React shows it, so nothing in a doc can become HTML. *Rejected*: a reader of our own (lists with code in them and tables with code are easy to get wrong); `react-markdown` (many packages for the same).
- **D-141, anybody with a test key may use the console, and it asks only what a real key can't.** The dashboard's server sends `POST /v1/decisions` and nothing else, a key only when it has the form of a test key, and a question only with a `test_answer`. A key's form is only its look, but the engine refuses a `test_answer` from a real key (`test_only`) before it judges or keeps anything. So the check that counts is
  the engine's, and it is part of the same request. *Rejected*: only for people with a login (an app's developer has none, and the test key already says that the admin let them in); asking the database whether a key is for tests (the dashboard's login may not read keys, D-115, and one more function would answer strangers about keys); a trial request first (two requests, and the second could still be another one).
  **Trying out keys**: strangers share 10 tries in 10 seconds, and a key that worked has 20 of its own, so whoever is at work isn't shut out. A key has 43 random characters, so guessing one is hopeless anyway; the limit is for the load. *Chosen, not measured.* *Known limits*: strangers can use up the shared tries, as at the login; the limits are in memory and count per copy of the dashboard.
  **The key** is in the field and in that request only. The field isn't one for passwords, because browsers offer to keep those; its text is covered by a style, has no name that a form could send, and is emptied when the page is left.
- *Changes if* the dashboard gets a public address (M5): the console is then a public way to one answer of the engine, and its limits need a number for each address.

## D-145, D-146: Turns for a review, and an upper end per app
- **Proposed**: agent, 2026-12-29, issue 76. **Status**: Proposed; accepted by merging its PR. Replaces "blocks first, then challenges" of D-067. The 5 reviews a minute for a user and kind (D-122), the looks for a code (D-074) and how waiting ends (D-122) stay.
- **D-145, apps take turns, in an app four lanes, in a lane users.** The lanes are blocks, challenges, allowed actions with a sign, and allowed ones without. *Why*: in one line failed logins of 40 invented names put 200 reviews before the withdrawal that mattered. A block can wait longest of all, because the engine
  already stopped it; what was allowed has happened.
  - A turn is one review by the AI, or 20 records that needed none. *Assumption*: 20, about a second's work.
  - Of the users, by rounds: each waiting record gets the number of its round, one per user, and whoever comes joins the next one. Every 4th review of a lane is for the record that is there longest and wasn't tried yet. So a record's first review comes after at most 4 times as many reviews of its lane as older records wait there, and 4 more, whatever comes later, also when reviews fail. After a restart new names can come before others for a while, because the round that is on isn't stored; the bound still holds.
    *Rejected* (this PR's first version, P-157): work out from the last hour's reviews who waits longest. It could put off a record for ever, trusted the clock, and read past every record of known users.
    *Rejected*: only rounds. With many records of the same user before it and ever more new names, each round gets longer and a record's turn has no bound. *Rejected*: only the oldest first. That is the line that let the flood go first.
  - Every second turn of an app is for a block. *Why*: a person most wants to see a block explained. Behind 100 names in each kind it is the 201st review, 10 minutes, and with equal turns the 301st. A withdrawal with a sign pays for it: behind 60 names in each kind 180 reviews come before it. Behind failed logins of 40 names alone it stays the 2nd.
  - Whose turn it is among apps and lanes stays in the auditor's memory. *Rejected*: a table for it (it would have to be written for each look; a restart loses nothing that matters). The round of a record is a column of the queue, filled in by the auditor, so the engine's own write stays as it was.
  - *Rejected*: allowed actions always first (then a thief inside keeps blocks from being reviewed); the highest risk first (the withdrawal had 0.0, P-134); choosing by chance (nobody could say how long something waits).
- **D-146, at most 20 records of an app go to the AI in a minute**, `AUDITOR_REVIEWS_PER_MINUTE` for all apps alike. That is at most 28,800 a day for each app, and up to two calls for each. *Assumption*: 20, because one user can cause 15. What it costs in money depends on the provider's prices.
  Counted from the trace that is written before each try, so a failed try counts too. *Rejected*: a limit per day (an attacker uses it up in the morning, and nothing is reviewed until the next day); a number for each app in its settings (nobody asked for it yet, and it would change the contract).
  D-067 rejected a limit for all users together, because one flood would hold up everyone. With turns it doesn't: whoever the app's users are, each gets a share of the 20.
- *Changes if* real numbers show that ordinary use of an app needs more than 20 a minute: one line in `.env`.

## D-150 to D-152: The landing page
- **Proposed**: agent, 2026-12-29, issue 61. **Status**: Proposed. That the page is built in M2a is the developer's word (2026-12-28).
- **D-150, it is at `/welcome`, and `/` stays the analysts' start page.** Somebody without a login who opens `/` is still sent to the login, which now links to `/welcome`. "How to connect" leads back there too. *Rejected*: the landing page at `/` for people without a login. One address would then show two pages, an analyst whose login has ended
  would see an advertisement instead of the login, and a test that a review passed says that `/` leads to the login. Moving the start page to another address: every link and every open tab of an analyst would break.
  *Changes if* Sentinel gets a public address (M5): then `/` can lead a stranger to `/welcome` instead, one line in `proxy.ts` and one in that test.
- **D-151, its numbers come from one table, `attacks/security/RESULT.md`, "Numbers on the landing page".** `run docs` copies it to `lib/measured.json`, with the plain words for the holes that are only harder and for the tests that failed. A test counts each number again in the raw output it names, compares commit and day with the study's sentences about its runs, and fails on any other digit on the page. A number without its raw output in the repo doesn't go onto the page; that is why the answer time (11.0 ms) isn't there.
  So a new run of the study changes the table and nothing in the page. *Rejected*: numbers written into the page (they would soon be old); reading them out of the study's sentences (a reworded sentence would break the page).
- **D-152, a look of its own: green and light, with one typeface.** [auditor/dashboard/DESIGN.md](../auditor/dashboard/DESIGN.md) has the colours, type, spacing, tone, and what was rejected. It is the proposal for the redesign (D-054); no other page changes its look now. The styles are one CSS file with named values and not Tailwind classes, so that the redesign can take the names over.
  A new font, Schibsted Grotesk, is fetched while the dashboard is built, like the two before, and is our own file from then on.

## D-155: Blocked sessions without a user end first when room is needed
- **Proposed**: the coordinator, 2026-12-29, issue 78, for the developer to confirm. **Status**: Proposed; accepted by merging its PR. It changes one point of D-133, and the must-not of issues 70 and 78 that a blocked session never ends early.
- **Why nothing is lost**: the block, its record and the 24 hours in which it makes the device strict are in Postgres. The old number is refused until the block is over. Whoever is blocked could always start a new session anyway, and before a login strikes follow no device.
- **First, not last.** The coordinator's first answer was "last". Tried on a small part (300 KB, 45 seconds, one run each): 11 of 45 honest visitors kept their session, as many as when blocked sessions never end, because each newcomer then ends the oldest unblocked one, which is somebody who types. With "first" 45 of 45 did, so the coordinator changed it.
- **The same for more than 3 strikes without a question**, after the blocked ones. Such a session hears BLOCK when it asks before enough of them have faded, and a new one has no strikes. *Who could be hit*: a visitor who lost more than 10 batches in a row seven times; they get a new session without strikes.
- **3 strikes or fewer hold nothing** and end no session sooner. *Rejected, each measured with one run*, honest visitors who didn't get in:

  | Flood, three apps | Strikes hold while they fade (D-133) | They hold once, a minute at most | They hold nothing |
  |---|---|---|---|
  | 2.5 strikes, renewed every 40 seconds, 8 MB | 45 of 113 | 0 of 113 | 0 of 113 |
  | Half a strike, 20 tries a second, 4 MB | 40 of 48 | 42 of 48 | 0 of 48 |
  | The same, 8 MB | not run | 49 of 88 | 0 of 88 |

  *Why it is safe*: whoever loses such a session has no advantage over any new one, at the login neither. The device, its strictness and the blocks are not in the session (`test_who_loses_a_session_with_strikes_gains_nothing_over_any_new_session`).
- **An unsettled report no longer holds a blocked session.** Somebody with an account and a right code could make the app send one, and hold the session for 30 minutes. The note itself stays, because it stops the same report from counting after a lift (D-099); without the session the report counts nowhere.
- **Still never ended**: a session with a user, with an unsettled report when it isn't blocked, or with a request under way.
- **The case page says what happens when the session has ended meanwhile**, not whether it has. *Rejected*: a login for Redis in the dashboard (D-099), and a new column that the engine fills (a migration for one sentence).
- **A question in a blocked session that has ended counts for no user's limit.** Before a login anybody can name any user, and the ended session can't say anymore whether it had one.
- *Rejected*: a smaller blocked session (P-150: the flood would take half as long again, no more).

## D-156: Every hole that stays open has an issue and a target date
- **Decided**: the developer asked for it on 2026-12-29. The dates and which hole goes where are the coordinator's, from the plan's order. **Status**: Accepted; the dates are targets, not promises. If a milestone moves, its issue says why the date moved.
- **What it means**: what someone could fix is #83 to #97, listed with the days in the [threat model](../engine/docs/threat-model.md#what-stays-with-a-date). What no code of ours can remove, or what was chosen, is marked there as *a limit* and has no issue.
- *Why*: "still open" without a day says nothing about whether anybody will do it.
- *Rejected*: one date for all (what strangers can do matters before Sentinel is public, and what changes detection needs M3's numbers first, D-024); an issue for a limit (nobody could ever close it).

## D-160: Agents write as a GitHub App
- **Proposed**: coordinator, 2026-12-29. **Decided**: developer, 2026-12-29 ("let's setup the github app"). **Status**: Accepted. Replaces D-010.
- **Why**: GitHub hid the account OFF-rtk-bot, with every issue and PR it had written (P-168).
- **Decision**: agents write as the App `sentinel-agents-rtk`. It belongs to OFF-rtk and reaches only this repo: contents, issues, pull requests and
  workflows (write), checks and actions (read). The developer still approves and merges as OFF-rtk. What agents may never do doesn't change.
- **Rejected**: a new second account (it can be hidden the same way, and would look like a way around the first decision); the developer's own account (nobody
  could approve their own PRs, and a restriction would hit the main account).
- **The price**: the App can't see the project board, so the developer moves the cards, and it can't be assigned an issue (label `in-progress`).
  Its key is a file on the laptop: whoever has it can write to this repo until the developer deletes the key. The guard refuses shell commands that
  reach it, but it only catches mistakes: another tool, or a hidden path, can still read the file.
- **Numbers**: the developer had all 48 open issues and the open PRs posted again, with new numbers (2026-12-29 and 30). The old PRs that couldn't be
  merged one by one are in one joined PR. The docs keep the old numbers until GitHub has decided; then one PR corrects them.
