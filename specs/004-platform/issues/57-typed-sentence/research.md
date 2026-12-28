# Trace Brief: Type a sentence instead of a code

**Spec**: `specs/004-platform/spec.md` | **Traced at commit**: `b657b91` | **Date**: 2026-12-28
**Citation check**: passed on 2026-12-28. The lines are those of `b657b91`; this issue then moves some of them

## Scope traced
- Where a challenge can be answered, and what an allow changes afterwards (FR-018, US6, D-042, D-043, P-108).
- The way from the page to the engine (D-080). Not traced: how a risk is worked out.

## Entry points
- A question at `/v1`: `Desk.decide` (`engine/v1/desk.py:94-114`), then `about_session` with the session's lock (`engine/main.py:562-576`), then `_evaluate` (`engine/core/orchestrator.py:420`)
- What the page sends: `route`, one address for behaviour (`sdk/server/index.ts:176-191`)

## Behaviour today
- A CHALLENGE becomes an ALLOW only when nothing is wrong or a proof is fresh (`engine/core/orchestrator.py:607`)
- `every_action` says whether an ALLOW may change what counts later (`engine/core/rules.py:33-40`). It gets the risk from **before** what is missing raises it to 0.50 (`engine/core/orchestrator.py:602-605`). A new device has a risk of 0.50 by itself
  (`engine/core/models/navigator.py:90`), so there it says no. But on a known device where nothing came, or somebody was blocked, it says yes. That did no harm while such a question could only be a CHALLENGE. With a sentence it would be an ALLOW that moves the last place and forgets missing batches
- A proof of the session makes the device count as known for it, and ends "strict" (`engine/core/orchestrator.py:446`, `engine/core/orchestrator.py:508`). A sentence must not go that way
- A proof that every action takes makes the device known (`engine/persistence/apps.py:29-31`). A sentence listed among the proofs would be one, in an app whose actions all take it
- A BLOCK ends the session's proofs (`engine/core/orchestrator.py:755`)
- What a question changes in the session is saved in one step, and taken back when its record can't be saved (`engine/core/orchestrator.py:942-960`)
- An answer is kept for the same question, with what is known inside (`engine/core/orchestrator.py:392-401`)
- The auditor's database function takes an ALLOW of the same action, after a CHALLENGE for a new device, as proof of the device (`db/migrations/0016_contract.sql:132-149`). After a sentence that would be wrong. The auditor asks it only for logins
  (`auditor/api/main.py:100`, `auditor/api/agents/triage.py:57`)
- The settings of an action have exactly three fields (`db/migrations/0016_contract.sql:56`)
- An error at `/v1` names fields, never values (`engine/v1/errors.py:73-79`)
- The page sends times and kinds of all keys (`sdk/browser/index.ts:61-79`). Typing in the box would be behaviour too, and a later allow could teach it

## Completeness claims
- An ALLOW is decided in one place: `grep -n "SentinelDecision.ALLOW if" engine/core/orchestrator.py` returned 2 matches, the decision and the one for a strict device that is only for strikes and mode
- The auditor calls the function in one place: `grep -rn "new_device_proven(" auditor/api --include=*.py` returned its definition, one call and tests

## Not verifiable locally
- How real people type the sentence, on phones too: M3 and the developer's own try

## Open questions
- none that blocks. Assumptions are in the PR
