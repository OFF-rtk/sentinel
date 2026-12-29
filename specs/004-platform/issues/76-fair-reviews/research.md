# Trace Brief: A flood can't delay the review of a withdrawal

**Spec**: issue 76, `specs/004-platform/spec.md` | **Traced at commit**: `9767072` | **Date**: 2026-12-29
**Citation check**: passed on 2026-12-29. The lines are those of `9767072`; this issue then moves some of them

## Scope traced
- How the auditor chooses the next record, and what limits its calls to the AI (issue 76, FR-004's "one app at its limit doesn't slow another").
- Not traced: what the AI is told, and how waiting records end (`engine.end_waiting()`). Both stay as they are.

## Entry points
- One thread takes one record after the other, and looks again after a second when there is none (`auditor/api/main.py:153-162`)

## Behaviour today
- The next record is the one with the smallest kind, then the oldest: blocks, then challenges, then the rest, of all users and apps together (`auditor/api/agents/reviews.py:19-29`)
- The kind is worked out by Postgres from the engine's decision (`db/migrations/0007_reviews.sql:29-30`)
- Only one thing makes a record wait: 5 results of its user, app and kind in the last 60 seconds. Cleared and not reviewed ones don't count (`auditor/api/agents/reviews.py:23-26`)
- So 40 names with 10 challenges each put 5 x 40 = 200 reviews before the first allowed action (`auditor/api/agents/reviews.py:23-27`). Seen in `test_a_withdrawal_behind_failed_logins_of_40_names_is_among_the_first`: the withdrawal is review 201 of 201
- A quiet record is cleared without the AI (`auditor/api/agents/triage.py:42-50`). `quiet` in the queue is less than that: allowed and without signs. A quiet record of staff still gets a review (`db/migrations/0020_data_has_an_end.sql:141-143`)
- A first login on a new device is looked at up to three times. A look leaves no result and no trace (`auditor/api/main.py:106-109`, `auditor/api/main.py:138-140`). It took 57 ms in P-107
- Each time the AI is about to be asked, one trace `JUDGE THINKING` is written, also when the call then fails (`auditor/api/main.py:74-75`)
- A failed review is tried three times, and each try can ask the AI. Only the last one leaves a result (`auditor/api/main.py:141-147`)
- A result says the engine's decision and the user, but not whether the record was quiet (`auditor/api/agents/reviews.py:82-89`)

## Completeness claims
- Nothing else reads the queue by kind and age, so its index can go: `grep -rn "ORDER BY priority" db auditor/api auditor/dashboard/lib engine/persistence` returned 1 match, `auditor/api/agents/reviews.py`

## Not verifiable locally
- How long a review by a real model takes, and what it costs. No real model was called.

## Open questions
- How many reviews a minute an app should get (non-blocking; the developer). Default: 20
