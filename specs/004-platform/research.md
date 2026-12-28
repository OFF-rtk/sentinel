# Trace Brief: M2a The platform

**Spec**: `spec.md` | **Traced at commit**: `22d3574`, and again where `25-part-down` and issue 42 changed the engine after it (issues 18 to 25 of M1, and 26, 27 and 37 of M1b, together for the first time) | **Date**: 2026-12-28
**Citation check**: passed on 2026-12-28 (86 citations), and each cited line of today's code was read again

> The first trace (2026-12-27, `1fb6a5a`) was made before M1's issues 21, 22, 23 and 25 existed. This one replaces it. All of it was read, not run. Issue 42
> is in it since `d8caf89`. A small issue for the auditor (45) still changes some of this code, so each M2a issue traces again before it starts.

## Scope traced
- How apps are told apart, what is stored under which name, how behaviour travels, what a record holds, how models are loaded, what is deleted, what a block leaves behind,
  what is reviewed, what the dashboard may do (FR-001 to FR-019).
- Not traced: how a score is worked out, the auditor's prompts (M1b).

## Entry points
- Engine: `/sessions`, `/sessions/{id}/proof`, `/stream/keyboard`, `/stream/mouse`, `/evaluate` (`engine/main.py:243`, `engine/main.py:255`, `engine/main.py:342`, `engine/main.py:373`, `engine/main.py:408`).
  Every address but `/health` needs the app key (`engine/main.py:187-209`)
- Auditor: one thread takes records from its queue (`auditor/api/main.py:137-139`). A trigger fills the queue (`db/migrations/0007_reviews.sql:45-47`)
- Dashboard: two read-only data routes (`auditor/dashboard/app/api/logs/route.ts:21`, `auditor/dashboard/app/api/logs/[id]/route.ts:15`)

## Behaviour today
**Apps, names and limits**
- There is one app key, from the environment. The engine keeps its hash in memory and reads it once, at the start (`engine/main.py:76-81`)
- Redis names hold a session, user or question ID, or a hash of user and device, and no app (`engine/persistence/session_repository.py:169-182`, `engine/persistence/session_repository.py:353-354`,
  `engine/persistence/session_repository.py:332`, `engine/persistence/repository.py:74-75`)
- Blocks hold session, user and device, and no app (`db/migrations/0008_blocks.sql:3-15`). Devices are stored per user ID, models per user ID and type
  (`db/migrations/0009_proven_devices.sql:4`, `db/migrations/0002_engine.sql:25`)
- Limits per second are per session (20 batches, 10 questions) and per user (60 and 30) (`engine/persistence/session_repository.py:152-155`). The two old formats are counted as two
  batches: one for keys, one for the mouse
- `POST /sessions` has no limit. A user has at most 20 sessions, and one more ends the one unused for the longest time (`engine/persistence/session_repository.py:343-344`). An empty session is
  about 600 characters (counted from its fields)
- The auditor reviews 5 blocks and 5 other records per user ID and minute (`auditor/api/agents/reviews.py:11`, `auditor/api/agents/reviews.py:20-23`)
- All statements of the engine go through one function, each on its own and saved at once, over connections that are used again (`engine/persistence/database.py:50-67`,
  `engine/persistence/database.py:97`). So a setting per transaction has one place to go

**Sessions and proof**
- A session needs a user from the start (`engine/core/schemas/inputs.py:212`), and one without a user counts as never started (`engine/persistence/session_repository.py:409-412`)
- Whether a device is strict is read once, when the session starts, for that user and device (`engine/persistence/session_repository.py:330-331`)
- A session doesn't know when it started (`engine/persistence/session_repository.py:51-78`). The record's age of the session comes from the app's question (`engine/persistence/audit_logger.py:198-204`)
- The app's proof drops what was typed before, makes the device known and answers every CHALLENGE of the session for 5 minutes (`engine/main.py:264-274`, `engine/core/orchestrator.py:94`,
  `engine/core/orchestrator.py:550`). It doesn't say which action it was for
- Batches, questions and proofs of one session run one after the other. Each waits up to 1 second for the one before it (`engine/persistence/session_repository.py:189-205`,
  `engine/persistence/session_repository.py:149`)
- An answer is kept for 60 seconds for the same question (`engine/persistence/session_repository.py:484`)

**Decisions and blocks**
- A risk only decides between ALLOW and CHALLENGE: 0.50 normally, 0.40 after a challenge, 0.60 for a trusted session on a known device (`engine/core/orchestrator.py:62-69`,
  `engine/core/orchestrator.py:480`). No risk blocks, and since issue 42 no two signs together (D-073, `engine/core/orchestrator.py:530`, `engine/core/orchestrator.py:550`). Only three rules do: strikes, a robot's
  line, and a forbidden action (`engine/core/orchestrator.py:487-493`)
