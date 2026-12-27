# Trace: how the engine stores data in v2.1

**Issue**: 3 | **Traced at commit**: `58aaccd` (tag `v2.1`) | **Date**: 2026-12-27
**Citation check**: passed on 2026-12-27, against the tag and against this branch. The line numbers are the tag's.

Everything below is behaviour the new storage keeps, unless "What changes in issue 3" at the end says otherwise.

## Scope traced

- What the engine reads and writes outside Redis: known devices, learned models, the audit log and the location file
  (FR-013, SC-004), and where the columns of every service's tables come from.
- Not traced: Redis keys, which this change doesn't touch, and how the auditor and dashboard behave (issue 4).

## Entry points

- `SentinelStateRepository`, made at `engine/core/processors/context.py:57`: known devices and last place of a user, used
  at `engine/core/orchestrator.py:438` and `engine/core/orchestrator.py:937`.
- `ModelStore`, made at `engine/core/orchestrator.py:134`: the learned typing models, used at
  `engine/core/orchestrator.py:198`, `engine/core/orchestrator.py:573`, `engine/core/orchestrator.py:651`,
  `engine/core/orchestrator.py:866`, `engine/core/orchestrator.py:880`, `engine/core/orchestrator.py:897`,
  `engine/core/orchestrator.py:905` and `engine/core/orchestrator.py:924`.
- `AuditLogger`, made at `engine/main.py:62`: one record per `/evaluate`, written after the answer is sent
  (`engine/main.py:209`, `engine/main.py:224`).

## Behaviour today

- **Start**: each class reads `SUPABASE_URL` and `SUPABASE_KEY` and makes its own client
  (`engine/persistence/repository.py:46-49`, `engine/persistence/model_store.py:68-75`,
  `engine/persistence/audit_logger.py:41-47`). That doesn't connect, so the engine starts even when the database is down.
- **Start, Redis**: it must answer at the start (`engine/persistence/connection.py:43`).
- **No address set**: each class logs one warning and turns itself off (`engine/persistence/repository.py:48-52`,
  `engine/persistence/model_store.py:71-73`, `engine/persistence/audit_logger.py:43-46`). Loading then gives `None`, saving
  and learning `False`, counting `0`.
- **Known devices, read** (`engine/persistence/repository.py:58`): Redis first (`engine/persistence/repository.py:68-74`),
  otherwise the row of `user_context`. No row or no devices gives `None` (`engine/persistence/repository.py:87-94`). A
  found row is copied to Redis (`engine/persistence/repository.py:97-102`).
- **Known devices, read fails**: logs an error, returns `None` (`engine/persistence/repository.py:111-113`).
- **Known devices, save** (`engine/persistence/repository.py:115`): reads the row, then adds the device if it is new and
  updates address, place and time (`engine/persistence/repository.py:131-145`), or inserts a row
  (`engine/persistence/repository.py:147-152`). Then writes the device to Redis and keeps at most 20 there
  (`engine/persistence/repository.py:160-164`). The list in the database has no limit.
- **Known devices, save fails**: logs an error, still writes Redis (`engine/persistence/repository.py:156-166`).
- **An unknown place** is saved as `{}` (`engine/persistence/repository.py:143`, `engine/persistence/repository.py:151`).
- **An empty device ID** is not stored on insert (`engine/persistence/repository.py:149`), but is added to an existing row
  (`engine/persistence/repository.py:137-138`).
- **Models**: one row of `user_behavior_models` per user and model type, `keyboard_hst` or `keyboard_identity`
  (`engine/persistence/model_store.py:34-35`).
- **Model, load** (`engine/persistence/model_store.py:78`): reads blob, window count, version and checksum
  (`engine/persistence/model_store.py:88-90`). The blob is base64 text of zlib of pickle
  (`engine/persistence/model_store.py:117-135`); old uncompressed blobs still load
  (`engine/persistence/model_store.py:120-123`).
- **Model, load fails**: any error is logged and gives `None` (`engine/persistence/model_store.py:158-160`).
- **Model, base64 length not divisible by 4**: deletes the row, returns `None`
  (`engine/persistence/model_store.py:102-116`). A failed delete is only logged
  (`engine/persistence/model_store.py:114-115`).
- **Model, checksum differs**: returns `None`, keeps the row (`engine/persistence/model_store.py:125-129`).
- **Model, can't be unpickled**: deletes the row, returns `None` (`engine/persistence/model_store.py:134-148`).
- **Model, save without an expected version**: inserts or overwrites, version 1, `created_at` reset
  (`engine/persistence/model_store.py:215-221`). An error is logged and gives `False`
  (`engine/persistence/model_store.py:226-228`).
