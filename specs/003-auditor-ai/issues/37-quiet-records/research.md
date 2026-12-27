# Trace Brief: Quiet records that a policy forbids get a review

**Spec**: `spec.md` (US3), issue 37 | **Traced at commit**: `4c8ae43` (the base commit) | **Date**: 2026-12-28
**Citation check**: the committed version had 6 wrong lines; corrected, passed on 2026-12-28 against `4c8ae43`

## Scope traced

- Issue 37: which records end without a model, and what is looked at before that. The answers of the models were not traced; they come later.

## Entry points

- The worker takes one record from the queue (`auditor/api/main.py:106-126`) and gives it to `review` (`auditor/api/main.py:93`)

## Behaviour today

- A record of at most 64,000 characters goes through triage first (`auditor/api/main.py:60`). "SAFE" ends it as `CLEARED`, before the search and any model (`auditor/api/main.py:62-65`)
- "SAFE" is `is_harmless`: not a BLOCK, a risk under 0.5, no signs (`auditor/api/agents/triage.py:7-11`). It reads the engine's analysis only: no country, role, action, amount, age or second proof
- A value that is missing counts as harmless: no risk is 0, no signs is an empty list (`auditor/api/agents/triage.py:10-11`)
- A larger record is checked with the same function (`auditor/api/main.py:95-96`), but gets only the analysis, because the query returns nothing else of it (`auditor/api/agents/reviews.py:30-36`)
- The search terms know a session older than 8 hours, as a number of its own (`auditor/api/agents/triage.py:29-30`)
- The countries, actions and hours that decide are only in the texts of the policies (`auditor/api/agents/policies.py:44`, `auditor/api/agents/policies.py:48`, `auditor/api/agents/policies.py:66`)
- `facts` checks every value and marks one in another form (`auditor/api/agents/record.py:95-104`)
- The engine writes "unknown" or "private" when it has no country (`engine/persistence/audit_logger.py:78-105`)

## Completeness claims

- `is_harmless` is used in two places: `grep -rn "is_harmless" --include=*.py auditor eval attacks` returned its definition, triage's own use, and `main.py` (import and large records)

## Not verifiable locally

- Which role names a connected app sends for its customers. The example data said `seller`, the cases say `customer`

## Open questions

- Should sanctioned countries be forbidden by a fixed rule, without a model? (non-blocking; the developer, D-072)
