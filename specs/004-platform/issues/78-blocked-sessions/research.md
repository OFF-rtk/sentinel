# Trace Brief: Blocked sessions can't fill an app's memory

**Spec**: `specs/004-platform/spec.md` | **Traced at commit**: `0981380` | **Date**: 2026-12-29
**Citation check**: passed on 2026-12-29. The lines are those of `0981380`

## Scope traced
- What a blocked session without a user still holds in Redis that isn't also in Postgres, and what happens to its number, its device and its case when it ends early (issue 78; FR-004, FR-007; P-150).
- The same for a session with more than 3 strikes that never asks.
- Not traced: sessions with a user, which this issue doesn't change.

## Entry points
- A question, a batch and a report of `/v1` all ask whose session it is: `check_owner` (`engine/main.py:408-428`)
- Room is made when a session starts, new behaviour comes or an answer is kept: `_make_room` (`engine/persistence/session_repository.py:476-478`)

## Behaviour today
- A session with a block, with an unsettled report or with more than 3 strikes is held until it ends by itself; one with fewer strikes only while they fade (`engine/persistence/before_login.py:48-53`).
- The block is a row in Postgres, saved with its record in one statement (`engine/persistence/audit_logger.py:38-45`). It has the session, the user that was named, the device and its end.
- When the session is gone, its block is looked up: while it runs, the number is refused as blocked, whatever user is named, and else it is "no such session" (`engine/main.py:416-421`).
- The app never chooses a session's number (`engine/main.py:339`), so an old number can't become a new session.
- A device is strict for 24 hours because of the same table (`engine/persistence/audit_logger.py:49-66`), not because of the session.
- Strikes follow a device only from a session that has a user (`engine/persistence/session_repository.py:317-319`).
- A lift marks the row. The engine forgets what led to the block only when the session is still there (`engine/persistence/session_repository.py:700-702`).
- **Found**: when the session is gone, a question counts for the user it names (`engine/main.py:619`), because `is_open` is only known from the session. Before a login anybody can name any user.
- 3 strikes block the next question (`engine/core/orchestrator.py:559-560`). Half a strike needs more than 10 missing batches at once (`engine/core/orchestrator.py:210-215`); refused ones don't count as missing.

## Which order
The brief was: blocked sessions last. Tried first with the engine's own storage code on a small Redis: a part of 300 KB, 20 sessions a second that are blocked at once, one visitor a second who types for 5 seconds, 45 seconds, one run each.

| Blocked sessions | Honest visitors who kept their session |
|---|---|
| Never end (today) | 11 of 45 |
| End last | 11 of 45: each newcomer ends the oldest unblocked session, which is somebody who types |
| End first | 45 of 45 |

The coordinator then changed the brief to "first". After the review of PR 82 strikes hold nothing either (P-165, D-155).

## Completeness claims
- One place decides who may end: `grep -rn "OPEN_HELD\|OPEN_ENDS" engine --include=*.py` returned `before_login.py` and the list of names in `connection.py`, besides tests

## Not verifiable locally
- How many sessions a real app has before a login

## Open questions
- none
