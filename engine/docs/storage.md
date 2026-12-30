# Storage & State Management

Sentinel separates "Hot State" (sessions, in **Redis**) from "Cold State" (blocks, records and what else must outlive a session, in
**Postgres**). Both are reached through one address each, so a different host is only a different setting. The engine's settings:

| Setting | Example | Without it |
|---|---|---|
| `REDIS_URL` | `redis://:password@127.0.0.1:6380/0` | The engine doesn't start |
| `DATABASE_URL` | `postgresql://sentinel_engine:password@127.0.0.1:5433/sentinel` | The engine starts and warns. It keeps no devices or models, and answers every question with a 503 |
| `MODEL_SIGNING_KEY` | 48 random characters, made by `scripts/create-env.sh` | With a database, the engine doesn't start |

The engine doesn't get `SENTINEL_APP_KEY`. The step before it, `db/migrate.py`, saves that key's hash as a key of the first app ([apps and keys](#apps-keys-and-limits)), and
nothing starts without a good one.

On a laptop both run in containers, from [`compose.yaml`](../../compose.yaml) at the top of the repo (D-017, D-018).

## 1. Hot State: Redis

**Every name starts with the app**, such as `first:SESSION:ses_…`, so the same user or session name in two apps is two entries. One function makes all names
(`name_of` in `persistence/connection.py`); it takes the app from the key of the request and fails without one, and for a kind that isn't in the list `KINDS`, by which a deletion finds everything. `{app}:` is left out in the table.

| Key | Written by | Expires | Holds |
|---|---|---|---|
| `SESSION:{session_id}` | Engine | 30 min after the last use | Its user and device, mode, strikes, trust score, last batch numbers, last decision; from `/v1` also when each kind of proof was passed, a hash of the last batch, and the open sentence: its number, a hash of what was asked, when it was shown, the tries, the number of the last try and whether it was right. Never what was typed. A session without a user can only be used at `/v1`, for a login |
| `KEYBOARD_STATE:{session_id}` | Engine | 30 min | Typing windows, and what the next one needs: the times of the last 60 key presses, and a mark for each key that is not up yet. Never which key it was (D-063). Only the session's own app and user can send the key up that fits a mark |
| `MOUSE_STATE:{session_id}` | Engine | 30 min | Mouse strokes, clicks, and events not yet in a stroke |
| `STREAM_RATE:…`, `EVAL_RATE:{session_id}:{second}` | Engine | 2 s | Requests of a session: 20 stream batches and 10 evaluations a second |
| `USER_STREAM_RATE:…`, `USER_EVAL_RATE:{user_id}:{second}` | Engine | 2 s | Requests of all sessions of a user: 60 and 30 a second. The first of a session in a second is never refused for it |
| `APP_STREAM_RATE:…`, `APP_EVAL_RATE:…`, `APP_REPORT_RATE:…`, `APP_PROOF_RATE:…`, `APP_SESSION_RATE:{second}` | Engine | 2 s | All batches, questions, reports (`/v1/outcomes`), proofs and new sessions of the app. Its limits are in `engine.apps` |
| `STRICT:{hash of the user}:{hash of the device}` | Engine | 20 s per strike, at most 24 h | Until when a new session of this user on this device is asked for more proof: for each earlier session with strikes apart, at most 20, so that a lift ends only the part of its own, and with the time of its last strike, so that a proof that is sent again ends only older parts (D-136). **Going back to an engine from before issue 68**: it can't read this, so a new session on a strict device gets a 500 until the name has run out. Delete the `STRICT` names then, or wait. A running session that began on a strict device holds a copy and fails too, at its questions, until it gets a full proof or ends, 30 minutes after its last use; deleting the names doesn't help it. The other way round is fine |
| `REFUSED_BATCH:{session_id}:{kind}` | Engine | 30 min | The highest batch number refused for the limit, so that it isn't taken for a skipped one |
| `EVAL_DEDUP:{eval_id}` | Engine | 60 s; from `/v1` 5 min | The answer given, why, and a hash of the question it belongs to |
| `FIRST_TRIES:{session_id}` | Engine | As long as the session | Logins and proofs reported at `/v1/outcomes` that are not settled yet, at most 20: for each its number, when it first came, the lift and the count of strikes the session had then, and whether its change was taken back. One more entry, `""`, says that there was no room. Removed when the report is settled. Why: D-099, D-136 |
| `LAST_PLACE:{hash of the user}:{hash of the device}` | Engine | 25 h | Where this device was last allowed: coordinates, the time, and whether that session had its own proof. Only with the location file |

| `LOCK:{session_id}` | Engine | 10 s | Which request works on this session now |
| `OPEN_ENDS`, `OPEN_HELD`, `OPEN_SIZES` | Engine | 30 min after the last use of any of them | Which sessions have no user yet, and the answers given in them: when each ends, until when it must stay, how many bytes it takes ([why](#sessions-before-a-login)) |
| `USER_SESSIONS:{user_id}` | Engine | 30 min after the last use of any of them | The IDs of the user's sessions, at most 20 |

### One request at a time for each session
A batch, a question and a proof take the session's lock first and read everything after that, so none works with an old state.
Another request of the same session waits up to 1 second, then it counts as "Redis can't be reached". The lock of a request that died ends
after 10 seconds. What a request changed is written in one transaction (`MULTI/EXEC`), only while it still has the lock and the session hasn't ended: all of it
or nothing. If the record of an answer can't be saved, that transaction is taken back, so an answer nobody got costs no strike. Learning is slow
and doesn't touch the session, so it starts after the lock is released.

A user has at most 20 sessions. One more ends the one that wasn't used for the longest time. A new session is never refused, because then a stranger who starts many
could lock the owner out. This limits what the sessions of one account take, not everything: an app may start 20 sessions a second (chosen, not measured), so many accounts together can still fill Redis (below).

### Sessions before a login
A stranger can start sessions without an account (`/v1`), so together they get a fixed part of Redis: **half of its memory, the same for each app** (D-133). With 96 MB and two apps that is 24 MB each. An app has its part also when others
don't use theirs, so a flood in one is not felt in another. `persistence/before_login.py` counts the bytes with Redis's own `MEMORY USAGE`, in one script.

- **When the part is full, sessions end in this order** (D-155). In each group the one that was not used for the longest time goes first.
  1. **Blocked ones.** The block is a row in Postgres and goes on: the old number is refused with `blocked` until the block is over, the user's device stays strict for 24 hours, and the record and the case keep everything. Only then the number gets `no_session`.
  2. **Those with more than 3 strikes** that never asked. Strikes before a login follow no device, so a new session never had them either.
  3. **All others**: first kept answers of logins (the same question is then judged again), then sessions. The browser gets `no_session` and the app starts a new one.
- **Never ended for this**: a session with a user, whose request is being worked on, or with a report that isn't settled. The last doesn't hold a blocked session: without the session its report counts nowhere, it only hears `blocked`, then `no_session`.
- **3 strikes or fewer change nothing**: they hold no session and end none sooner.
- **A person lifts the block of a session that has ended?** Then there is nothing left to forget: the old number gets `no_session`, and the next session isn't strict because of that block. The dashboard can't see whether a session has ended, so the case page says what happens then.
- **Only those that never end are left?** Then a new visitor, or more behaviour before a login, gets a 429 `too_many`. A refused request ends nobody. Sessions with a user go on.
- **They are stored smaller**: only what differs from a new session, and the behaviour packed. When one is blocked, or has more than 3 strikes, its behaviour goes and only what was found in it stays (the score of the mouse, its clicks), because nothing else counts any more.
- **A device name longer than 64 characters, or with other signs than ASCII, is kept as its SHA-256**, everywhere behind `/v1`. An app should send a random number, but one that passes on a cookie without a look lets the visitor choose it, and 256 emoji took 4 KB.
- **At most 200 end in one call of the script**, then others get their turn. Many must end when an app is added, because each part gets smaller. For 10,000 sessions another client of Redis waited 0.015 seconds at most, and 0.55 with all in one call (`18111d0`, one run on a laptop).
- Requests at the same moment can go over the part by what they write.

**Measured** with `attacks/security/flood_before_login.py` on `c08209f`, before on `f6426d5`: 20 new sessions a second (the app's limit), each with one large batch, 210 seconds, 96 MB, three apps ([before](../../attacks/security/results/after-issue-70/before/typing-96mb.txt), [after](../../attacks/security/results/after-issue-70/typing-96mb.txt)).

| | Before | After |
|---|---|---|
| Redis | Full after 170 seconds | 18.6 MB at most, 16.0 of them this app's part (full after 150 seconds) |
| Honest visitors of the app, 198 | 12 couldn't start, 48 couldn't log in | All logged in |
| A user of the app, a user of another app | 32 of 69 and 33 of 82 batches got a 503 | Every batch kept |

**With sessions that get themselves blocked** (issue 78): 20 tries a second, three apps, before on `0981380`, after on `dce47a5`, one run each on a busy laptop. The small floods show the change more clearly than the one at 96 MB ([outputs](../../attacks/security/results/after-issue-78)). In its first 50 seconds the later 96 MB run still had the small part of the run before it (P-167), which makes it harder for the visitors, not easier.

| Flood | Honest visitors who didn't get in, before | After |
|---|---|---|
| Blocked, longest device names, 96 MB, 840 seconds. The app's 16 MB: before, no sample shows them full (the last says 15.6), so most of its 62 who lost their session or couldn't log in were probably hit at the very end; after, full from about 650 seconds on | 143 of 828 | 29 of 828, all because they couldn't start. Nobody lost a session |
| Blocked, 8 MB, 100 seconds, so a part of 1.3 MB | 52 of 88 | 0 of 88 |
| 3.5 strikes and no question, 8 MB, 100 seconds | 21 of 88 | 0 of 88 |

"Couldn't start" was 81 before and 29 after. All of them heard `too_many`, and the output doesn't say from which limit; probably the app's 20 new sessions a second, which the flood alone uses up (D-085, open). Every batch of the logged-in users of both apps was kept in all of these runs.

**With strikes** (P-165). Until issue 78 a few strikes held a session while they faded, and a question started that time again. Honest visitors who didn't get in, three apps, one run each:

| Flood | Strikes hold ([`04a88a8`, gaps on `dce47a5`](../../attacks/security/results/after-issue-78/strikes-hold)) | They hold once, a minute at most ([`5b7dcda`](../../attacks/security/results/after-issue-78/strikes-hold-once)) | They hold nothing ([`deb5a76`](../../attacks/security/results/after-issue-78)) |
|---|---|---|---|
| `renewed`: 2 new sessions a second with 2.5 strikes, renewed every 40 seconds, 8 MB, 125 seconds | 45 of 113 | 0 of 113 | 0 of 113 |
| `gaps`: 20 tries a second, half a strike each, 4 MB, 60 seconds | 40 of 48 | 42 of 48 | 0 of 48 |
| The same, 8 MB, 100 seconds | not run | 49 of 88 | 0 of 88 |
| Control, the same sessions without strikes, 4 and 8 MB | not run | 0 of 48, 0 of 88 | not run |

**What stays**: only an unsettled report of a session that isn't blocked, and a request that is worked on, hold a session without a user. The app sends the reports, not the visitor.

**During the update to issue 78**: sessions that were blocked or had strikes before it stay among the held ones until their next use or their end, at most 30 minutes. For that long an app's part can still be short of room. It heals by itself.

A limit by address in the app is what helps: Sentinel doesn't see who the visitors are.

**Going back to an engine from before issue 70**: it can't read packed behaviour, so sessions without a user get a 500 until they end, at most 30 minutes. So do sessions that got their user lately: their mouse data stays packed until the next batch. Delete the names `*:KEYBOARD_STATE:*` and `*:MOUSE_STATE:*` then, or wait. The other way round is fine, except for a session that was started with a long device name: every question in it gets `other_device`, also after `login_worked`. A new session helps at once.

Each device name can leave a `STRICT` entry, but only for 10 seconds per half strike, so they don't pile up: there are about as many as arrive in that time. Two runs of one
account with ever new names, examples and no maximum: 2,300 names in 25 seconds gave up to 1,030 entries (0.26 of Redis's 96 MB), 2,000 names in 13 seconds 1,564 (0.38 MB). A minute
later none were left. Until issue 22 changed them they lasted 24 hours.

Names without an app, from versions before issue 44, are no longer read. Sessions that run during that update end: the app gets a 404 and starts a new one.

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
| `engine` | `sentinel_engine` | `user_context`, `user_behavior_models`, `audit_logs` (add only), `blocks` (add, and note the last answer); `outcomes` (add; read only whether a report came before); `apps`, `app_keys` and `app_settings` (read only) | |
| `auditor` | `sentinel_auditor` | `agent_traces`, `documents`, `review_queue` (filled by a trigger on `engine.audit_logs`), `reviews` (add only) | Nothing. It may ask `auditor.new_device_proven`: was this session's new device proven, and the session allowed? Yes or no. And `auditor.block_reason`: the reason of the block that was saved with one record |
| `dashboard` | `sentinel_dashboard` | `sessions`, `accounts`, `verifications`; `users` (read only); `verdicts` and `looks` (add only, in the name of whoever is logged in); `lifts` (read only: `dashboard.lift_block()` adds to it); `app_changes` (nothing: only functions read it, only triggers write it); `app_analysts` and `invitations` (nothing: only functions read and write them) | `engine.audit_logs`, `auditor.agent_traces`, `auditor.reviews`; `engine.blocks` without its user, device and last answer |

### Two apps in one database
Every table of `engine` and `auditor` has the column `app`, except `auditor.documents`, which holds Sentinel's own policies. Two checks keep apps apart, so one
mistake is not enough to mix them up (D-082):

1. **Our code**: every statement asks for the app of the request.
2. **Postgres** (row level security, `0014_app_on_every_row.sql`): each statement runs in a transaction that first sets `sentinel.app`. The engine's login sees and
   writes only rows of that app, and none when it is not set. The setting ends with the transaction, so a connection that is used again knows no app.

| Login | Sees |
|---|---|
| `sentinel_engine` | The app it serves. All rows of `apps`, `app_keys` and `app_settings`, because it looks a key up before it knows the app |
| `sentinel_auditor` | All apps, in the tables it may read: one auditor reviews for all |
| `sentinel_dashboard` | The apps of the person whose open login is in `sentinel.login`: all for an admin, the assigned ones for an analyst. Without an open login: nothing (issue 59, `0021_app_analysts.sql`) |
| A login without a rule of its own | Nothing, also with the right to read |

**What it doesn't do**: the engine names the app itself, so somebody who runs their own code or SQL as the engine can name any app. It guards against a
forgotten filter, not against a taken-over engine.

**For whom the dashboard asks** (D-124): each transaction first sets `sentinel.login` to the visitor's login token, and `dashboard.who_asks()` looks up whose it is and which apps they have. The dashboard can't just say a name or an app, and a query that names nobody gets no row.
Whoever has this database login can still write a login for an admin, as D-086 says.

**What it costs**: 9 round trips to Postgres for a question instead of 6: each of its 3 statements now has a begin and a commit, and the begin replaces the test of the connection. On our
laptop the median question took 10.5 and 11.0 ms instead of 9.7 (two measurements of 640 questions per version, `f508bc4` against `bea88d2`: `engine/tests/replay/question_cost.py`). With a Postgres further away, count 3 more trips.

### Apps, keys and limits
`engine.apps` has one row per app: its name and how much it may send in a second (300 batches of behaviour, 50 questions, 20 new sessions and as many proofs unless changed). `engine.app_keys` has
only the SHA-256 of each key, and when it was made and revoked. A key is 32 random bytes, so its hash can't be guessed back.

Only database functions change these tables: `add_app`, `add_key`, `revoke_key`, `set_limits`, `use_key_from_settings`, `add_test_key` and `add_settings`. No service may call them itself. `use_key_from_settings` runs at
each start: a new key in `.env` replaces the one before, and one that was revoked, belongs to another app or is for tests changes nothing. Each time there is a warning (`docker compose logs migrate`). The admin's command
[`db/apps.py`](../../db/apps.py) does, as the owner of the database (D-085):

```bash
docker compose run --rm migrate python /db/apps.py add shop      # a new app and its first key, shown once
docker compose run --rm migrate python /db/apps.py key shop      # a second key: change over, then revoke the first
docker compose run --rm migrate python /db/apps.py list          # apps, limits, and the number of each key
docker compose run --rm migrate python /db/apps.py revoke 2      # by its number
docker compose run --rm migrate python /db/apps.py limits shop --questions 100
docker compose run --rm migrate python /db/apps.py key shop --test                         # a key for tests: fixed answers, nothing is kept
docker compose run --rm -T migrate python /db/apps.py settings shop < settings.json        # what each action needs
```

The admin can do the same [on a screen](../../auditor/dashboard/README.md#3-apps-issue-58), except for the key in `.env`. The dashboard may call one function per change in the schema `dashboard` (`0019_admin_screens.sql`). Each finds the admin's open login itself, with
`dashboard.admin_of()`, and then calls the function above. The engine and the auditor may call none of them, so the engine still can't make its own keys.

**Who changed what**: triggers write every new app, key, revoked key, changed limit and new settings to `dashboard.app_changes`, with the admin's email and the time. A change by the command or by `migrate` has no name, because nobody logs in for it. Since issue 59 it also says which analyst got or lost the app, with their email. The notes begin with `0019`; when older keys were made and
revoked is in `app_keys`. Nothing deletes them.

**Settings** ([what they mean](../../docs/api/settings.md)) get a new number each time, and every version stays, because records name the one they were made with. The rules for them are in one
database function, `engine.settings_problem`. The engine reads them together with the keys, so they count within 60 seconds.

The key in `.env` belongs to the app `first`, which also owns everything from before there were apps. Another key there takes the place of the one before at the next start.
A key that was revoked stays revoked, also when it is still in `.env`; `migrate` then prints a warning.

**The engine's copy** (`persistence/app_keys.py`): it holds the hashes of all keys that count, reads them again after 30 seconds, and trusts them for 60. So a new key works at once
or after a second, and a revoked one stops within 60 seconds. When Postgres is away for longer, every request gets a 503.

What the auditor and the dashboard do with theirs: [the auditor](../../auditor/api/README.md),
[the dashboard](../../auditor/dashboard/README.md).

| Engine table | One row per | Holds | Class |
|---|---|---|---|
| `user_context` | app and user | `proven_devices`: the newest 20 devices with a proof. `known_devices`, `last_ip` and the last place of older versions are not read any more | `persistence/repository.py` |
| `user_behavior_models` | app, user and model type | The learned model (pickled River object, compressed, base64), how many windows it learned, version, checksum, and the engine's signature | `persistence/model_store.py` |
| `user_behavior_models_before_proof` | app, user and model type | The models as they were before `0010`, learned without a proof. Kept, not used: no service may read it. Each goes 90 days after its last change, or with its user | none |
| `audit_logs` | question that was answered | The full record as JSON. Beside it the number of the app's settings (`NULL` for `/evaluate`) and the version of the user's typing model that the last typing was compared with | `persistence/audit_logger.py` |

| `blocks` | BLOCK decision | The session that is blocked, its user and device, the reason, start, end and record, and when a person lifted it. A lifted block no longer counts | `persistence/audit_logger.py` |
| `apps` | app | Its name and limits | `persistence/app_keys.py` |
| `app_settings` | app and version | What each action needs: how strict, which proofs, what the app does without an answer | `persistence/app_keys.py` |
| `outcomes` | report of an app (`/v1/outcomes`) | What the app knew afterwards: the login worked, a proof was passed, it was fraud. Its user, session and record. No decision reads it yet. Kept 90 days, like records | `persistence/reports.py` |
| `deletions` | deletion that isn't finished | The user's name and the random one that takes its place. No service may read it; the row goes when nothing with the name is left | `persistence/deletion.py` |
| `app_keys` | key | Its app and hash, when it was made and revoked, whether it is for tests | `persistence/app_keys.py` |

### A block, from start to end
1. **Start**: on a BLOCK decision one statement adds the record to `engine.audit_logs` and the block to `engine.blocks`. Neither can
   exist without the other, and the answer is given only after both are saved.
2. **One hour**: this session gets BLOCK. Other sessions of the user go on. A try is answered and recorded once per 10 seconds, with
   `needs_review = false`, so it is no new case for the auditor. Tries in between get a 429 and no record.
3. **24 hours**: sessions of the same user on the same device are strict ([decision-engine.md](decision-engine.md#modes)).
4. **Review** (Auditor): recommends, and can't change a block. The engine's login can't lengthen or delete one either. It ends by itself.
5. **Lifted by a person**, at any time in these 24 hours. The dashboard calls `dashboard.lift_block()`, the only thing that can do it. The function checks by itself that the login is open and either an admin's or that of an analyst of the block's app,
   and writes down who, when and why, in the same transaction. A second person is told that it was lifted before.
6. **The engine notices** at the session's next question, proof or batch, under the session's lock (`start_over()` in `persistence/session_repository.py`). [What it forgets](decision-engine.md#after-a-person-lifted-a-block).
   The record, the block's row and the review stay as they were.

A new record goes to `auditor.review_queue` by a trigger, unless its `needs_review` is false. It leaves the queue when it has a result in
`auditor.reviews`.

### How data ends
Two functions of the database do it (`db/migrations/0020_data_has_an_end.sql`; `0023_invitations_end.sql` adds the invitations), and `persistence/deletion.py` calls them.

**Every hour, and a minute after each start**, one thread of the engine calls `engine.remove_old_data()` for three parts: deleted users, waiting reviews, old data. Each part has rounds of a fixed size, and each round is a transaction of its own, until nothing is left to do. A part that fails
stops no other and takes nothing back from it. Several engines may run: they take turns, one round at a time. A deletion waits for the round that runs;
the other parts try again a moment later. When an engine freezes in a round, Postgres ends its connection after a second, and the others go on.

| What | Ends |
|---|---|
| A record, with its block, review, steps, verdict, lift and looks | 90 days after it was made, all in one transaction |
| Reports of an app | After 90 days |
| Models and proven devices | 90 days after the user's last visit: their last record, proof or learning, whichever is newest |
| An invitation to the dashboard that nobody used | 90 days after its link stopped working. The person stays in the list until an admin removes them |
| A record that waits for its review | After 24 hours, or when more than 300 of one kind and user wait ([how](../../auditor/api/README.md#too-many-records-of-one-user)) |

**When an app deletes a user** ([what it hears](../../docs/api/README.md#deleting-a-user)):
1. **Before the 204**: models, devices and models set aside are deleted in Postgres, then the sessions and everything else under the user's name in Redis.
2. **Right after**, by the same job: records lose the person. `engine.without_person()` names what *stays*, so whatever is added to a record later goes too. Reviews, steps, verdicts, lifts and reports lose their texts and the name. Only the warning that [nobody looked](../../auditor/api/README.md#too-many-records-of-one-user) stays: it names nobody.
3. **What was on its way**: a request or a review may still write the name after the deletion. What came in the first minute after it counts as part of it, and the job looks again until nothing is left.
4. **A block** keeps the name and the device until it has ended, because it needs both to stop its session. So the last trace goes within about 2 hours: the block's hour, and the next run of the job.

**A typed sentence** is only in the session, so it goes with it. The record keeps that one was typed (`typed_sentence`, yes or no), which names nobody.

**A new table or a new kind of key** has to be added there. `tests/v1/test_deletion.py` fails for one that nobody thought about.

**Not covered**:
- **The name in what belongs to somebody else**: a verdict on another user that says "same thief as anna", or another user's `details`. It stays with that record, up to 90 days. We don't search texts for names: "anna" is also a word in other sentences, and a search in all texts would
  either miss some or destroy what others wrote.
- Backups, and the space in Postgres' files until it is used again. There are no backups yet.

**Clocks**: a block's times come from the engine, everything else's from Postgres. The deletion takes from a block only how long it lasts, and its record's time for the rest, so the two clocks may differ.

Measured on our laptop, with other work beside it (`tests/replay/old_data_cost.py`, one run each). A statement may take 2 seconds, and a part with a round that takes longer is tried again an hour later.
- **800,000 waiting records** (`6e48655`, `--queue 800000`; half from one user, a quarter from 100, a quarter from users who came once): 1,433 rounds, the longest 0.33 seconds, 82 in all. 200,101 were left, and 101 cases.
- **300,000 records that rightly wait** (`6e48655`, `--stays 300000`; 1,000 users with 300 each): 336 rounds, the longest 0.48 seconds. 6,000 records older than 90 days beside them: 13 rounds, the longest 0.72 seconds, 6.1 in all.
  The index on `event_id` that this needs makes one record 0.2 ms slower to write (2.6 instead of 2.4, median of 3,000) and is 26 MB large.
- **100,000 records and 25,000 old profiles** (`ca9d832`): the longest round 0.2 seconds. Deleting a user with 5,300 records took 13 rounds, 1.8 seconds in all; 6,000 records older than 90 days 1.6 seconds. With nothing to do, looking through 100,000 waiting records takes 4.5 seconds.

### When models are read and written
- **Read**: on every keyboard batch, and once for a question, from judging to learning. They are not cached in Redis or in memory.
- **Opened only with the engine's signature** (D-087): opening a pickled object can run code, so a model that somebody else wrote into the table is never opened. The signature covers the app, the user, the kind, the number of windows and the
  model. Its key is `MODEL_SIGNING_KEY`, which only the engine has. **Who has that key and can write to the table can still run code in the engine.** With a new key no model can be opened any more.
- **Written**: after an evaluation that is allowed to learn ([learning-safety.md](learning-safety.md)). An update only
  succeeds if the version is still the one that was read; otherwise it is tried again, up to 3 times.
- **Can't be read**: the question gets a CHALLENGE or 503, and the learned model stays as it is.
- **Damaged** (no signature or a wrong one, or not a model): typing gets a 503 and the next question a CHALLENGE with the sign `damaged_model`, until the app reports a
  proof. Only then is the model deleted, and learning starts again.

### Connections, and when Postgres is down
`persistence/database.py` keeps up to 4 connections open. Each statement is a transaction of its own: begin with the app, the statement, commit. The begin
also shows whether a kept connection still works, so a restarted Postgres is noticed.

**An error is never "nothing found".** Every read and write that fails raises, in Postgres and in Redis. What the caller then gets is in
[architecture.md](architecture.md#when-redis-or-postgres-is-away).

| Time limit | Value | Where |
|---|---|---|
| Redis: to connect, and for each answer | 1 s | `persistence/connection.py` |
| Postgres: to connect, and for each statement | 2 s; 2.5 s when it hangs and can't end the statement itself | `persistence/database.py` |
| Looking up the name of a stopped container | about 2 s (`dns_opt`) | `compose.yaml` |
| After a failed try, the next requests fail at once for | 1 s, then one of them tries | `persistence/pause.py` |
| Whoever comes during that one try waits for its result | in the first 0.25 s of the try, then fails at once | `persistence/pause.py` |

**Why these limits**: they are far above what a healthy part needs, also on a busy computer, and short enough for an app that waits. On our laptop at a load of 16 to 19
(2026-12-28, 40 seconds, 4 callers) the slowest of 52,040 Redis answers took 15 ms, of 2,602 new Postgres connections 53 ms, of 13,010 small statements 20 ms.
If a part is slower than its limit because the computer is overloaded, users get CHALLENGE or 503, never ALLOW.

**When Postgres is back** (issue 62), the first try that reaches it ends the pause, and everybody who came during it goes on. How long that takes depends on the last failed try: up to 2 seconds until it gives up, or 2.5 when Postgres hangs, then 1 second of pause.
With 5 users who asked four times a second, through 10 stops of 2.6 to 5.3 seconds, each had a normal answer after 0.0 to 1.8 seconds, median 0.85 (`e9b94dc`, our laptop). Whoever asks more than a second after the last failure doesn't notice the outage.

**Slow, but within its limit**: then nothing pauses, and with more than 40 requests at once the others wait too, again and again. In the review of PR 41, 45 people asked
while Postgres took 1.6 seconds for each block read; someone else's mouse batches took up to 1.59 seconds.
The same holds when a part hangs and more people ask than there are threads: in the review of PR 66, with 45, someone else's mouse batch took up to 2.2 seconds with Postgres away and 3.3 with Redis. It was the same before issue 62 (2.2 and 3.1).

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
*   Both servers read the same `{app}:SESSION:{session_id}` from the shared Redis instance.

This eliminates the need for "Sticky Sessions" at the load balancer level.
