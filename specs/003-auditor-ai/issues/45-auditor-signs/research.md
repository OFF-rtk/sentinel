# Trace Brief: The auditor knows the engine's new signs

**Spec**: `spec.md` (US3), issue 45 | **Traced at commit**: `e433397` (the base commit) | **Date**: 2026-12-28
**Citation check**: passed on 2026-12-28 against `e433397`, and each cited line opened again

## Scope traced

- Issue 45: every word that the engine can write as a sign, what the auditor does with each, and which records of ordinary use reach a model. What a real model answers was not traced.

## Entry points

- The engine saves one record per answer (`engine/persistence/audit_logger.py:92-112`); its signs are taken from the answer as they are (`engine/persistence/audit_logger.py:225-227`)
- A trigger copies the record to the queue (`db/migrations/0007_reviews.sql:37-47`), and the auditor's worker takes it from there (`auditor/api/main.py:106-133`)

## Behaviour today

- Words from the context: `impossible_travel`, `unknown_device`, `policy_violation`, `unknown_user_agent` (`engine/core/models/navigator.py:64-77`)
- Words for what is missing: `unknown_device`, `unreadable_typing`, `no_input`, `strict_device` (`engine/core/orchestrator.py:542-556`). They set the risk to at least 0.5 (`engine/core/orchestrator.py:557-558`)
- Words from typing: each number of a window with `_high` or `_low` (`engine/core/models/keyboard.py:224-228`). There are five numbers, the fifth is `error_rate` (`engine/core/processors/keyboard.py:226-232`)
- Words with numbers in them, and `mouse_jump` (`engine/core/orchestrator.py:841-862`)
- Words for Sentinel's own faults: `damaged_model`, `storage_unreachable` (`engine/main.py:441-449`)
- A new device is only allowed after a proof: without one `unknown_device` is missing (`engine/core/orchestrator.py:543-544`), and then only a fresh proof gives an ALLOW (`engine/core/orchestrator.py:563-566`)
- After a proof, clicks without movement no longer count in the risk (`engine/core/orchestrator.py:416-417`), but the record still has `mouse_teleportation` (`engine/core/orchestrator.py:854-860`)
- The auditor clears a record only with no signs and a risk under 0.5 (`auditor/api/agents/triage.py:21-32`), so every record with `unknown_device` goes to a model
- Any sign that is no sign of a policy is searched for as "behavioral anomalies" (`auditor/api/agents/triage.py:53-59`)
- The model gets any word of small letters, digits and `_` (`auditor/api/agents/record.py:31`), and an explanation of those in the instructions (`auditor/api/agents/judge.py:24-31`). `unknown_device`, `strict_device`, `unreadable_typing`, `no_input`, `mouse_jump`, `error_rate_high`, `error_rate_low`, `damaged_model` and `storage_unreachable` have none
- A block with fewer than two signs goes to the larger model (`auditor/api/agents/judge.py:62-66`). `unknown_device` counts as one there; in the engine it doesn't (`engine/core/orchestrator.py:530-531`)
- The auditor's login can read the queue and its own results (`db/migrations/0005_review_queue.sql:23`, `db/migrations/0007_reviews.sql:22`), not the engine's records

## Completeness claims

- The engine writes 23 different words, and the auditor explains 14 of them: `eval/auditor/tests/test_signs.py` reads every place in `engine/main.py`, `engine/core/` and `engine/persistence/` that fills a list called `anomaly_vectors` or `vectors`, and stops at one it doesn't understand
- `infra_mismatch` is explained by the auditor and written by no engine since M1: `grep -rn "infra_mismatch" engine --include=*.py` returned only two tests

## Not verifiable locally

- How often real people get each word. The records measured here are one person's recorded typing, and made-up mouse events and taps

## Open questions

- Should other records of ordinary use be cleared too, such as every later login on a touch screen? (non-blocking; the developer, D-074)
