# Storage & State Management

Sentinel separates "Hot State" (sessions and bans, in **Redis**) from "Cold State" (what must outlive a session, in
**Postgres**). Both are reached through one address each, so a different host is only a different setting. The engine's settings:

| Setting | Example | Without it |
|---|---|---|
| `REDIS_URL` | `redis://:password@127.0.0.1:6380/0` | The engine doesn't start |
| `SENTINEL_APP_KEY` | made by `scripts/create-env.sh` | The engine doesn't start. It keeps only a hash of the key in memory, and stores it nowhere |
| `DATABASE_URL` | `postgresql://sentinel_engine:password@127.0.0.1:5433/sentinel` | The engine starts, warns, and keeps no devices, models or audit log |

On a laptop both run in containers, from [`compose.yaml`](../../compose.yaml) at the top of the repo (D-017, D-018).

## 1. Hot State: Redis

| Key | Written by | Expires | Holds |
|---|---|---|---|
| `SESSION:{session_id}` | Engine | 30 min after the last use | Its user and device, mode, strikes, trust score, last batch numbers, last decision. A session without a user can't be used |
| `KEYBOARD_STATE:{session_id}` | Engine | 30 min | Typing windows, and what the next one needs: the times of the last 60 key presses, and a mark for each key that is not up yet. Never which key it was (D-063). Only the session's own app and user can send the key up that fits a mark |
| `MOUSE_STATE:{session_id}` | Engine | 30 min | Mouse strokes, clicks, and events not yet in a stroke |
| `STREAM_RATE:…`, `EVAL_RATE:{session_id}:{second}` | Engine | 2 s | Requests per second: 20 stream batches and 10 evaluations a second |
| `EVAL_DEDUP:{eval_id}` | Engine | 60 s | The answer given, and a hash of the question it belongs to |
| `PROFILE:{user_id}:devices` | Engine | Never | Up to 20 known devices, copied from Postgres when missing |
| `blacklist:{user_id}` | Engine (provisional) / Auditor (confirmed) | 5 min / 1 h / 24 h | Why the user is banned |
| `global_strikes:{user_id}` | Auditor | 7 days | Strike counter |
| `auditor:rate_limit:{user_id}` | Auditor | 60 s | Reviews of this user in a 60-second window |

Updates of a session use `WATCH/MULTI/EXEC` with up to 5 tries, so two requests at once don't overwrite each other.

### Ban Lifecycle
1. **Provisional ban** (engine): on a BLOCK decision the engine sets `blacklist:{user_id}` for 5 minutes, unless a ban
   is already there.
2. **Audit log**: the result is written to `engine.audit_logs`. A trigger puts a copy in
   `auditor.review_queue`. It leaves the queue when the Auditor's review has ended.
3. **Confirmed ban** (Auditor): replaces the key with one of 1 hour or 24 hours, by strike count.
4. **Pardon** (Auditor): deletes the key.

### Persistence
The local container writes every change to its volume (`--appendonly yes`), so bans and sessions survive a restart. It
may use 96 MB. When that is full it refuses new writes; it never drops a ban to make room.

## 2. Cold State: Postgres

The tables are built by the files in [`db/migrations/`](../../db/migrations), one schema and one login per service:

| Schema | Login | Tables | May also read |
|---|---|---|---|
| `engine` | `sentinel_engine` | `user_context`, `user_behavior_models`, `audit_logs` (add only) | |
| `auditor` | `sentinel_auditor` | `agent_traces`, `documents`, `review_queue` (filled by a trigger on `engine.audit_logs`) | |
| `dashboard` | `sentinel_dashboard` | `users`, `sessions`, `accounts`, `verifications` | `engine.audit_logs`, `auditor.agent_traces` |

What the auditor and the dashboard do with theirs: [the auditor](../../auditor/api/README.md),
[the dashboard](../../auditor/dashboard/README.md).

| Engine table | One row per | Holds | Class |
|---|---|---|---|
| `user_context` | user | Known devices, last address, last place | `persistence/repository.py` |
| `user_behavior_models` | user and model type | The learned model (pickled River object, compressed, base64), how many windows it learned, version, checksum | `persistence/model_store.py` |
| `audit_logs` | `/evaluate` call | The full record as JSON | `persistence/audit_logger.py` |

### When models are read and written
- **Read**: on every keyboard batch and every evaluation. They are not cached in Redis or in memory.
- **Written**: after an evaluation that is allowed to learn ([learning-safety.md](learning-safety.md)). An update only
  succeeds if the version is still the one that was read; otherwise it is tried again, up to 3 times.

### Connections, and when Postgres is down
`persistence/database.py` keeps up to 4 connections open and tests one before using it again, so a restarted Postgres
is noticed. Each statement is saved on its own.

A storage error never becomes an HTTP error: it is logged, and the class returns "nothing found" or "not saved". An
unreachable Postgres fails at once, or after 3 seconds when nothing answers. Each evaluation makes several calls, one
after the other. With the container stopped, looking up its name takes about 2 seconds each time, so how long one
`/evaluate` takes depends on what it does (measured 2026-12-27, issue 3, three or more tries each):

| With Postgres stopped | Failed calls | One `/evaluate` |
|---|---|---|
| It doesn't learn (a few keys typed, no full typing window) | 3 | about 6 seconds |
| It learns (60 keys typed): loading and saving the model is tried 3 times | 11 | about 22 seconds |

A keyboard batch takes about 2 seconds. With Postgres running, the same requests took 0.2 seconds or less.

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
