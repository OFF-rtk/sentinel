# Trace Brief: A part that is down is not a way in

**Spec**: `specs/002-security-fixes/spec.md` | **Traced at commit**: `c9d135f` (issues 18 to 23 together) | **Date**: 2026-12-28
**Citation check**: passed on 2026-12-28, at that commit. This issue's code moves the lines

## Scope traced
- FR-017, FR-018, SC-005, US7: what a failed read or write of Redis or Postgres turns into, how long one can take, what two requests of a session at
  once do to each other, and in which order a decision, its record and its state are kept. Not traced: the auditor and the dashboard.

## Entry points
- `POST /sessions` (`engine/main.py:240`), the proof (`engine/main.py:252`), the two streams (`engine/main.py:325`, `engine/main.py:353`) and
  `POST /evaluate` (`engine/main.py:385`)

## Behaviour today: a failed read looks like "nothing there"
- The session of a question (`engine/persistence/session_repository.py:169-171`), its typing (`engine/persistence/session_repository.py:270-272`), its mouse
  (`engine/persistence/session_repository.py:303-305`) and a kept answer (`engine/persistence/session_repository.py:504-506`)
- The known devices (`engine/persistence/repository.py:62-64`): an unknown device asks for proof, so this one is safe. The last place
  (`engine/persistence/repository.py:86-88`): impossible travel is not noticed
- A learned model (`engine/persistence/model_store.py:181-183`): then typing is not judged. The next thing learned replaces the stored model with a nearly
  empty one (`engine/persistence/model_store.py:291-300`)
- The keyboard stream scores with an empty model then (`engine/core/orchestrator.py:184-188`) and sets the count of strange windows back to 0
- The limits per second let everything through (`engine/persistence/session_repository.py:483-485`)

## Behaviour today: a refused write is answered with OK
- The two writes of a batch return False (`engine/persistence/session_repository.py:364-366`, `engine/persistence/session_repository.py:412-414`), and the
  orchestrator doesn't look (`engine/core/orchestrator.py:241-245`): the app gets 204
- After a question the session is written after the record, and that result isn't looked at either (`engine/core/orchestrator.py:851-857`)
- `POST /sessions` does say so (`engine/main.py:240-249`)

## Behaviour today: two at once
- Handlers are `async def` and call Redis and Postgres directly (`engine/main.py:325`, `engine/main.py:385`), so one that waits stops them all (PRIV-7).
  It also means that two requests never overlap inside one process. As soon as they run side by side, or with a second process, these open up:
- A batch reads the typing (`engine/core/orchestrator.py:155-156`) before the WATCH of its write begins (`engine/persistence/session_repository.py:336-337`)
- A question writes its whole copy of the session back, whatever was written since (`engine/core/orchestrator.py:852-855`): a proof, strikes or
  batch numbers from in between are lost
- The block is read before the question is judged (`engine/main.py:436`), so a second question can get past a block the first one just set
- Learning is skipped when another thread learns for the same user (`engine/persistence/model_store.py:284-290`), but the windows are dropped anyway
  (`engine/core/orchestrator.py:757-759`)

## Behaviour today: how long it takes
- Redis: 5 seconds for each answer (`engine/persistence/connection.py:34`), and the library tries 3 more times by itself
- Postgres: 3 seconds to connect, and the server ends a statement after 5 (`engine/persistence/database.py:31-32`). A server that hangs doesn't do
  that, and nothing on our side ends the wait

## Order of a decision today
1. Strikes for the next session, learning and the last place (`engine/core/orchestrator.py:779-796`) 2. the record, with the block
(`engine/core/orchestrator.py:851`) 3. the session, then the kept answer (`engine/core/orchestrator.py:852-857`). When 2 fails there is no answer, but 1 has happened.

## Completeness claims
- These are all calls to Redis: `grep -rnE "client\.|pipe\." engine/core engine/persistence engine/main.py`. All calls to Postgres go through
  `Database.execute`: `grep -rn "db.execute" engine/core engine/persistence engine/main.py`.

## Measured before choosing
- Looking up the name of a stopped container took 2.0 seconds inside the database library. Another thread was held up for 0.02 seconds at most, so running
  the handlers in threads is enough (measured in the engine's image, 2026-12-28).

## Not verifiable locally
- Several engine processes at once: the local stack runs one. The lock is in Redis, so it is meant to hold there too.

## Open questions
none
