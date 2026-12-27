# Trace: how the engine stores data in v2.1

Written before the change in issue 3, from the code at tag `v2.1`. Paths are in `engine/`. Every line below is
behaviour the new storage keeps, unless "What changes" at the end says otherwise.

## Who uses it
| Class | Created by | Used for |
|---|---|---|
| `SentinelStateRepository` | `core/processors/context.py:57` | Known devices and last place of a user (`core/orchestrator.py:438`, `:937`) |
| `ModelStore` | `core/orchestrator.py:134` | The learned typing models (`core/orchestrator.py:198`, `:573`, `:651`, `:866`, `:880`, `:897`, `:905`, `:924`) |
| `AuditLogger` | `main.py:62` | One record per `/evaluate`, written after the answer is sent (`main.py:209`, `:224`) |

The three classes each read `SUPABASE_URL` and `SUPABASE_KEY` and make their own client. Making a client doesn't
connect, so the engine starts even when the database is down. Redis is different: it must answer at the start
(`persistence/connection.py:43`).

**With no address set**, each class logs one warning and turns itself off: `persistence/repository.py:48-52`,
`persistence/model_store.py:71-73`, `persistence/audit_logger.py:43-46`.

## Known devices: table `user_context` (`persistence/repository.py`)
| Call | Normal | When the database fails |
|---|---|---|
| `get_trusted_context` (`:58`) | Redis first (`:68-74`). Otherwise the row; no row or no devices gives `None` (`:87-94`). A found row is copied to Redis (`:97-102`) | Logs an error, returns `None` (`:111-113`) |
| `save_trusted_context` (`:115`) | Reads the row, then adds the device if it is new and updates address, place and time (`:131-145`), or inserts a row (`:147-152`). Then writes the device to Redis and keeps at most 20 there (`:160-164`) | Logs an error, still writes Redis (`:156-166`) |

- Place is saved as `{}` when unknown (`:143`, `:151`). The database list of devices has no limit; only Redis has.
- An empty device ID is not stored on insert (`:149`), but is added to an existing row (`:137-138`).
- Everything else in this class uses only Redis.

## Learned models: table `user_behavior_models` (`persistence/model_store.py`)
One row per user and model type (`keyboard_hst`, `keyboard_identity`: `:34-35`).

| Call | Normal | When it fails |
|---|---|---|
| `load_model` (`:78`) | Reads blob, window count, version, checksum (`:88-90`). Blob is base64 text of zlib of pickle (`:117-135`); old uncompressed blobs still load (`:120-123`) | Any error: logs, returns `None` (`:158-160`) |
| | Base64 length not divisible by 4: deletes the row, returns `None` (`:102-116`) | A failed delete is only logged (`:114-115`) |
| | Checksum differs: returns `None`, keeps the row (`:125-129`) | |
| | Can't be unpickled: deletes the row, returns `None` (`:134-148`) | |
| `save_model`, no expected version (`:215-221`) | Insert or overwrite, version 1, `created_at` reset | Logs, returns `False` (`:226-228`) |
| `save_model`, expected version (`:204-214`) | Updates only if the version still matches, and adds 1 | No match: warning, `False` |
| `learn_with_retry` (`:236`) | Load, learn, save, up to 3 times (`:275-300`). If another thread is learning the same model: skipped, `False` (`:266-272`) | `False` after 3 tries |
| `get_sample_count` (`:304`) | Window count, or 0 with no row | Warning, returns 0 (`:322-324`) |

When the class is off, these return `None`, `False`, `False` and `0`.

## Audit log: table `audit_logs` (`persistence/audit_logger.py`)
`log` (`:60`) builds the record (`:125-213`) and inserts `event_id` and `payload` (`:77-80`). Any error is logged and
dropped (`:82-83`): the caller already has its answer.

## Location file: `assets/GeoLite2-City.mmdb`
Opened separately at `core/processors/context.py:61` and `persistence/audit_logger.py:51`. If it can't be opened, each
logs its own warning and uses "unknown" places (`context.py:173-179`, `audit_logger.py:94-95`), so the engine already
runs without it, but warns twice. The container build didn't: `Dockerfile` copies `assets/`, a folder that is gone.

## The tables, and where each column comes from
No SQL for these tables exists in any repo: they were made by hand in the hosted service
(`legacy/vault-treasury/docs/db_schema.md`, "Existing Tables", lists five of them without columns).

| Table | Evidence for its columns |
|---|---|
| `user_context` | `persistence/repository.py:83-85`, `:140-152` |
| `user_behavior_models` | `persistence/model_store.py:88-90`, `:194-220`. The blob is text, not bytes: commit `7e8c8c1` |
| `audit_logs` | `persistence/audit_logger.py:8-13`; also a number `id` and `created_at` in `auditor/dashboard/app/page.tsx:68-72` |
| `agent_traces` | `auditor/api/agents/utils.py:43-49`; `id` and `created_at` in `auditor/dashboard/app/investigate/[id]/page.tsx:44`, `:115`, `:151` |
| `documents` | `auditor/api/setup/setup_rag.py` (content, metadata, embedding); `auditor/api/agents/intel.py:16-24`. The embedding model gives 384 numbers |
| `users` | `auditor/dashboard/lib/supabaseServer.ts:51-55`; `legacy/vault-treasury/docs/db_schema.md`, entity diagram |

## What changes in issue 3
- One database address, `DATABASE_URL`, instead of a web address and a key. One small connection helper is shared by
  the three classes.
- Known devices are saved with one insert-or-update instead of a read and then a write. Same result for one request
  at a time; two at once can no longer lose a device.
- `get_trusted_context` says `"source": "postgres"` instead of `"supabase"`. Nothing reads that value.
- An unreachable database fails at once, or after 3 seconds when nothing answers. The old library had its own limit.
- The missing location file is reported once, not twice.