- A block stops one session for an hour. For 24 hours the same user's sessions on that device are asked for proof (`engine/persistence/audit_logger.py:28-29`, `engine/persistence/audit_logger.py:41-48`)
- **What led to a block stays in the session.** The mouse score only ever goes up (`engine/core/orchestrator.py:325`), a proof takes back only a jump (`engine/persistence/session_repository.py:119-122`),
  and a robot's line blocks at every question (`engine/core/orchestrator.py:490-491`). A BLOCK also adds two strikes and ends the session's own proof (`engine/core/orchestrator.py:674-678`). So by this code, a session whose
  block is only ignored is blocked again at its next question. Read here; the reviewer of PR 46 also ran it, by removing the block's row
- The guide's client asks nothing more after a BLOCK until the user logs in again (`engine/docs/sentinel_middleware.md:775-776`)
- Skipped batches (more than 10 numbers) are half a strike, and what was collected is dropped (`engine/core/orchestrator.py:178-184`, `engine/core/orchestrator.py:251-252`). A batch that comes
  after a later one is refused (`engine/core/orchestrator.py:171-175`)

**When a part is away**
- The session is saved in Redis, then the record with its block in Postgres. If the record fails, the session is put back and there is no answer (`engine/core/orchestrator.py:867-872`)
- Every question reads blocks and known devices from Postgres (`engine/main.py:477`, `engine/core/orchestrator.py:457`)
- A Postgres statement may take 2 seconds (`engine/persistence/database.py:22`), so an answer can come after an app has stopped waiting

**Typing and models**
- A key event carries the key itself (`engine/core/schemas/inputs.py:97`). The engine uses it to pair a press with its release and to count deletions, by the names `Backspace` and `Delete`
  (`engine/core/processors/keyboard.py:158`, `engine/core/processors/keyboard.py:171`, `engine/core/processors/keyboard.py:114`)
- A capital letter whose shift key is released first comes as "A" down and "a" up, so by this code it is never paired. When fewer than 40 of 50 presses are complete, the typing is
  unreadable and the user is asked for proof (`engine/core/processors/keyboard.py:192-195`, `engine/core/orchestrator.py:535-536`). Read, not run
- The first sample of typing needs 50 key presses (`engine/core/processors/keyboard.py:182-183`)
- A model from the database is unpacked with `pickle` after a comparison with a checksum that is stored beside it (`engine/persistence/model_store.py:152-154`). Who can write the
  model can write the checksum
- A model that can't be read asks for proof, and is deleted after one (`engine/persistence/model_store.py:168-175`)
- A question reads the identity model to judge (`engine/core/orchestrator.py:580`), and both models once more to learn, before the answer is sent
  (`engine/core/orchestrator.py:876`, `engine/persistence/model_store.py:248`)
- Models learned before issue 23 are set aside in a table that no service may read (`db/migrations/0010_models_from_proven_sessions.sql:4-6`)

**Records, reviews and rights**
- The service, the action and the role are texts of the app (`engine/core/schemas/inputs.py:160-161`, `engine/core/schemas/inputs.py:260`)
- A quiet record is cleared without a review only for the role `customer`, with a session age of at most 8 hours and an action in a plain form that no policy names
  (`auditor/api/agents/triage.py:26-32`, `auditor/api/agents/record.py:30`)
- Of an app's own details, a model sees only the listed ones (`auditor/api/agents/record.py:60-76`)
- User IDs stand in the engine's log lines (`engine/persistence/model_store.py:174`, `engine/persistence/model_store.py:198`), and in the queue and the reviews of the auditor
- The engine's login can add records but not read, change or delete them (`db/migrations/0002_engine.sql:39`). It can't change a block but for the time of its last answer (`db/migrations/0008_blocks.sql:19`)
- The auditor's login can add a review but not change it, and the dashboard can only read reviews (`db/migrations/0007_reviews.sql:22-23`)
- Only the role "admin" gets data in the dashboard (`auditor/dashboard/lib/access.ts:10-15`)
- A database function that runs with its owner's rights is already used, for the review queue (`db/migrations/0007_reviews.sql:37-43`)

**The old demo app** (unchanged since the first trace)
- The old demo page sends the typed key in clear, skips password, phone and number fields, and sends about every 300 ms
  (`legacy/vault-treasury/frontend/src/components/sentinel/SentinelProvider.tsx:18`, `legacy/vault-treasury/frontend/src/components/sentinel/SentinelProvider.tsx:22`,
  `legacy/vault-treasury/frontend/src/components/sentinel/SentinelProvider.tsx:125-129`)
