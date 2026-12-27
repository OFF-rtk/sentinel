# Trace Brief: Only known apps ask, and each session has one owner

**Spec**: `specs/002-security-fixes/spec.md` | **Traced at commit**: `fdc0db1` (branch `20-bad-input`) | **Date**: 2026-12-27
**Citation check**: passed on 2026-12-27, at that commit

## Scope traced
- FR-001, FR-002, FR-004 and US3: who may call the engine, who a session belongs to, and which question an answer is given to. Not traced:
  blocks and strikes (issue 22), how a device is judged (issue 23), two requests at once (issue 25).

## Entry points
- `/stream/keyboard`, `/stream/mouse` and `/evaluate`, for every caller (`engine/main.py:189`, `engine/main.py:222`, `engine/main.py:259`)
- `/health`, `/`, `/docs` and `/openapi.json`, also for every caller (`engine/main.py:172`, `engine/main.py:178`)

## Behaviour today
- No handler or middleware looks at who calls. The two middlewares are the size of the body and the CORS rule, which lets a page of any website
  call (`engine/main.py:137`, `engine/main.py:159-165`)
- The caller chooses the ID of the session, and the first batch makes it (`engine/core/orchestrator.py:150`,
  `engine/core/orchestrator.py:248`, `engine/persistence/session_repository.py:169-178`)
- A stored session holds neither user nor device (`engine/persistence/session_repository.py:32-62`)
- Every batch and question names a user, and that user's model is read and taught, whoever used the session before
  (`engine/core/orchestrator.py:181`, `engine/core/orchestrator.py:845`)
- A question for a session that isn't stored gets CHALLENGE with risk 0.5 and a record, and so does every question while Redis can't be read
  (`engine/core/orchestrator.py:343-349`, `engine/persistence/session_repository.py:158-167`)
- For an `eval_id` seen in the last 60 seconds, the answer is the **last one of the session**. What was asked is not compared, and with another question
  in between it is not even the answer that belonged to that ID (`engine/core/orchestrator.py:337-340`,
  `engine/persistence/session_repository.py:447-456`)
- A banned user is answered, with a record, before the limit on questions per second is counted (`engine/main.py:273-294`)
- When Redis can't be written, a batch is lost and still answered with 204 (`engine/persistence/session_repository.py:303-305`)

## Completeness claims
- Nothing checks a key today: `grep -rniE "authorization|api.?key|token" engine/main.py engine/core engine/persistence` returned one
  line, the secret behind the marks of held keys, which has nothing to do with callers.
- Nothing in the repo calls the engine except its tests, the attack study and the frozen folders (`legacy/`, `attacks/bot.py`):
  `grep -rln "/evaluate\|/stream/" --include=*.py --include=*.ts --include=*.tsx .`

## Not verifiable locally
- How a real app keeps its key. The payouts app comes in M2b; until then the only caller is a test.

## Open questions
none
