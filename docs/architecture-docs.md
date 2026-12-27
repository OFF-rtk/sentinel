# Architecture docs: what describes what, and when to update it

Every doc that describes how Sentinel is built. **A change that makes any of these wrong updates them in the same
PR.** The PR description lists which docs it changed, or says "no architecture docs affected" and why.
Reviewers check this, and a PR that leaves a doc stale is sent back.

Paths are in the monorepo `OFF-rtk/sentinel`.

## System level (the whole platform)

| Doc | Describes | Update when |
|---|---|---|
| `README.md` | What Sentinel is, how to run it, the folders, the headline results | A component, port or start command changes; new results |
| `docs/architecture/system-overview.mmd` (+ rendered view) | All components and how they connect | Any component, connection, data store or trust boundary changes |
| `specs/000-system/spec.md` | What the platform must do and why | What is being built changes (spec first, then code) |
| `docs/case-study-draftkings-2022.md` | What Sentinel can show against the 2022 attack | A result changes, or a change affects any phase of the attack |

The system diagram is recovered from the v2 planning (`docs/history/v2-planning/docs/architecture/`) and rewritten
in M0. When Sentinel becomes a platform in M2 (D-016), this level gains: the tenant model (API keys, per-app
settings, data isolation), the SDK integration contract, and the developer quickstart.

## Engine (`engine/`)

| Doc | Describes | Update when |
|---|---|---|
| `engine/README.md` | Overview, quick start, API summary | Setup, API or components change |
| `engine/docs/architecture.md` | Components, scaling, storage layout | Components, storage or deployment change |
| `engine/docs/data-flow.md` | How events move from the browser to a decision | Ingestion, batching or the evaluate path changes |
| `engine/docs/decision-engine.md` | Risk fusion, thresholds, modes, lifecycle | Any threshold, weight, signal or decision rule changes |
| `engine/docs/learning-safety.md` | When models learn, and poisoning defences | Learning rules or model storage change |
| `engine/docs/storage.md` | Redis keys, database tables and logins (all services, `db/`), ban lifecycle | Any key, table, schema or expiry changes |
| `engine/assets/README.md` | The optional location file and how to add it | The file, its path or its download changes |
| `engine/docs/api.md` | `/stream/*` and `/evaluate` contracts | Any request or response format changes |
| `engine/docs/threat-model.md` | What is and isn't defended | A defence is added or removed, or the attacker levels change |
| `engine/docs/testing.md` | Test strategy and what the tests guarantee | Test layout, CI or the eval harness changes |
| `engine/docs/sentinel_middleware.md` | How a client integrates | The SDK or the integration flow changes (becomes the SDK guide in M2) |
| `engine/docs/overview.md`, `engine/docs/README.md` | Doc index and summary | Docs are added, removed or renamed |
| `engine/docs/roadmap.md` | Done, known limits, next | A milestone closes |
| `engine/bugs.md` | Engine bug history | Superseded by `docs/journal/problems.md`; kept as history, statuses corrected in M0 |

## Auditor (`auditor/`)

| Doc | Describes | Update when |
|---|---|---|
| `auditor/README.md` | The two services and how they deploy | Components or setup change |
| `auditor/api/README.md` | The review pipeline, models, policy search | Pipeline steps, the review queue, models, prompts, policies or the decision rules change |
| `auditor/dashboard/README.md` | The analyst dashboard | Screens, auth or data feed change |

## Attacks (`attacks/`)

| Doc | Describes | Update when |
|---|---|---|
| `attacks/README.md` | The bots and how to run them | A bot or attack level is added or changed |

## Legacy (`legacy/vault-treasury/`)

Frozen. Not updated, except to mark it replaced. Its docs describe the old demo app only.

## Not architecture docs (kept current by their own rules)

`.claude/` (method, knowledge base, decisions) and `docs/journal/` (problems, how I work, posts).
