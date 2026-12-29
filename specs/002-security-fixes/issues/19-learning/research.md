# Trace Brief: Learning never gets stuck

**Spec**: `specs/002-security-fixes/spec.md` | **Traced at commit**: `055cff0` (engine code as on `f0b568c`) | **Date**: 2026-12-27
**Citation check**: passed on 2026-12-27

## Scope traced
- FR-010, SC-004, US4 scenarios 1 to 3: how typed keys become windows, how windows are scored and learned, and what is kept between two
  batches. Not traced: who may teach the model (issue 23), what a batch may contain (issue 20).

## Entry points
- `/stream/keyboard` hands each batch to the orchestrator (`engine/core/orchestrator.py:149`)
- `/evaluate` decides, and learns the windows that wait in the session (`engine/core/orchestrator.py:864-892`)

## Behaviour today
- The estimates get their first value at window 51, because the first 50 are skipped (`engine/core/models/keyboard.py:344-346`)
- They are read from window 50 on (`engine/core/models/keyboard.py:254-259`), and `get()` returns `None` until then, so the comparison
  raises a `TypeError` (`engine/core/models/keyboard.py:273`)
- That happens while a batch is scored, before anything of it is saved (`engine/core/orchestrator.py:219`,
  `engine/core/orchestrator.py:257-261`). So no window is ever learned again and the model stays at 50
- A new processor is made for every batch (`engine/core/orchestrator.py:179`) and given the events that wait
  (`engine/core/orchestrator.py:183-188`). Its count of keys starts at zero
- The first window comes with key 50, then one with every 5th key (`engine/core/processors/keyboard.py:121-130`)
- A window empties the list of waiting events (`engine/core/orchestrator.py:239`), so the next batch starts again without them. What is
  waiting is saved for the next batch (`engine/core/orchestrator.py:246`)
- A window takes the 50 latest complete key presses by the time they went down (`engine/core/processors/keyboard.py:142-145`), and the
  share of corrections from the last 100 events (`engine/core/processors/keyboard.py:157`)
- A key that goes up is paired with the oldest DOWN of that key that waits (`engine/core/processors/keyboard.py:109-110`). A held key sends
  many DOWNs and one UP, so the others stay and are paired with later UPs of the key
- The waiting events are limited to 300 and the windows to 20 per session (`engine/persistence/session_repository.py:290-291`)
- The typing risk counts fully after 15 windows and 20 seconds (`engine/core/orchestrator.py:605-623`)
- During the cold start an ALLOW needs a new window in the session (`engine/core/orchestrator.py:573-582`)
- A gap of more than 10 batches empties the typing state (`engine/core/orchestrator.py:163-171`)

## Completeness claims
- Only the orchestrator and the repository's limit read or write the waiting key events:
  `grep -rn "pending_events" engine auditor db --include=*.py` returned the orchestrator (keyboard and mouse) and
  `engine/persistence/session_repository.py` (the two fields, the two limits).

## Not verifiable locally
- How large the batches of real clients are. The old browser code sends every few hundred milliseconds; recordings come in M3.

## Open questions
none
