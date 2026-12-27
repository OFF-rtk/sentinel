# Trace Brief: The AI recommends, fixed rules decide

**Spec**: `specs/002-security-fixes/spec.md` | **Traced at commit**: `f0b568c` | **Date**: 2026-12-27
**Citation check**: passed on 2026-12-27, before the code changed. The issue removes or moves some of the cited files.

## Scope traced
- FR-019 to FR-021, US8: the review loop, what follows the AI's answer, the review queue, the dashboard's data, pages and login.
- Not traced: the prompts, the policies and the models. M1b reworks them, and this issue leaves them as they are.

## Entry points
- The review loop, started with the service (`auditor/api/main.py:167-184`). A trigger on every new audit record fills its queue
  (`db/migrations/0005_review_queue.sql:20-21`).
- The dashboard's feed (`auditor/dashboard/app/api/logs/route.ts:5-12`) and one case (`auditor/dashboard/app/api/logs/[id]/route.ts:5-17`), asked by
  the open page every 2 seconds (`auditor/dashboard/lib/usePolling.ts:6`).
- The login (`auditor/dashboard/app/api/auth/sign-in/email/route.ts:3`).

## Behaviour today
- The oldest record is taken first, whatever the engine decided (`auditor/api/main.py:24`).
- The limit of 5 per user and minute counts every record before triage; what is over it leaves without a review (`auditor/api/main.py:37-40`).
- "BLOCK" sets a ban of 1 or 24 hours (`auditor/api/main.py:113-116`). Any other word lifts the ban after an engine BLOCK
  (`auditor/api/main.py:126-136`).
- The first model's word is returned without a check when its confidence is 90 or more (`auditor/api/agents/judge.py:59-63`). When the second model's
  answer is not JSON, a word is searched in the text, and without one it becomes "BLOCK" (`auditor/api/agents/judge.py:113-127`).
- A failed step ends the review with a trace and nothing else (`auditor/api/main.py:108-111`), and an error removes the record from the queue
  (`auditor/api/main.py:160-164`).
- A low risk without signs is cleared without a model, also after an engine BLOCK (`auditor/api/agents/triage.py:16-17`).
- The feed sends 25 whole records (`auditor/dashboard/app/api/logs/route.ts:9-11`). The case sends the whole record every 2 seconds
  (`auditor/dashboard/app/api/logs/[id]/route.ts:10-16`).
- The case page gives values of the record straight to React, which can't draw an object (`auditor/dashboard/components/dashboard/investigate/MetadataPanel.tsx:98-104`).
  The verdict of a trace too (`auditor/dashboard/app/investigate/[id]/page.tsx:120-122`).
- Any refusal except 401 leaves the case page at "LOADING" (`auditor/dashboard/lib/usePolling.ts:20-21`).
- The role check is skipped when the header `x-pathname` starts with `/login` (`auditor/dashboard/app/layout.tsx:29-38`). `proxy.ts` sets that header, but
  doesn't run for an address that ends like a picture (`auditor/dashboard/proxy.ts:15-22`).
- A login lasts 12 hours (`auditor/dashboard/lib/auth.ts:22`), but the library gives 24 to one with `rememberMe: false`.
- All visitors share one login limit (`auditor/dashboard/lib/auth.ts:34-39`).

## Completeness claims
- Ban keys are written by the engine and the auditor only: `grep -rln "blacklist:\|global_strikes" auditor engine --include=*.py` returned
  `enforcer.py`, `main.py` and a test in `auditor/api`, `orchestrator.py` and `main.py` in `engine`.

## Not verifiable locally
- What the real models answer: no Groq key here. All tests use fixed answers.

## Open questions
none
