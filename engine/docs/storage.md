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

| `LOCK:{session_id}` | Engine | 10 s | Which request works on this session now |
| `USER_SESSIONS:{user_id}` | Engine | 30 min after the last use of any of them | The IDs of the user's sessions, at most 20 |

### One request at a time for each session
A batch, a question and a proof take the session's lock first and read everything after that, so none works with an old state.
Another request of the same session waits up to 1 second, then it counts as "Redis can't be reached". The lock of a request that died ends
after 10 seconds. What a request changed is written in one transaction (`MULTI/EXEC`), only while it still has the lock and the session hasn't ended: all of it
or nothing. If the record of an answer can't be saved, that transaction is taken back, so an answer nobody got costs no strike. Learning is slow
and doesn't touch the session, so it starts after the lock is released.

A user has at most 20 sessions. One more ends the one that wasn't used for the longest time. A new session is never refused, because then a stranger who starts many
could lock the owner out. This limits what the sessions of one account take, not everything: `POST /sessions` has no limit per second until M2a, and many accounts together can still fill Redis (below).

Each device name can leave a `STRICT` entry, but only for 10 seconds per half strike, so they don't pile up: there are about as many as arrive in that time. Two runs of one
account with ever new names, examples and no maximum: 2,300 names in 25 seconds gave up to 1,030 entries (0.26 of Redis's 96 MB), 2,000 names in 13 seconds 1,564 (0.38 MB). A minute
later none were left. Until issue 22 changed them they lasted 24 hours.

`PROFILE:{user_id}:devices`, the known devices of older versions, is no longer read or written: they were remembered without a proof.

`blacklist:{user_id}`, the ban on a whole account of older versions, is no longer read or written. One that exists when this version
starts has no effect and expires by itself.

### Persistence
The local container writes every change to its volume (`--appendonly yes`), so sessions survive a restart. It
may use 96 MB. When that is full it refuses new writes; it never drops anything to make room. The engine then answers as if Redis were
away: 503 for batches and new sessions, CHALLENGE for questions.

## 2. Cold State: Postgres

The tables are built by the files in [`db/migrations/`](../../db/migrations), one schema and one login per service:

| Schema | Login | Tables | May also read |
|---|---|---|---|
| `engine` | `sentinel_engine` | `user_context`, `user_behavior_models`, `audit_logs` (add only), `blocks` (add, and note the last answer) | |
| `auditor` | `sentinel_auditor` | `agent_traces`, `documents`, `review_queue` (filled by a trigger on `engine.audit_logs`), `reviews` (add only) | Nothing. It may ask `auditor.new_device_proven`: was this session's new device proven, and the session allowed? Yes or no. And `auditor.block_reason`: the reason of the block that was saved with one record |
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
- **Can't be read**: the question gets a CHALLENGE or 503, and the learned model stays as it is.
- **Damaged** (wrong checksum, or not a model): typing gets a 503 and the next question a CHALLENGE with the sign `damaged_model`, until the app reports a
  proof. Only then is the model deleted, and learning starts again.

### Connections, and when Postgres is down
`persistence/database.py` keeps up to 4 connections open and tests one before using it again, so a restarted Postgres
is noticed. Each statement is saved on its own.

**An error is never "nothing found".** Every read and write that fails raises, in Postgres and in Redis. What the caller then gets is in
[architecture.md](architecture.md#when-redis-or-postgres-is-away).

| Time limit | Value | Where |
|---|---|---|
| Redis: to connect, and for each answer | 1 s | `persistence/connection.py` |
| Postgres: to connect, and for each statement | 2 s; 2.5 s when it hangs and can't end the statement itself | `persistence/database.py` |
| Looking up the name of a stopped container | about 2 s (`dns_opt`) | `compose.yaml` |
| After a failed try, the next requests fail at once for | 1 s, then one of them tries | `persistence/pause.py` |

**Why these limits**: they are far above what a healthy part needs, also on a busy computer, and short enough for an app that waits. On our laptop at a load of 16 to 19
(2026-12-28, 40 seconds, 4 callers) the slowest of 52,040 Redis answers took 15 ms, of 2,602 new Postgres connections 53 ms, of 13,010 small statements 20 ms.
If a part is slower than its limit because the computer is overloaded, users get CHALLENGE or 503, never ALLOW.

**Slow, but within its limit**: then nothing pauses, and with more than 40 requests at once the others wait too, again and again. In the review of PR 41, 45 people asked
while Postgres took 1.6 seconds for each block read; someone else's mouse batches took up to 1.59 seconds.

What each class did before the move to Postgres: [the trace](../../specs/001-foundation/trace-engine-storage.md).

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
