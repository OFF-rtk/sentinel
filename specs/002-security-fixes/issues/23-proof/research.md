# Trace Brief: A stranger does not become the owner

**Spec**: `specs/002-security-fixes/spec.md` | **Traced at commit**: `7d245cd` (issues 18 to 22 and 24 together) | **Date**: 2026-12-28
**Citation check**: passed on 2026-12-28, at that commit. This issue's code moves the lines

## Scope traced
- FR-007 to FR-009, FR-011, FR-022, SC-002, SC-003, US2, US4/4: when a device becomes known, what missing information counts as, how typing is
  scored, when the models learn, the last place. Not traced: two requests at once and a part that is down (issue 25).

## Entry points
- `POST /evaluate` (`engine/main.py:335`) and the keyboard stream (`engine/main.py:275`). The app has no way to say that a user proved themselves

## Behaviour today
- Without a device ID the new-device sign is 0 (`engine/core/processors/context.py:356-360`)
- The first device of a user adds no risk (`engine/core/orchestrator.py:467-469`)
- Every ALLOW in mode NORMAL saves the device as known (`engine/core/orchestrator.py:970-980`)
- From a trust of 0.75 on, an unknown device gets the wider limits too (`engine/core/orchestrator.py:542-547`), and trust grows with every
  answer of low risk, also when nothing was typed (`engine/core/orchestrator.py:802-814`)
- The typing risk is the highest score of the session, which fades (`engine/core/orchestrator.py:214-229`). A score is the window's place among the
  scores learned before (`engine/core/models/keyboard.py:240-296`), so for its own user half of all windows are above 0.5
- It is multiplied by a confidence that starts at 0 (`engine/core/orchestrator.py:627-653`): who types and asks at once is allowed (PRIV-35)
- Each window of a batch fades the score again, from the time of the batch before (`engine/core/orchestrator.py:218-229`)
- A CHALLENGE teaches a young model and keeps the windows, so the next one learns them again (`engine/core/orchestrator.py:929-947`)
- The typing model empties the windows (`engine/core/orchestrator.py:924-927`) before the identity model looks at them
  (`engine/core/orchestrator.py:950-953`), so that model is never made (PRIV-4)
- The last place is read from a key that nothing writes (`engine/persistence/repository.py:190`); only `update_user_state` would
  (`engine/persistence/repository.py:279-300`), and nothing calls it
- The network type is always "unknown" (`engine/core/processors/context.py:219-227`), so its sign never appears

## Completeness claims
- A device is saved in one place only: `grep -rn "save_trusted_context(" engine --include=*.py`, without the tests, returned its definition and the
  orchestrator.
- `update_user_state`, `add_known_device`, `get_known_devices`, `set_home_country` and `get_home_country` have no caller: `grep -rn` for each name
  over `engine auditor` returned only their definitions.

## Measured before choosing a rule
One recorded person, made-up typists and bots. One recording is an example, not a rate.
- **Fading**: a score of 1.0, then the same 200 keystrokes in 37 seconds. Fading once would leave 0.44. In one batch 0.00 is left, in batches of 100 events
  0.03, of 20 events 0.40, of 2 events 0.94.
- **Which typing score is strange?** The owner's own rare windows get the highest scores, a stranger's typing gets middling ones. 20 cuts of the
  recording, after 140 learned windows; and 16 other typists (made up, 3 of them bots) on each of the 20 models:

  | Rule | Owner's questions with a CHALLENGE | Others noticed |
  |---|---|---|
  | Today: the highest score × 0.70 is 0.50 or more | 59% | 80% |
  | The far tail: 5 windows in a row at 0.95 or more | 4% | 3% |
  | 10 windows in a row at 0.75 or more | 5% | 62% |
  | 20 windows in a row at 0.75 or more | 0% | 60% |
  | Another detector: 20 in a row, a feature 3 deviations from the owner's average | 0% | 90% |

  So "only the far tail counts" lets nearly everyone through, and a long run at a middling score works better. The result depends on how much was
  learned: with 100 windows the rule of 20 noticed 24% at 0.75 and 51% at 0.70, and with 51 it asked the owner in 2% of the questions.

## Not verifiable locally
- How the same person types on another day or keyboard: there is one recording, made in one sitting. M3 measures it.

## Open questions
none
