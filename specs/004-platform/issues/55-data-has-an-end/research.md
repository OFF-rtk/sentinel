# Trace Brief: Data has an end, and a user can be deleted

**Spec**: `specs/004-platform/spec.md` | **Traced at commit**: `f25de8d` | **Date**: 2026-12-29
**Citation check**: passed on 2026-12-29. The lines are those of `f25de8d`; this issue then moves some of them

## Scope traced
- Where a user is kept, in Postgres, Redis, the process and the logs (FR-014, US4.2 to US4.4, SC-005).
- How a model is opened and how often it is read for one question (FR-015).
- How records wait for a review, and why nothing ends that (P-107).
- Not traced: how a decision is made. It must stay the same.

## Entry points
- The contract's addresses. None deletes a user (`engine/v1/routes.py:77-98`)
- The engine's start. No job runs beside the requests (`engine/main.py:88-108`)
- A learned model is opened for each batch with keys (`engine/core/orchestrator.py:252-261`)
- The auditor takes the next record from its queue (`auditor/api/main.py:119-150`)

## Behaviour today
**Postgres: what holds a user**
- `engine.user_context`: proven devices, and three columns that nobody reads since 0009 (`db/migrations/0002_engine.sql:5-12`, `db/migrations/0009_proven_devices.sql:1-4`)
- `engine.user_behavior_models`, and the ones set aside, which no service may read (`db/migrations/0002_engine.sql:15-26`, `db/migrations/0010_models_from_proven_sessions.sql:4-6`)
- `engine.audit_logs`: name, session, address, place, device, browser and what the app sent along (`engine/persistence/audit_logger.py:253-298`)
- `engine.blocks`: name, session and device. Its row points to its record (`db/migrations/0008_blocks.sql:3-15`)
- `engine.outcomes`: name, session, the app's own number, and a fingerprint made from all of it (`db/migrations/0016_contract.sql:112-126`, `engine/v1/desk.py:47-48`)
- `auditor.review_queue`: a copy of the whole record (`db/migrations/0005_review_queue.sql:4-8`)
- `auditor.reviews` (name, reason) and `auditor.agent_traces` (the model's texts, and the text it got) (`db/migrations/0007_reviews.sql:6-18`, `auditor/api/main.py:76-86`)
- `dashboard.verdicts` and `dashboard.lifts`: a reason in free text. `dashboard.looks` names only the analyst (`db/migrations/0017_lifts.sql:5-29`)
- The auditor saves a result with another connection than the one that holds the queue's row, and removes the row last (`auditor/api/main.py:130-150`). So while the row is there, a review can still write the old name

**Redis**
- Names with a session, with the user, or with the user hashed (`engine/persistence/session_repository.py:9-22`, `engine/persistence/connection.py:28-31`)
- The last place lasts 25 hours, longer than SC-005 allows after a deletion (`engine/persistence/repository.py:44`)
- `save` writes nothing when the session is gone, so a request that was on its way brings nothing back (`engine/persistence/session_repository.py:301-302`)

**After a session is gone**
- Its block still answers, by session and user (`engine/main.py:395-399`). So a block needs its name until it ends
- A question that waited for its answer is learned after the lock (`engine/core/orchestrator.py:980`), so a model can come back after a deletion

**Logs**
- The model store names the user in six lines, and in the text of `DamagedModel` (`engine/persistence/model_store.py:140-277`)
- Errors are logged with their text (`engine/main.py:353`, `engine/v1/routes.py:44`). Postgres puts the values of a refused row in it
- uvicorn writes the path of each request. In `DELETE /v1/users/{id}` that is the name (`engine/Dockerfile:47`)

**Models**
- `pickle.loads` runs on what the database holds. The checksum beside it can be changed together with it (`engine/persistence/model_store.py:148-162`)
- One question reads up to 4 times: the identity model to judge, the count, then each model to learn (`engine/core/orchestrator.py:675`, `engine/core/orchestrator.py:830`, `engine/core/orchestrator.py:845`)
- A damaged model asks for proof, and only a proof replaces it (`engine/persistence/model_store.py:171-184`)

**The review queue**
- 5 reviews a minute for one user of an app, the rest waits (`auditor/api/agents/reviews.py:12`, `auditor/api/agents/reviews.py:19-30`)
- A row leaves only after its review (`auditor/api/main.py:149`)

## Completeness claims
- Nothing deletes a row because of its age: `grep -rn "DELETE FROM" engine auditor db --include=*.py --include=*.sql` without tests returned the damaged model, the finished review, the move in 0010, the policies, and the seed's own examples
- Every name in Redis is made by one function: `grep -rn "name_of(" engine --include=*.py` returned the repository, the session repository and its definition

## Not verifiable locally
- Copies outside of the database: backups, and the space Postgres keeps until it tidies up. There is no deployment yet

## Open questions
- None blocks. Times that the plan doesn't name are listed as assumptions in the PR
