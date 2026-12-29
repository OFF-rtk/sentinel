# Trace brief: M1 Security fixes

**Base commit**: `f0b568c` | **Date**: 2026-12-27 | Read by the coordinator; results of the attack tests ran on `026b149`.

## Scope traced
The engine's three addresses, the decision, learning, storage and records; the auditor's review and enforcement; the dashboard's login.

## Entry points
- Engine: `/stream/keyboard`, `/stream/mouse`, `/evaluate`, `/health`, `/` (`engine/main.py:97-185`).
- Auditor: a loop over the review queue (`auditor/api/main.py:149-176`), filled by a trigger
  (`db/migrations/0005_review_queue.sql:11-22`).

## Behaviour today
### Who is calling
- No address checks who calls, and any web page may call the engine (`engine/main.py:84-90`).
- A session is made by the first batch that names it (`engine/core/orchestrator.py:151`). Neither the session's state nor the check of
  a batch holds the user (`engine/persistence/session_repository.py:35-62`).
- A repeated `eval_id` returns the session's last answer, whatever is asked (`engine/core/orchestrator.py:357-360`).
### Blocks
- A block bans the user ID for 300 seconds (`engine/core/orchestrator.py:967-972`), and the ban is read before everything else, also
  before the rate limit (`engine/main.py:196-215`).
- With 2 clicks, the share of clicks with fewer than 3 moves before them becomes the mouse risk (`engine/core/orchestrator.py:385-394`);
  at 1.0 that alone is a block (`engine/core/orchestrator.py:482-489`).
- Every CHALLENGE adds a strike, and 3 strikes are a block (`engine/core/orchestrator.py:760-762`, `engine/core/orchestrator.py:470`).
- Movement faster than 8 pixels per millisecond is dropped, not scored (`engine/core/processors/mouse.py:217-218`).
### Trust and devices
- A missing device ID gives no risk (`engine/core/processors/context.py:356-360`); an unknown device gives 0.5
  (`engine/core/models/navigator.py:99`).
- Trust grows with every low risk, whatever it rests on (`engine/core/orchestrator.py:777-778`), and moves the limit from 0.50 to 0.60
  (`engine/core/orchestrator.py:61`, `engine/core/orchestrator.py:66`).
- Any ALLOW in NORMAL mode with a device ID saves the device as known (`engine/core/orchestrator.py:932-941`).
- A typing score counts for almost nothing in the first seconds after the first sample (`engine/core/orchestrator.py:605-623`).
- The last place is read (`engine/core/processors/context.py:97`), and an ALLOW saves devices to Redis but no place there
  (`engine/persistence/repository.py:153-158`). `_session_key` uses the same `SESSION:` prefix for users
  (`engine/persistence/repository.py:170-172`) as the sessions do (`engine/persistence/session_repository.py:139-140`).
- The network type is always "unknown", so its sign can't appear (`engine/core/processors/context.py:219-227`).
### Learning
- The estimates get their first value at sample 51 (`engine/core/models/keyboard.py:344-346`) but are read from sample 50 on
  (`engine/core/models/keyboard.py:254-255`), where `get()` gives nothing and the comparison fails (`engine/core/models/keyboard.py:273`).
- A CHALLENGE teaches a young model and keeps the samples, so they are taught again (`engine/core/orchestrator.py:894-911`).
- The typing model clears the samples before the identity model looks for them (`engine/core/orchestrator.py:889`,
  `engine/core/orchestrator.py:914-916`), so the identity model gets none.
- The key-down count decides when a sample is made, with or without key-ups (`engine/core/processors/keyboard.py:101-103`,
  `engine/core/processors/keyboard.py:127-137`).
- A sample ends the buffer (`engine/core/orchestrator.py:239`), so small batches give one sample per 50 keys and large ones one more
  per 5 keys (`engine/core/processors/keyboard.py:127-130`).
### Input, time and records
- No text, list or number has a limit, and texts may hold a NUL (`engine/core/schemas/inputs.py:151-194`).
- `session_start_time` becomes a date without a check, before any decision (`engine/core/orchestrator.py:407`).
- The client's times decide how fast a bad score fades (`engine/core/orchestrator.py:226-230`).
- The record is written after the answer, and a failure is only logged (`engine/main.py:224`, `engine/persistence/audit_logger.py:64-69`).
- The debug output of every key is on (`engine/core/processors/keyboard.py:31`, `engine/core/processors/keyboard.py:105-106`).
### Failures
- Every address is an async function that calls blocking storage code (`engine/main.py:115-131`, `engine/main.py:185-222`).
- A failed read looks like "no session" (`engine/persistence/session_repository.py:165-167`), "no model"
  (`engine/persistence/model_store.py:181-183`) or "no devices" (`engine/persistence/repository.py:123-125`); no devices and an unknown one
  mean "first session, trust it" (`engine/core/orchestrator.py:440-442`).
- `/evaluate` writes back the session it read at the start, over anything that came in between
  (`engine/core/orchestrator.py:955-958`).
### The review
- The limit of 5 a minute counts every record before triage and drops the rest (`auditor/api/main.py:37-40`).
- Exactly "BLOCK" bans for 1 or 24 hours (`auditor/api/main.py:113-116`, `auditor/api/agents/enforcer.py:142-156`); any other word lifts
  an engine block (`auditor/api/main.py:126-136`).
- An answer that can't be read becomes "BLOCK" (`auditor/api/agents/judge.py:113-127`).
- The oldest record goes first (`auditor/api/main.py:24`), and a failed review is removed (`auditor/api/main.py:160-164`).
- The login lasts 12 hours by default (`auditor/dashboard/lib/auth.ts:22`).

## Completeness claims
- The ban key is written only by the engine and the auditor: `grep -rn "blacklist:" engine auditor --include=*.py`.
- Nothing calls `update_user_state`, so the last place is never saved: `grep -rn "update_user_state" engine --include=*.py`.

## Not verifiable locally
- How often real people click without moving a mouse, or get challenged: measured in M3.
- What the real AI answers: no Groq key here. M1 only changes what follows its answer.

## Open questions
none
