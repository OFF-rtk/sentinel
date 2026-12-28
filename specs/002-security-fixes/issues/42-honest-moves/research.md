# Trace Brief: Honest movements are not taken for a robot

**Spec**: `specs/002-security-fixes/spec.md` | **Traced at commit**: `752db15` | **Date**: 2026-12-28
**Citation check**: passed on 2026-12-28

## Scope traced
- FR-023, SC-003, P-078: the straight-line rule, and clicks without movement together with a jump of the cursor. Not traced: typing, travel, the context rule.

## Entry points
- The app's backend sends mouse events to `/stream/mouse`, and the engine judges them on arrival (`engine/core/orchestrator.py:264-344`).
- `/evaluate` turns that into a decision (`engine/core/orchestrator.py:377-582`).

## Behaviour today
- A stroke ends with a click or a pause of over 500 ms, and needs 10 steps of 3 pixels or more (`engine/core/processors/mouse.py:153-190`, `engine/core/processors/mouse.py:216-222`).
- Its straightness is the mean distance of its points from the line between the first and the last one. If those two are the same point, it is 0 (`engine/core/processors/mouse.py:301-352`).
- Longer than 300 px with a mean under 0.2 px is a robot, whatever the direction (`engine/core/models/mouse.py:116-119`).
- Short of that, even times, even speed and a straight line add up; it takes all three to reach 0.7 (`engine/core/models/mouse.py:66-71`, `engine/core/models/mouse.py:126-157`).
- A robot's stroke blocks alone, on every device (`engine/core/orchestrator.py:486-505`).
- A click with fewer than 3 moves before it counts as one without movement (`engine/core/orchestrator.py:311-321`).
- A step faster than 120 px/ms is a jump and no part of a stroke (`engine/core/processors/mouse.py:211-215`). It sets the mouse score to 1, marked as only a jump (`engine/core/orchestrator.py:335-336`).
- The two together, each from a weighted 0.50 on, are a BLOCK. That is the only use of the pair (`engine/core/orchestrator.py:534-562`).
- A BLOCK is 2 strikes, a CHALLENGE none (`engine/core/orchestrator.py:691-696`).
- A proof answers clicks without movement for the session, and makes the engine forget a jump (`engine/core/orchestrator.py:416-417`, `engine/core/orchestrator.py:871-873`).

## Completeness claims
- The features of a stroke are used only by the mouse rules, so a new one changes no record: `grep -rn 'features\|completed_strokes' engine/persistence/audit_logger.py engine/main.py` returned nothing.
- The two names of the pair are a block reason only in the orchestrator: `grep -rn 'clicks_without_movement' --include=*.py --include=*.ts --include=*.tsx --include=*.sql .` returned `engine/core/orchestrator.py` and tests.

## Not verifiable locally
- How often real people move along an edge, or jump and click without movement. M3 measures it.

## Open questions
- none
