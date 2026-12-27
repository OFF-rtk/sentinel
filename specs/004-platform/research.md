# Trace Brief: M2a The platform

**Spec**: `spec.md` | **Traced at commit**: `1fb6a5a` | **Date**: 2026-12-27
**Citation check**: passed on 2026-12-27 (44 citations)

> Issues 21, 22, 23 and 25 of M1 are not built yet and will change most of the engine code cited here. Each M2a issue traces again before it starts.
> What M1 *will* do is quoted from its plan and is not a fact about code.

## Scope traced
- How apps are told apart, what is stored under which name, how behaviour travels, what a record holds, how models are loaded, what is deleted, what
  the dashboard may do (FR-001 to FR-019).
- Not traced: how a score is worked out (unchanged), the auditor's prompts (M1b).

## Entry points
- Engine: `/stream/keyboard`, `/stream/mouse`, `/evaluate`, open to any caller today (`engine/main.py:114`, `engine/main.py:147`, `engine/main.py:184`)
- Auditor: one thread takes records from its queue (`auditor/api/main.py:125-133`). A trigger fills the queue (`db/migrations/0007_reviews.sql:45-47`)
- Dashboard: two read-only data routes (`auditor/dashboard/app/api/logs/route.ts:16`, `auditor/dashboard/app/api/logs/[id]/route.ts:15`)

## Behaviour today
- Redis names hold a session, user or question ID and no app (`engine/persistence/session_repository.py:139-152`, `engine/persistence/repository.py:162-172`)
- The ban's name holds only the user ID (`engine/main.py:198`, `engine/core/orchestrator.py:948`)
- Devices are stored per user ID alone, and models per user ID and type (`db/migrations/0002_engine.sql:5-6`, `db/migrations/0002_engine.sql:25`)
- The auditor's limit of 5 reviews a minute counts per user ID (`auditor/api/agents/reviews.py:20-23`)
- One database login serves the whole engine, and it runs each statement on its own with a connection that is used again
  (`engine/persistence/database.py:38-45`)
- The service is a free text sent with the question, and it only ends up in the record (`engine/core/schemas/inputs.py:101`, `engine/persistence/audit_logger.py:180`)
- A session's state holds no user, device or app (`engine/persistence/session_repository.py:34-62`)
- Limits are 0.50/0.85 normally, 0.40/0.75 after a challenge and 0.60/0.92 for a trusted session (`engine/core/orchestrator.py:59-65`)
- A key event carries the key itself (`engine/core/schemas/inputs.py:38`). The engine uses it to pair a press with its release and to count deletions
  (`engine/core/processors/keyboard.py:126-133`, `engine/core/processors/keyboard.py:139`)
- A capital letter whose shift key is released first comes as "A" down and "a" up, so by this code it is never paired: names must match exactly
  (`engine/core/processors/keyboard.py:139`). Read, not run
- The first sample of typing needs 50 key presses (`engine/core/processors/keyboard.py:153-160`)
- The old demo page sends the typed key in clear, skips password, phone and number fields, and sends about every 300 ms
  (`legacy/vault-treasury/frontend/src/components/sentinel/SentinelProvider.tsx:18`, `legacy/vault-treasury/frontend/src/components/sentinel/SentinelProvider.tsx:22`,
  `legacy/vault-treasury/frontend/src/components/sentinel/SentinelProvider.tsx:125-129`)
- It sent its events to its own backend, which passed them on. So the way through the app's server has been used before
  (`legacy/vault-treasury/frontend/src/components/sentinel/SentinelProvider.tsx:78`, `legacy/vault-treasury/backend/src/sentinel/sentinel.service.ts:85-94`)
- There the browser chose the session ID, in a cookie that scripts can read (`legacy/vault-treasury/frontend/src/components/sentinel/SentinelProvider.tsx:39-51`)
- The old typing challenge was checked in the page only: 90% of the length and 85% of the characters were enough
  (`legacy/vault-treasury/frontend/src/components/sentinel/ChallengeModal.tsx:23-30`)
- When Sentinel failed, the old backend always asked for a challenge, whatever the action (`legacy/vault-treasury/backend/src/sentinel/sentinel.service.ts:215-218`)
- A model from the database is unpacked with `pickle` after a comparison with a checksum that is stored beside it
  (`engine/persistence/model_store.py:154-164`). Who can write the model can write the checksum
- A model is saved only if its version is still the one that was read, so two engine processes can lose a sample but not mix two saves
  (`engine/persistence/model_store.py:65`, `engine/persistence/model_store.py:233-237`)
- A question can load the same typing model up to four times: for the start-up rule, before learning, on a challenge, and while learning
  (`engine/core/orchestrator.py:552`, `engine/core/orchestrator.py:845`, `engine/core/orchestrator.py:876`, `engine/persistence/model_store.py:294`)
- The saved devices in Redis get no end time (`engine/persistence/repository.py:111`, `engine/persistence/repository.py:157`)
- The engine's login can add records but not read, change or delete them (`db/migrations/0002_engine.sql:39`)
- The auditor's login can add a review but not change it, and the dashboard can only read reviews (`db/migrations/0007_reviews.sql:22-23`)
- Only the role "admin" gets data in the dashboard (`auditor/dashboard/lib/access.ts:10-15`)
- A database function that runs with its owner's rights is already used, for the review queue (`db/migrations/0007_reviews.sql:37-43`)

## Completeness claims
- Nothing in the engine, the tables, the auditor or the dashboard knows about apps: `grep -rnE "\b(app_id|tenant)\b"` over `engine/core`,
  `engine/persistence`, `engine/main.py`, `db`, `auditor/api/agents`, `auditor/api/main.py`, `auditor/dashboard/lib` and `auditor/dashboard/app` returned nothing
- No data is deleted because it is old: `grep -rniE "DELETE FROM|TRUNCATE"` over the same folders returned 3 statements, for a finished queue entry, a damaged
  model, and the policies that are stored again at each start
- `pickle` reads data in one place: `grep -rn "pickle.loads" engine/core engine/persistence` returned `model_store.py` line 164

## From outside the code (read 2026-12-27, as search summaries of the pages)
- Postgres: with row security on and no policy that fits, no row is visible or can be changed. Superusers and the table's owner get around it
  ([row security](https://www.postgresql.org/docs/current/ddl-rowsecurity.html), [CREATE POLICY](https://www.postgresql.org/docs/18/sql-createpolicy.html)).
  The engine's login is neither
- Python: `pickle` is not secure; its documentation suggests signing the data with `hmac` and checking that before unpacking
  ([pickle](https://docs.python.org/3/library/pickle.html))
- Fingerprint, which sells browser identification, tells customers to send its requests through their own domain because of ad blockers
  ([its docs](https://docs.fingerprint.com/docs/adblockers)). A vendor's statement, not a measurement

## Not verifiable locally
- What M1's issues 21, 22, 23 and 25 will look like. Their merged code shows it.
- How long an answer takes with the record saved first, and what passing behaviour through the app's server costs. M3 measures both.
- Whether the old demo app is online anywhere (D-053). The developer knows.

## Open questions
- Does behaviour go through the app's server or straight to Sentinel? (non-blocking for issues 1 to 5; the developer: D-080)
- Must decisions go on while Postgres is down? (non-blocking; the developer: D-081)
- May the admin screen and each app's own analysts wait? (non-blocking; the developer: D-083)
