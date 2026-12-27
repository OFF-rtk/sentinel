# Implementation Plan: M0 Foundation

**Status**: approved by the developer, 2026-12-27
**Base commit**: `58aaccd` | **Date**: 2026-12-27 | **Spec**: `spec.md`

## How the code stands today
- The engine reaches its database only through three files: `engine/persistence/repository.py`, `model_store.py` and
  `audit_logger.py`. Its cache address already comes from `REDIS_URL` (`engine/persistence/connection.py`).
- The auditor writes traces in `auditor/api/agents/utils.py:49` and searches policies in `agents/intel.py:16`.
- The dashboard uses the hosted service for login, data and live updates (`app/login/page.tsx:25`,
  `app/page.tsx:93` and `:113`, `app/investigate/[id]/page.tsx:41-52`, `lib/supabaseServer.ts`, `proxy.ts:64`).
- **No checks run on GitHub now.** The import left the engine's workflow in `engine/.github/`, which GitHub ignores;
  it only reads `.github/` at the top of the repo.
- Two places open the removed location file: `engine/core/processors/context.py:61`, `persistence/audit_logger.py:51`.

## Design
- **Stack**: one `compose.yaml` at the top: Postgres with `pgvector`, Redis, engine, auditor API, dashboard. Ports
  open on this machine only. Data in named volumes.
- **Database**: plain SQL migrations in `db/migrations/`; one schema and one login per service.
- **Engine and auditor**: plain Postgres driver behind the existing class interfaces, so callers don't change.
- **Dashboard**: reads through its own server code, never the browser; polling for the live feed; login per D-019.
- **No behaviour change**: record decisions for fixed sessions on `v2.1`, then compare after the move (SC-004).

## Issues (one PR each)
| # | Issue | Serves | Needs |
|---|---|---|---|
| 1 | **Records and the v2.1 tag**: tag the import; move in the method, decisions, plan, problems, case study, posts and recovered planning, checked for private details; PR template | FR-001, FR-009, SC-005 | - |
| 2 | **Method tooling**: `sentinel-sdlc` adapted from OpsAgent (skills, plus a review skill, constitution, guard, citation check, board helper), labels, board | FR-010 | 1 |
| 3 | **Local stack and the engine**: compose, Postgres, Redis, migrations, seed data; engine off the hosted database; location file optional | FR-002 to FR-005, FR-007, FR-013, SC-001, SC-002, SC-004 | 1 |
| 4 | **Auditor and dashboard**: API, policy search, login and live feed off the hosted service | FR-003, FR-005, FR-006 | 3 |
| 5 | **Checks on every PR**: tests with Postgres and Redis containers, lint, types | FR-008, SC-003 | 3 |
| 6 | **Docs match the code**: D-1 to D-8, one version number, new folder paths | FR-011 | 4, 5 |
| 7 | **System spec and design**: rewritten from the recovered v2 planning, with a diagram | FR-012 | 1 |
| 15 | **Checks for the auditor and dashboard**: the two checks that issue 5 left off, and what lint and types find in `auditor/`. Added after the plan; approved by the developer in chat, 2026-12-27 | FR-008, SC-003 | 4, 5 |

Order: 1, then 2 and 3, then 4 and 5, then 15, then 6. Issue 7 fits in any free slot. At most 2 at once.

## After M0
The developer runs the security-test session and their own attack scripts on the `v2.1` tag, locally (D-025). Then M1 starts.

## What only the developer can do
- Create the GitHub Project board and give OFF-rtk-bot write access to it (issue 2).
- Make the checks required on `main` once they exist (issues 5 and 15).

## Questions for the developer (all four answered 2026-12-27: as recommended)
1. Redis as a local container too (D-018)? Recommended: yes.
2. Login inside our own apps (D-019)? Recommended: yes, and passkeys later.
3. Publish the audit in issue 1? Recommended: not yet; until its findings are fixed, the audit and problems P-007 to
   P-013 stay out of the public repo (D-026).
4. `how-i-work.md` is unconfirmed notes about the developer. Publish it? Recommended: keep it local until confirmed.

## Risks
- Replacing storage could change decisions without anyone noticing: covered by the SC-004 comparison.
- Memory: OpsAgent's containers may be running too; sessions check before starting the stack.
