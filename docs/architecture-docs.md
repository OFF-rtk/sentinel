# Architecture docs: what describes what, and when to update it

Every doc that describes how Sentinel is built. **A change that makes any of these wrong updates them in the same
PR.** The PR description lists which docs it changed, or says "no architecture docs affected" and why.
Reviewers check this, and a PR that leaves a doc stale is sent back.

Paths are in the monorepo `OFF-rtk/sentinel`.

## System level (the whole platform)

| Doc | Describes | Update when |
|---|---|---|
| `README.md` | What Sentinel is, how to run it, the folders, the headline results | A component, port or start command changes; new results |
| `docs/architecture/system-design.md` (diagrams in the page) | The goal for M1 to M5: parts, contracts, storage, trust, failure, milestones | Any part, connection, data store or trust boundary changes; a milestone's plan decides otherwise |
| `specs/000-system/spec.md` | What the platform must do and why | What is being built changes (spec first, then code) |
| `docs/api/README.md`, `errors.md`, `settings.md` | The contract for apps, `/v1` | Any address, field, word, limit or setting changes. `openapi.v1.json` is made by `python -m v1.saved_copy`; tests run the examples and compare the words |
| `docs/quickstart.md` | How a developer protects a first action | The example in `sdk/example/` changes (a test compares them), or a command or an error it names |
| `auditor/dashboard/lib/docs.json` | The copy of the quickstart and the three docs of `docs/api/` that "How to connect" shows | Any of the four changes: `npx pnpm@10.34.10 run docs` in `auditor/dashboard/`. A test compares them |
| `auditor/dashboard/lib/measured.json` | The copy of the landing page's numbers, open holes and failed tests, from three tables in `attacks/security/RESULT.md` | A newer run of the study: change the table, then the same command. A test counts each number again in its raw output |
| `docs/case-study-draftkings-2022.md` | What Sentinel can show against the 2022 attack | A result changes, or a change affects any phase of the attack |

The system design says where Sentinel is going; the engine and auditor docs say what runs now.

## Ready-made code (`sdk/`)

| Doc | Describes | Update when |
|---|---|---|
| `sdk/README.md` | Every option and call, what the code does by itself, what leaves the page, how to test it | Any of these changes |

## Engine (`engine/`)

| Doc | Describes | Update when |
|---|---|---|
| `engine/README.md` | Overview, quick start, API summary | Setup, API or components change |
| `engine/docs/architecture.md` | Components, scaling, storage layout | Components, storage or deployment change |
| `engine/docs/data-flow.md` | How events move from the browser to a decision | Ingestion, batching or the evaluate path changes |
| `engine/docs/decision-engine.md` | Risk fusion, thresholds, modes, lifecycle | Any threshold, weight, signal or decision rule changes |
| `engine/docs/learning-safety.md` | When models learn, and poisoning defences | Learning rules or model storage change |
| `engine/docs/storage.md` | Redis keys, database tables and logins (all services, `db/`), how a block starts and ends | Any key, table, schema or expiry changes |
| `engine/assets/README.md` | The optional location file and how to add it | The file, its path or its download changes |
| `engine/docs/api.md` | `/stream/*` and `/evaluate`, the older addresses | Any request or response format changes |
| `engine/docs/threat-model.md` | What is and isn't defended | A defence is added or removed, or the attacker levels change |
| `engine/docs/testing.md` | Test strategy and what the tests guarantee | Test layout, CI or the eval harness changes (`engine/tests/README.md` lists the folders) |
| `engine/docs/sentinel_middleware.md` | How a client integrates | `/stream/*`, `/evaluate` or their integration flow changes. New apps use `docs/quickstart.md` |
| `engine/docs/overview.md`, `engine/docs/README.md` | Doc index and summary | Docs are added, removed or renamed |
| `engine/docs/roadmap.md` | Done, known limits, next | A milestone closes |
| `engine/bugs.md` | Engine bug history | Superseded by `docs/journal/problems.md`; kept as history |

## Auditor (`auditor/`)

| Doc | Describes | Update when |
|---|---|---|
| `auditor/README.md` | The two services and how they deploy | Components or setup change |
| `auditor/api/README.md` | The review pipeline, models, policy search | Pipeline steps, the review queue, models, prompts, policies or the decision rules change |
| `auditor/dashboard/README.md` | The analyst dashboard | Screens, auth or data feed change |
| `auditor/dashboard/DESIGN.md` | The look and the tone of the landing page, the proposal for the redesign | A colour, a typeface, a spacing or the tone changes; the redesign decides otherwise |

## Attacks (`attacks/`)

| Doc | Describes | Update when |
|---|---|---|
| `attacks/README.md` | The bots and how to run them | A bot or attack level is added or changed |
| `attacks/security/README.md` | The attack study: setup of the test copy, every script and its command, the limits | A test, a port, a container name or an address it uses changes |
| `attacks/security/RESULT.md` | Every hole: what was done, expected and found, and its fix | A hole is found, or a fix is merged: add the result after the fix, its commit and its PR. A newer whole run also changes "Numbers on the landing page" |

## Measurement (`eval/`)

| Doc | Describes | Update when |
|---|---|---|
| `eval/auditor/README.md` | The cases, the measuring tool, how each version is run, the limits | A case format, a command, a way to run a version or a limit changes; the auditor stores its result differently |

## Legacy (`legacy/vault-treasury/`)

Frozen. Not updated, except to mark it replaced. Its docs describe the old demo app only, and are not kept true: its
`docs/updates.md`, for example, says events are collected for 150 ms, and its code waits 300.

## Not architecture docs (kept current by their own rules)

`.claude/` (method, knowledge base, decisions) and `docs/journal/` (problems, how I work, posts).
