# Trace Brief: Answers come back at once after a database outage

**Spec**: `specs/004-platform/spec.md`, `specs/002-security-fixes/spec.md` | **Traced at commit**: `39917b9` | **Date**: 2026-12-28
**Citation check**: passed on 2026-12-28. The lines are those of `39917b9`

## Scope traced
- Who takes the one try after a failure, and what happens to a request beside it (issue 62; FR-018 and SC-005 of `specs/002-security-fixes/spec.md`, D-068).
- Not traced: what a question answers while a part is away. It stays as it is.

## Entry points
- Every statement on Postgres, for an app or for the keys, goes through `_run` (`engine/persistence/database.py:55-91`)
- Every call to Redis takes a connection from `PausingPool` (`engine/persistence/connection.py:38-50`)
- Every request except `/health` first looks up its key (`engine/main.py:249-257`)

## Behaviour today
- After a failure everybody fails at once for 1 second. The first who comes then gets the try and moves the end of the pause 3 seconds on; whoever comes during the try is refused at once (`engine/persistence/pause.py:22-29`)
- When the try works, the pause ends (`engine/persistence/pause.py:31-32`). Nobody who was refused meanwhile hears of it.
- The database has one pause for all its callers (`engine/persistence/database.py:53`)
- When the copy of the keys is 30 to 60 seconds old, a request starts a new read beside itself and goes on (`engine/persistence/app_keys.py:64-65`). So this request makes two calls to Postgres at the same moment.
- A question reads the block first (`engine/main.py:606`). Refused there, it ends in a 503 (`engine/main.py:528-530`); a proof does the same (`engine/main.py:352-354`)

**Shown on a copy** of `39917b9`, with a line in the log for each call of the pause. Postgres was frozen, asked once, and back for 1.5 seconds; then one question of a running session:

| Copy of the keys | Takes the try | The question | Try worked after |
|---|---|---|---|
| 12 s old | `find_blocks`, the question itself | ALLOW | 16 ms |
| 34 s old | `_rows`, the reading of the keys, at 41.825 | refused at 41.827: 503. The next one, 0.13 s later: ALLOW | 9 ms, at 41.834 |

- The failure of the attack file (`attacks/security/test_part_down.py:37`, a proof in its setup) is the same: `_rows` took the try at 43.644, `prove_session` was refused at 43.651, and the test's setup said "No proof (HTTP 503)".
- **The keys are only one case**, because everybody shares one pause (`engine/persistence/database.py:53`). With a young copy of the keys, and users who ask at the same moment after an outage:

| Users at once | Postgres was | Refused with 503 |
|---|---|---|
| 5 | frozen / stopped | 4 / 4 |
| 10 | frozen / stopped | 5 / 9 |

## Completeness claims
- Only the pool of Redis and the database use the pause: `grep -rn "Pause(" engine --include=*.py` returned 2 matches outside of the tests (`engine/persistence/connection.py:36`, `engine/persistence/database.py:53`)
- Only the keys are read for no app: `grep -rn "execute_for_no_app" engine --include=*.py` returned its definition, `engine/persistence/app_keys.py:90` and two uses in tests

## Not verifiable locally
- How long a new connection to a hosted Postgres takes. Here the slowest of 2,602 took 53 ms (`engine/docs/storage.md`).

## Open questions
- none
