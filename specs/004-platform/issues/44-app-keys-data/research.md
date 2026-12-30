# Trace Brief: Every app has its own keys and data

**Spec**: `specs/004-platform/spec.md` | **Traced at commit**: `bea88d2` (M1 as built, and the auditor's chain) | **Date**: 2026-12-28
**Citation check**: passed on 2026-12-28. The lines are those of `bea88d2`; this issue then moves many of them

## Scope traced
- Everything that has to know the app: each table, each Redis name, each query, each login (FR-003); the key (FR-001, FR-002); the limits (FR-004); the lookup of blocks (a lifted one).
- Not traced: how a risk is worked out. Nothing here touches it (SC-007).

## Entry points
- Every request with the app key, checked before the body is read (`engine/main.py:187-209`)
- The auditor's one thread takes records from its queue (`auditor/api/main.py:137-139`)
- The dashboard's two data routes (`auditor/dashboard/app/api/logs/route.ts:21`, `auditor/dashboard/app/api/logs/[id]/route.ts:15`)
- `db/migrate.py`, at every start of the stack (`compose.yaml:49-51`)

## Behaviour today
**The key**
- One key from the environment, at least 32 characters, else the engine doesn't start (`engine/main.py:76-81`). Its hash is read once (`engine/main.py:89`)
- The given key is hashed, and the two hashes are compared in constant time (`engine/main.py:204-209`)
- The engine gets the key from `.env` through compose (`compose.yaml:70`)

**Tables that hold something of an app**

| Table | Key today | Written by | Read by |
|---|---|---|---|
| `engine.user_context` | user (`db/migrations/0002_engine.sql:6`) | engine, `engine/persistence/repository.py:27` | engine, `engine/persistence/repository.py:25` |
| `engine.user_behavior_models` | user and type (`db/migrations/0002_engine.sql:25`) | engine, `engine/persistence/model_store.py:48-77` | engine, `engine/persistence/model_store.py:37-45` |
| `engine.user_behavior_models_before_proof` | as above (`db/migrations/0010_models_from_proven_sessions.sql:4`) | nobody any more | nobody: only the owner |
| `engine.audit_logs` | a random event ID (`db/migrations/0002_engine.sql:30`) | engine, `engine/persistence/audit_logger.py:32` | dashboard; the trigger |
| `engine.blocks` | number; indexes by session and by user and device (`db/migrations/0008_blocks.sql:15-16`) | engine, `engine/persistence/audit_logger.py:34-38` | engine, `engine/persistence/audit_logger.py:41-48` |
| `auditor.review_queue` | number | the trigger (`db/migrations/0007_reviews.sql:37-43`) | auditor, `auditor/api/agents/reviews.py:16-42` |
| `auditor.reviews` | event ID (`db/migrations/0007_reviews.sql:9`) | auditor, `auditor/api/agents/reviews.py:48-52` | auditor; dashboard |
| `auditor.agent_traces` | number (`db/migrations/0003_auditor.sql:4`) | auditor, `auditor/api/agents/utils.py:29-32` | dashboard, `auditor/dashboard/app/api/logs/[id]/route.ts:22` |

- Without an app: `auditor.documents` (Sentinel's own policies, `db/migrations/0003_auditor.sql:15`) and the four tables of the dashboard's logins (`db/migrations/0004_dashboard.sql:4`, `db/migrations/0006_dashboard_login.sql:10`)

**Redis names**, all of them without an app
- Session, typing, mouse, lock, kept answer (`engine/persistence/session_repository.py:169-182`); refused batches (`engine/persistence/session_repository.py:383-384`)
- The list of a user's sessions (`engine/persistence/session_repository.py:280-281`, `engine/persistence/session_repository.py:332`)
- Counters per second, for session and user (`engine/persistence/session_repository.py:451-467`)
- Strict devices and last places, under one hash of user and device together (`engine/persistence/session_repository.py:353-354`, `engine/persistence/repository.py:74-75`).
  Whoever has to delete a user can't find these names
- The ID of a question comes from the app (`engine/persistence/session_repository.py:181-182`), so two apps can use the same one

**Not in a table or in Redis**
- The lock around learning is kept per user and type in memory (`engine/persistence/model_store.py:208-212`)

**The way to Postgres**
- One function runs every statement of the engine, each saved at once (`engine/persistence/database.py:50-67`, `engine/persistence/database.py:97`), over up to 4 kept connections. A kept one is tried with `SELECT 1` first
  (`engine/persistence/database.py:69-85`), so a statement costs two trips today
- Learning runs in the thread of its request, after the session's lock (`engine/core/orchestrator.py:876`)

**Limits**
- Per session and per user in a second (`engine/persistence/session_repository.py:441-459`), checked after the session was read (`engine/main.py:312-321`, `engine/main.py:458-474`). `POST /sessions` has none (`engine/main.py:243-251`)
- All requests share 40 threads (the library's default), and a request waits up to a second for another one of its session (`engine/persistence/session_repository.py:149`). So 40 waiting requests of one app hold up everybody

**Blocks**
- A block counts by time only (`engine/persistence/audit_logger.py:41-48`). Nothing can mark it as lifted

**The auditor's limits**
- 5 blocks and 5 other records per user ID and minute (`auditor/api/agents/reviews.py:16-27`)

**Rights**
- The engine can't read or change records, nor change a block but for one column (`db/migrations/0002_engine.sql:37-39`, `db/migrations/0008_blocks.sql:19`); the auditor and the dashboard as in `db/migrations/0007_reviews.sql:22-23`.
  No table has a rule per row

## Completeness claims
- All tables of the engine and the auditor are in the table above: `grep -rn "CREATE TABLE" db/migrations` returned 13, of which 8 are above, 1 is `auditor.documents` and 4 belong to the dashboard's logins
- All statements of the engine go through one function: `grep -rn "\.execute(" engine/persistence engine/core engine/main.py` returned, outside `database.py`, only calls of it and of Redis pipelines
- Nothing knows an app: the search in `specs/004-platform/research.md`, run again, returned nothing

## Not verifiable locally
- How many requests a real app sends at once

## Open questions
- D-081, D-083, D-085 and D-086 are open (the developer). None blocks, see "How to turn around" in the PR
