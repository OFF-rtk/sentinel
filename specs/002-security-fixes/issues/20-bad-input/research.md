# Trace Brief: Bad input is refused, typed text stays private

**Spec**: `specs/002-security-fixes/spec.md` | **Traced at commit**: `38fcdce` (branch `19-learning`) | **Date**: 2026-12-27
**Citation check**: passed on 2026-12-27

## Scope traced
- FR-012, FR-015, FR-016, SC-006, US5 and US6: what a request may contain, which clock decides, and where typed keys go. Not traced: who may
  ask (issue 21), limits on the number of requests (issue 22), whether a record is always saved (issue 22), the dashboard (issue 24).

## Entry points
- `/stream/keyboard`, `/stream/mouse` and `/evaluate` take a JSON body that Pydantic checks (`engine/main.py:114`, `engine/main.py:147`,
  `engine/main.py:184`)

## Behaviour today
- No text, list or number has an upper limit; only `batch_id` has a lower one (`engine/core/schemas/inputs.py:151-194`)
- `transaction_details` may hold anything (`engine/core/schemas/inputs.py:104-107`)
- The body is read whole, whatever its size: the only middleware is the CORS rule (`engine/main.py:84-90`)
- `NaN`, `Infinity` and half a character (`\ud800`) are accepted, because nothing excludes them (`engine/core/schemas/inputs.py:36-49`).
  Tried with FastAPI 0.168.5: where `NaN` is refused, the refusal repeats it, can't be written as JSON and becomes error 500
- A refusal is FastAPI's own, which repeats the input, typed keys included; no handler replaces it (`engine/main.py:76-90`)
- A body that can't be read gives 400 (tried), the same number as an old batch (`engine/main.py:132-136`)
- `session_start_time` becomes a date without a check, so 1e20 raises an error before any decision (`engine/core/orchestrator.py:387`). No
  decision uses that date; the audit record takes the age of the session from the number (`engine/persistence/audit_logger.py:126-131`)
- An audit record that can't be written is only logged (`engine/persistence/audit_logger.py:68-69`)
- A typing score fades by the difference between two times of the client (`engine/core/orchestrator.py:207-211`,
  `engine/core/orchestrator.py:662-687`)
- The start of typing and the fading of trust go by the engine's clock (`engine/core/orchestrator.py:223`, `engine/core/orchestrator.py:612`)
- Every key that goes down counts as a keystroke, and a window comes with the 50th and then every 5th
  (`engine/core/processors/keyboard.py:125`, `engine/core/processors/keyboard.py:153-169`)
- With fewer than two complete presses the window is all zeros, and it still counts (`engine/core/processors/keyboard.py:179-180`)
- The key itself is printed for every keystroke, and `DEBUG` is on (`engine/core/processors/keyboard.py:36`,
  `engine/core/processors/keyboard.py:136`, `engine/core/processors/keyboard.py:146`)
- Keys still down at the end of a batch are stored with their name (`engine/core/processors/keyboard.py:104`,
  `engine/persistence/session_repository.py:295`)

## Measured
- In the recording of one person, 44 to 49 of the last 50 keystrokes are complete key presses at each of 142 windows
- 2,000 keyboard events (1,000 keystrokes) take 0.15 s to work through and score, 5,000 mouse events 0.03 s

## Completeness claims
- The typed key is used in one file only: `grep -rn "\.key\b" engine/core engine/persistence engine/main.py` returned
  `engine/core/processors/keyboard.py`.
- The client's time is compared with an earlier one in three places: `grep -rn "event_ts\|\.timestamp" engine/core engine/persistence`
  returned the typing score's fading, the two processors (differences between events), and values that are only stored.

## Not verifiable locally
- The largest batch, longest browser name and largest `transaction_details` of real clients. The limits are far above what the old demo
  app sends; the payouts app will show it (M2b).

## Open questions
none
