# Trace Brief: A block stops the attacker, not the owner

**Spec**: `specs/002-security-fixes/spec.md` | **Traced at commit**: `0098622` (issues 18 to 21 and 24 together) | **Date**: 2026-12-28
**Citation check**: passed on 2026-12-28, at that commit

## Scope traced
- FR-003, FR-005, FR-006, FR-013, FR-014, US1, US3/3: what a block stops, what leads to one, what a new session keeps, when the record is
  written, and what counts for the limits. Not traced: how typing is scored and how a device becomes known (issue 23), two requests at
  once and a part that is down (issue 25).

## Entry points
- `POST /evaluate` (`engine/main.py:335-397`), `POST /sessions` (`engine/main.py:234-243`), and the two streams (`engine/main.py:276`, `engine/main.py:304`)

## Behaviour today
- A BLOCK sets a key for the user ID in Redis for 300 seconds. If that fails, it is only logged (`engine/core/orchestrator.py:953-968`)
- `/evaluate` reads that key before anything is judged, so every session of the user gets BLOCK (`engine/main.py:366-383`)
- The record is written after the answer was sent, by a background task (`engine/main.py:388`), and a failure is only logged
  (`engine/persistence/audit_logger.py:64-69`). So a block can exist without a record, and an answer without either
- A repeated question gets its kept answer from the orchestrator (`engine/core/orchestrator.py:348-353`), and main writes another record for it
- When the stored session is missing, the answer is CHALLENGE (`engine/core/orchestrator.py:355-362`)
- With 2 clicks or more, the share of clicks with fewer than 3 moves before them is the mouse risk, together with the score of the strokes
  (`engine/core/orchestrator.py:377-387`). At 1.0 that alone is a BLOCK (`engine/core/orchestrator.py:474-482`)
- The navigator's BLOCK, from impossible travel, a forbidden action or a network mismatch, is a BLOCK (`engine/core/orchestrator.py:484-494`,
  `engine/core/models/navigator.py:108-122`)
- All risks are added up, an unknown device with 0.5 included, and the sum decides (`engine/core/orchestrator.py:547-556`,
  `engine/core/models/navigator.py:99`). So an unknown device and ordinary typing can be a BLOCK
- Every CHALLENGE adds a strike, a BLOCK adds 2 (`engine/core/orchestrator.py:749-757`); 3 strikes are a BLOCK (`engine/core/orchestrator.py:463`);
  half a strike fades per 10 seconds (`engine/core/orchestrator.py:730-741`)
- A question without fresh typing in the cold start is a CHALLENGE, and so a strike (`engine/core/orchestrator.py:568-572`)
- Strikes live in the session (`engine/persistence/session_repository.py:41`), and a new one starts at 0 (`engine/persistence/session_repository.py:171-175`)
- A gap of more than 10 batches adds half a strike to a copy of the session that is not saved (`engine/core/orchestrator.py:179`,
  `engine/core/orchestrator.py:241-246`; for the mouse `engine/core/orchestrator.py:277`, `engine/core/orchestrator.py:331-334`)
- A step faster than 8 px/ms is left out of the stroke before it is judged (`engine/core/processors/mouse.py:216-218`)
- Limits are counted per session: 10 questions and 20 batches a second (`engine/persistence/session_repository.py:418-424`). They are counted before the ban
  is read, since issue 21 (`engine/main.py:360-364`)
- Bad input is refused before the handler runs (`engine/main.py:160-167`), so it is counted nowhere

## Completeness claims
- The ban on a user ID is written and read in two files only: `grep -rn "blacklist:" engine auditor --include=*.py` returned
  `engine/main.py` and `engine/core/orchestrator.py`.
- The only decisions that don't pass the end of the orchestrator are the ban, Redis away and the missing session:
  `grep -n "EvaluateResponse(" engine/main.py engine/core/orchestrator.py`.

## Measured before choosing a limit
- The recording of a real person (`engine/tests/assets/human_mouse_recording.csv`, a touchpad) has 207 steps over 9 px/ms, the limit of the mouse
  model. The fastest is 769 px in 6.9 ms, 111 px/ms: a finger that was lifted and put down elsewhere. The jump in PRIV-18's test is 380 px/ms.

## Not verifiable locally
- How often real people click without moving, jump, or travel through a VPN: measured in M3.

## Open questions
none
