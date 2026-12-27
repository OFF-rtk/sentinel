# Storage & State Management

Sentinel separates "Hot State" (sessions, in **Redis**) from "Cold State" (blocks, records and what else must outlive a session, in
**Postgres**). Both are reached through one address each, so a different host is only a different setting. The engine's settings:

| Setting | Example | Without it |
|---|---|---|
| `REDIS_URL` | `redis://:password@127.0.0.1:6380/0` | The engine doesn't start |
| `SENTINEL_APP_KEY` | made by `scripts/create-env.sh` | The engine doesn't start. It keeps only a hash of the key in memory, and stores it nowhere |
| `DATABASE_URL` | `postgresql://sentinel_engine:password@127.0.0.1:5433/sentinel` | The engine starts and warns. It keeps no devices or models, and answers every question with a 503 |

On a laptop both run in containers, from [`compose.yaml`](../../compose.yaml) at the top of the repo (D-017, D-018).

## 1. Hot State: Redis

| Key | Written by | Expires | Holds |
|---|---|---|---|
| `SESSION:{session_id}` | Engine | 30 min after the last use | Its user and device, mode, strikes, trust score, last batch numbers, last decision. A session without a user can't be used |
| `KEYBOARD_STATE:{session_id}` | Engine | 30 min | Typing windows, and what the next one needs: the times of the last 60 key presses, and a mark for each key that is not up yet. Never which key it was (D-063). Only the session's own app and user can send the key up that fits a mark |
| `MOUSE_STATE:{session_id}` | Engine | 30 min | Mouse strokes, clicks, and events not yet in a stroke |
| `STREAM_RATE:…`, `EVAL_RATE:{session_id}:{second}` | Engine | 2 s | Requests of a session: 20 stream batches and 10 evaluations a second |
| `USER_STREAM_RATE:…`, `USER_EVAL_RATE:{user_id}:{second}` | Engine | 2 s | Requests of all sessions of a user: 60 and 30 a second. The first of a session in a second is never refused for it |
| `STRICT:{hash of user and device}` | Engine | 20 s per strike, at most 24 h | Until when a new session of this user on this device is asked for more proof |
| `REFUSED_BATCH:{session_id}:{kind}` | Engine | 30 min | The highest batch number refused for the limit, so that it isn't taken for a skipped one |
| `EVAL_DEDUP:{eval_id}` | Engine | 60 s | The answer given, and a hash of the question it belongs to |
| `LAST_PLACE:{hash of user and device}` | Engine | 25 h | Where this device was last allowed: coordinates, the time, and whether that session had its own proof. Only with the location file |

Updates of a session use `WATCH/MULTI/EXEC` with up to 5 tries, so two requests at once don't overwrite each other.

`PROFILE:{user_id}:devices`, the known devices of older versions, is no longer read or written: they were remembered without a proof.

`blacklist:{user_id}`, the ban on a whole account of older versions, is no longer read or written. One that exists when this version
starts has no effect and expires by itself.

### Persistence
The local container writes every change to its volume (`--appendonly yes`), so sessions survive a restart. It
may use 96 MB. When that is full it refuses new writes; it never drops anything to make room.

## 2. Cold State: Postgres

The tables are built by the files in [`db/migrations/`](../../db/migrations), one schema and one login per service:

| Schema | Login | Tables | May also read |
|---|---|---|---|
| `engine` | `sentinel_engine` | `user_context`, `user_behavior_models`, `audit_logs` (add only), `blocks` (add, and note the last answer) | |
| `auditor` | `sentinel_auditor` | `agent_traces`, `documents`, `review_queue` (filled by a trigger on `engine.audit_logs`), `reviews` (add only) | |
| `dashboard` | `sentinel_dashboard` | `users`, `sessions`, `accounts`, `verifications` | `engine.audit_logs`, `auditor.agent_traces`, `auditor.reviews` |

What the auditor and the dashboard do with theirs: [the auditor](../../auditor/api/README.md),
[the dashboard](../../auditor/dashboard/README.md).

| Engine table | One row per | Holds | Class |
|---|---|---|---|
| `user_context` | user | `proven_devices`: the newest 20 devices with a proof. `known_devices`, `last_ip` and the last place of older versions are not read any more | `persistence/repository.py` |
| `user_behavior_models` | user and model type | The learned model (pickled River object, compressed, base64), how many windows it learned, version, checksum | `persistence/model_store.py` |
| `user_behavior_models_before_proof` | user and model type | The models as they were before `0010`, learned without a proof. Kept, not used: no service may read it. Drop it when nobody needs it | none |
| `audit_logs` | `/evaluate` call | The full record as JSON | `persistence/audit_logger.py` |

| `blocks` | BLOCK decision | The session that is blocked, its user and device, the reason, start, end and record | `persistence/audit_logger.py` |

### A block, from start to end
1. **Start**: on a BLOCK decision one statement adds the record to `engine.audit_logs` and the block to `engine.blocks`. Neither can
   exist without the other, and the answer is given only after both are saved.
2. **One hour**: this session gets BLOCK. Other sessions of the user go on. A try is answered and recorded once per 10 seconds, with
   `needs_review = false`, so it is no new case for the auditor. Tries in between get a 429 and no record.
3. **24 hours**: sessions of the same user on the same device are strict ([decision-engine.md](decision-engine.md#modes)).
4. **Review** (Auditor): recommends, and can't change a block. The engine's login can't lengthen or delete one either. It ends by itself.

A new record goes to `auditor.review_queue` by a trigger, unless its `needs_review` is false. It leaves the queue when it has a result in
`auditor.reviews`.

### When models are read and written
- **Read**: on every keyboard batch and every evaluation. They are not cached in Redis or in memory.
- **Written**: after an evaluation that is allowed to learn ([learning-safety.md](learning-safety.md)). An update only
  succeeds if the version is still the one that was read; otherwise it is tried again, up to 3 times.

### Connections, and when Postgres is down
`persistence/database.py` keeps up to 4 connections open and tests one before using it again, so a restarted Postgres
is noticed. Each statement is saved on its own.

**No record, no answer**: when the block can't be read or the record can't be saved, `/evaluate` answers 503. The first failed call
ends it. Devices and models are different: an error there is logged, and the class returns "nothing found" or "not saved". A device that can't be read is unknown, so it is asked for proof.

An unreachable Postgres fails at once, or after 3 seconds when nothing answers. With the container stopped, looking up its name took
about 2 seconds for each call, so a keyboard batch took about 2 seconds too (measured 2026-12-27, issue 3).

What each class did before the move, and still does: [the trace](../../specs/001-foundation/trace-engine-storage.md).

### Changing the tables
Add a new numbered file to `db/migrations/`; never edit one that was applied (`db/migrate.py` refuses it).
`docker compose up --wait` applies it. `db/seed.sql` holds invented example data for a laptop.

## 3. The location file (optional)
`assets/GeoLite2-City.mmdb` turns an address into a place. Without it the engine starts, says so once in its log, and
every place is unknown. [How to add it](../assets/README.md).

## Stateless API Design

The API nodes themselves hold **no session state**.
*   Request 1 can go to Server A.
*   Request 2 can go to Server B.
*   Both servers read the same `SESSION:{session_id}` from the shared Redis instance.

This eliminates the need for "Sticky Sessions" at the load balancer level.
