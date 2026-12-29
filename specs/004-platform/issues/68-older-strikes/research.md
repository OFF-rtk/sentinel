# Trace Brief: A repeated proof clears only older strikes

**Spec**: `specs/004-platform/spec.md` | **Traced at commit**: `527f6ba` | **Date**: 2026-12-29
**Citation check**: passed on 2026-12-29. The lines are those of `527f6ba`

## Scope traced
- What a full proof does to strikes, and what the engine knows about one whose report is sent again (issue 68; the limit named in PR 64).
- Not traced: a lift (issue 54), and proofs that aren't full, which clear nothing.

## Entry points
- `POST /v1/outcomes` with `proof_passed`: `report` (`engine/v1/desk.py:137-172`)
- `POST /sessions/{id}/proof`, the older address: `prove` (`engine/main.py:389-397`). A proof has no number there, so a repeat can't be told from a new one.

## Behaviour today
- A report that can change a session is noted before anything can fail, with the time and the session's lift (`engine/v1/desk.py:140-144`, `engine/persistence/session_repository.py:510-535`). The note goes when the report is settled (`engine/v1/desk.py:172`).
- Without room for a note, the report gets the lift of the entry `""` and the time of now (`engine/persistence/session_repository.py:534`).
- Under the lock the note is read again, for a change that was taken back (`engine/v1/desk.py:159-160`). A report without a note uses the session as it is then (`engine/v1/desk.py:167`).
- The proof keeps the time of its first try (`engine/persistence/session_repository.py:657`), but **all strikes end, whenever they came** (`engine/persistence/session_repository.py:658`), and so does everything that makes the device strict (`engine/persistence/session_repository.py:659`, `engine/persistence/session_repository.py:665`).
- The session has one number for its strikes. It grows by 0.5 for skipped batches (`engine/core/orchestrator.py:214`) and by 2 for a BLOCK (`engine/core/orchestrator.py:772`), and fades at a question (`engine/core/orchestrator.py:759`). When each strike came is not kept.
- For the next sessions on the device, each session with strikes has a part: until when, and its lift (`engine/persistence/session_repository.py:616-623`). When it was made is not kept.
- A session with a proof is never treated as strict itself (`engine/core/orchestrator.py:466`). So only the device's entry in Redis matters for this issue, not the session's copy of it.

## Completeness claims
- Strikes grow in two places only: `grep -rnE "strikes *(\+=|-=|=[^=])" engine --include=*.py` returned, outside of the tests and the models' own counters, the lines 214, 759 and 772 of the orchestrator; the other matches are arguments, log text and a local name
- Two callers of `prove_session` in the repository class: `grep -rn "prove_session(" engine --include=*.py` returned `engine/main.py:396` and `engine/v1/desk.py:191`

## Not verifiable locally
- none

## Open questions
- none
