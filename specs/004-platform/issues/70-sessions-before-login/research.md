# Trace Brief: Sessions before a login can't fill the memory

**Spec**: `specs/004-platform/spec.md` | **Traced at commit**: `f6426d5` | **Date**: 2026-12-29
**Citation check**: passed on 2026-12-29. The lines are those of `f6426d5`

## Scope traced
- What a session without a user leaves in Redis, for how long, and what happens when Redis is full (issue 70; FR-004, FR-007; the rest of PRIV-22).
- Not traced: sessions of a user (at most 20 each, issue 25), and how much of the processor a batch takes.

## Entry points
- `POST /v1/sessions` without a user: `open_session` counts it for the app's limit per second and stores it (`engine/main.py:337-350`). The older `/sessions` always has a user.
- `POST /v1/sessions/{session}/behaviour`: `process_behaviour` (`engine/core/orchestrator.py:171-191`)
- `POST /v1/decisions` with the action `login`: the answer is kept (`engine/core/orchestrator.py:979-981`)
- `POST /v1/outcomes`: a login or a proof leaves a note first (`engine/persistence/session_repository.py:425-453`)

## Behaviour today
- An app may start 20 sessions a second (`engine/persistence/apps.py:44`). Nothing limits how many sessions without a user there are: the limit of 20 is a user's (`engine/persistence/session_repository.py:391-395`).
- Such a session ends 30 minutes after its last use, like every other (`engine/persistence/session_repository.py:176`).
- Up to 300 mouse events wait for the end of their stroke, and 20 windows and 20 strokes are kept (`engine/persistence/session_repository.py:188-189`). All of it as JSON, each event with the names of its fields.
- An answer of `/v1` is kept for 300 seconds, also before a login (`engine/v1/checks.py:14`).
- Redis may use 96 MB and drops nothing to make room (`compose.yaml:35`). When it is full, a write fails, and `/v1` answers 503 `not_kept` (`engine/v1/routes.py:44-46`), for every app.
- More than 10 skipped batches are half a strike (`engine/core/orchestrator.py:209-215`), so a visitor can give a session of their own strikes. They fade at the next question by half a strike for 10 seconds, at most 6 times at once (`engine/core/orchestrator.py:749-760`).
- A block is a row in Postgres, for an hour (`engine/persistence/audit_logger.py:29`). While it runs, a question is answered without a look at the session's behaviour.

**Measured on a copy** of `f6426d5`, sizes with Redis's own `MEMORY USAGE`:

| | In Redis |
|---|---|
| An unused session | 1.1 KB |
| With 1 batch: 150 keys and 300 moves | 36 KB |
| With 3 batches: 400 keys and 1,000 moves each | 52 KB |
| A kept answer | 0.5 KB |

The flood itself: `results/after-issue-70/` in `attacks/security/`.

## Completeness claims
- Only one function starts a session without a user: `grep -rn "start_open_session" engine --include=*.py` returned its definition and its call in `engine/main.py:344`
- Only `_read` turns stored sessions and behaviour back into objects: `grep -n "json.loads" engine/persistence/session_repository.py` returned `_read` and the values of `STRICT` and `FIRST_TRIES`

## Not verifiable locally
- A hosted Redis: whether it allows `MEMORY USAGE` in a script and says its limit. Ours runs beside the engine (D-017).

## Open questions
- D-085 (how many sessions an app may start) is open. Not blocking: this issue doesn't change it.
