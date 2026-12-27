# Trace Brief: A review that text from outside can't steer

**Spec**: `specs/003-auditor-ai/spec.md` | **Traced at commit**: `f011982` | **Date**: 2026-12-28
**Citation check**: passed on 2026-12-28, before the code changed. The issue removes or moves most of the cited lines.

## Scope traced
- FR-004 to FR-007, US2, US3: what a review sends to the models, how an answer is read, and when the larger model is asked.
- Not traced: the queue, the results and the login, which stay as issue 24 left them.

## Entry points
- One review: `process_audit_log` (`auditor/api/main.py:37-78`), called for each record of the queue (`auditor/api/main.py:81-91`).

## Behaviour today
- Triage puts the whole record, as JSON, into its prompt and asks the small model for search terms (`auditor/api/agents/triage.py:27-43`). So a text in the
  record can steer which policies are found.
- Each search term finds at most one policy (`auditor/api/agents/intel.py:5-10`), and a Python `set` mixes their order (`auditor/api/agents/intel.py:29`).
- Without a policy that is near enough, a built-in one is used that has no row in the database (`auditor/api/agents/intel.py:31-33`).
- The first model gets the whole record in the middle of its instructions, unmarked (`auditor/api/agents/judge.py:65`, `auditor/api/agents/judge.py:86`).
- The first model's own confidence decides whether the larger one is asked (`auditor/api/agents/judge.py:91`).
- The larger model also gets the first one's reason as part of its instructions (`auditor/api/agents/judge.py:106`, `auditor/api/agents/judge.py:142`).
- An answer is one JSON object with each key once (`auditor/api/agents/judge.py:21-32`), but unknown keys are ignored. `verdict` counts only when there is no
  `decision` (`auditor/api/agents/judge.py:148-149`), so `{"decision": "ALLOW", "verdict": "BLOCK"}` is read as ALLOW.
- Nothing compares the policies an answer names with those that exist: the answer goes on as it is (`auditor/api/agents/judge.py:94-95`,
  `auditor/api/agents/judge.py:155-158`).
- `finish_reason` isn't looked at: LangChain's text parser drops it (`auditor/api/agents/judge.py:85`).
- Both models are fixed in the code (`auditor/api/agents/utils.py:43`, `auditor/api/agents/utils.py:49`), with 1,024 tokens for an answer.
- `main.py` accepts exactly ALLOW or BLOCK; anything else waits for a person (`auditor/api/main.py:72-78`).
- The analyst can't see what was sent: the traces hold a message, the search terms and the verdict (`auditor/api/main.py:49-70`).

## Completeness claims
- LangChain is used by the auditor in five files: `git grep -l langchain -- 'auditor/api/*.py'` returned `judge.py`, `policies.py`, `triage.py`, `utils.py`,
  `setup/check_models.py`, and the test `test_fixed_rules.py`.
- Only the auditor contacts a language model: `git grep -il "groq" -- '*.py' '*.ts' '*.tsx'` outside `legacy/`, `eval/`, `attacks/` and tests returned files in `auditor/api` only.

## Not verifiable locally
- Everything about Groq's real answers: no key. From its documentation, read on 2026-12-28: both new models support an answer form that is
  enforced (`strict`); `max_tokens` is replaced by `max_completion_tokens`. It doesn't say what a cut-off answer in such a form looks like, nor whether
  thinking counts towards the limit.

## Open questions
- Which models (non-blocking; the developer). Groq's suggestions are the default, as a setting (D-070, Proposed).