- It sent its events to its own backend, which passed them on. So the way through the app's server has been used before
  (`legacy/vault-treasury/frontend/src/components/sentinel/SentinelProvider.tsx:78`, `legacy/vault-treasury/backend/src/sentinel/sentinel.service.ts:85-94`)
- There the browser chose the session ID, in a cookie that scripts can read (`legacy/vault-treasury/frontend/src/components/sentinel/SentinelProvider.tsx:39-51`)
- The old typing challenge was checked in the page only: 90% of the length and 85% of the characters were enough
  (`legacy/vault-treasury/frontend/src/components/sentinel/ChallengeModal.tsx:23-30`)
- When Sentinel failed, the old backend always asked for a challenge, whatever the action (`legacy/vault-treasury/backend/src/sentinel/sentinel.service.ts:215-218`)

## Completeness claims
Searched again on `22d3574`:
- Nothing in the engine, the tables, the auditor or the dashboard knows about apps: `grep -rnE "\b(app_id|tenant)\b"` over `engine/core`,
  `engine/persistence`, `engine/main.py`, `db`, `auditor/api/agents`, `auditor/api/main.py`, `auditor/dashboard/lib` and `auditor/dashboard/app` returned nothing
- No data is deleted because it is old: `grep -rniE "DELETE FROM|TRUNCATE"` over the same folders returned 5 statements, for a finished queue entry, a damaged
  model, the policies that are stored again, the models set aside in `0010`, and the example data
- `pickle` reads data in one place: `grep -rn "pickle.loads" engine/core engine/persistence` returned `model_store.py` line 154

## From outside the code (read 2026-12-27, as search summaries of the pages; not read again)
- Postgres: with row security on and no policy that fits, no row is visible or can be changed. Superusers and the table's owner get around it
  ([row security](https://www.postgresql.org/docs/current/ddl-rowsecurity.html), [CREATE POLICY](https://www.postgresql.org/docs/18/sql-createpolicy.html)).
  The engine's login is neither
- Python: `pickle` is not secure; its documentation suggests signing the data with `hmac` and checking that before unpacking
  ([pickle](https://docs.python.org/3/library/pickle.html))
- Fingerprint, which sells browser identification, tells customers to send its requests through their own domain because of ad blockers
  ([its docs](https://docs.fingerprint.com/docs/adblockers)). A vendor's statement, not a measurement

## Not verifiable locally
- What the auditor's small issue (45) will still change.
- How long an answer takes with the record saved first, and what passing behaviour through the app's server costs. M3 measures both.
- Whether the old demo app is online anywhere (D-053). The developer knows.

## Open questions
All the developer's. What each shapes, and what would be redone: the table at the top of the [plan](plan.md).
- Does behaviour go through the app's server or straight to Sentinel? (D-080. The last part of issue 6, and issue 7, wait)
- Must decisions go on while Postgres is down? (D-081. No issue waits)
- May the admin screen and each app's own analysts wait? Is the typing challenge built? (D-083. Issue 7 waits)
- Is a command enough for apps, keys and settings? (D-085. No issue waits)
- May a database function lift a block, and does nobody make one longer? (D-086. No issue waits)

<a id="question-us3"></a>
### After a block, who needs a new proof?
The system spec (US3, scenario 4) and the system design (section 5) want the *account's* sensitive actions to need the app's own proof until the block ends, an hour. M1 built something
else (D-065): the *same user on the same device* is asked, for every action, for 24 hours, and a session that already gave its proof isn't asked again. An unknown device needs a proof either way
(D-066). So the difference is the account's **other known devices**: M1 judges them as usual.

| | A: as M1 built it | B: as the spec says | C: both |
|---|---|---|---|
| **Who is asked** | The device of the block, 24 hours | Every device of the account, 1 hour, only for sensitive actions | A, and B on top |
| **Good** | A stranger's block costs the owner nothing on their other devices (PRIV-8) | Also stops a thief who sits at a second known device of the owner | The most careful |
| **Costs** | That thief is judged as usual there | Someone with the owner's password can make the owner type codes everywhere, again and again. The device itself is free after an hour | Both costs |
| **To build** | Nothing. The sentence in the spec and the design changes | One more look into `engine.blocks` by user, and it needs to know which actions are sensitive: from issue 3 on. The 24 hours go | The same look; nothing goes |

**Recommended: A.** What B adds is a thief at another device where the owner has already proven themselves, and its price can be forced on the owner from outside. *Changing it later is small*: C is one more
condition in the engine after issue 3. No issue waits for it. Until the developer answers, the spec and the design stay as they are.