- **Model, save with an expected version**: updates if the version still matches, and adds 1. No match: a warning and
  `False` (`engine/persistence/model_store.py:204-214`).
- **Model, learn** (`engine/persistence/model_store.py:236`): load, learn, save, up to 3 times, then `False`
  (`engine/persistence/model_store.py:275-300`). If another thread is learning the same model it is skipped, `False`
  (`engine/persistence/model_store.py:266-272`).
- **Model, window count** (`engine/persistence/model_store.py:304`): 0 with no row; an error is a warning and 0
  (`engine/persistence/model_store.py:322-324`).
- **Audit log** (`engine/persistence/audit_logger.py:60`): builds the record (from `engine/persistence/audit_logger.py:125` to the end of the file)
  and inserts `event_id` and `payload` into `audit_logs` (`engine/persistence/audit_logger.py:77-80`). Any error is logged
  and dropped (`engine/persistence/audit_logger.py:82-83`): the caller already has its answer.
- **Location file**, `assets/GeoLite2-City.mmdb`: opened separately at `engine/core/processors/context.py:61` and
  `engine/persistence/audit_logger.py:51`. If it can't be opened, each logs its own warning and uses "unknown" places
  (`engine/core/processors/context.py:173-179`, `engine/persistence/audit_logger.py:94-95`), so the engine already runs
  without it, but warns twice.
- **Container build**: at the tag it copied `assets/`, a folder that is gone since the import (P-016). The line was 32 of
  `engine/Dockerfile`; this branch removed it, and starts from `engine/Dockerfile:1`.

## Completeness claims

Searches run at the tag.

- The three classes are the only ones in the engine that make a database client:
  `git grep -n 'create_client(' -- engine '*.py'` returned 3 matches in `engine/`, one per class (and 3 in `auditor/`).
- No SQL for the tables Sentinel uses exists: `git grep -il 'create table'` returned 2 files, both in
  `legacy/vault-treasury/docs/`, and they create only that app's own tables.
- Nothing reads the `"source"` value of a known device: `git grep -n '\["source"\]\|get("source"' -- '*.py' '*.ts*'`
  returned nothing.
- The location file is opened in two places: `git grep -n 'geoip2.database.Reader' -- '*.py'` returned 2 matches.

## Not verifiable locally

- The exact column types of the hosted tables: they were made by hand
  (`legacy/vault-treasury/docs/db_schema.md:7-17` lists five of them without columns). The developer's hosted project could
  confirm them. The columns below come from the code instead. User IDs are assumed to be text (D-029).

| Table | Evidence for its columns |
|---|---|
| `user_context` | `engine/persistence/repository.py:83-85`, `engine/persistence/repository.py:140-152` |
| `user_behavior_models` | `engine/persistence/model_store.py:88-90`, `engine/persistence/model_store.py:194-220`. The blob is text, not bytes: commit `7e8c8c1` |
| `audit_logs` | `engine/persistence/audit_logger.py:8-13`; also a number `id` and `created_at` in `auditor/dashboard/app/page.tsx:68-72` |
| `agent_traces` | `auditor/api/agents/utils.py:43-49`; `id` and `created_at` in `auditor/dashboard/app/investigate/[id]/page.tsx:44`, `auditor/dashboard/app/investigate/[id]/page.tsx:115` and `auditor/dashboard/app/investigate/[id]/page.tsx:151` |
| `documents` | `auditor/api/setup/setup_rag.py:131-135` (content, metadata, embedding); `auditor/api/agents/intel.py:16-24`. The embedding model gives 384 numbers |
| `users` | `auditor/dashboard/lib/supabaseServer.ts:51-55`; `legacy/vault-treasury/docs/db_schema.md`, entity diagram |

## Open questions

none

## What changes in issue 3
- One database address, `DATABASE_URL`, instead of a web address and a key. One small connection helper is shared by
  the three classes.
- Known devices are saved with one insert-or-update instead of a read and then a write. Same result for one request
  at a time; two at once can no longer lose a device.
- `get_trusted_context` says `"source": "postgres"` instead of `"supabase"`. Nothing reads that value.
- An unreachable database fails at once, or after 3 seconds when nothing answers. The old library had its own limit.
- The missing location file is reported once, not twice.
