# Implementation Plan: M1b The auditor's AI

**Status**: approved by the developer, 2026-12-27
**Their words** (chat): "if the M1B findings are real then it is approved". They saw the summary of the three parts, not this file.
**Builds on**: issue 24 | **Spec**: `spec.md`

## The findings, checked in the code before counting it as approved
Lines as on `f0b568c`, before issue 24 moved them.

| Finding | Shown |
|---|---|
| The whole record, with the network address and text from the browser, goes into the prompts unmarked (`auditor/api/agents/judge.py:57`, `auditor/api/agents/judge.py:109`, `auditor/api/agents/triage.py:37`) | Yes, by reading |
| Nothing checks that a policy the AI names exists (no such check in `auditor/api/agents/`) | Yes, by reading |
| The small model's own confidence decides whether the larger one is asked (`auditor/api/agents/judge.py:59`) | Yes, by reading |
| Nothing measures how good the reviews are (no test or tool for it in `auditor/api/`) | Yes, by reading |
| What the AI answers acted without a check (P-011, PRIV-11, 19, 31) | Yes, by tests; to be fixed in M1, issue 24 |
| **Whether such text really sways the model** | **Not tested**: it needs a key. Part 3 measures it |

## Design
- **Measuring tool** in `eval/auditor/`: cases as files, a runner that takes a version (a git tag or commit, or this folder), a report. Real
  answers are saved once with model and date, so a report can be made again without a key. Without a key it runs on fixed answers and writes "NOT A
  MEASUREMENT" on every page.
- **The new review**: LangChain goes. One small module talks to the provider, asks for the fixed form, checks it and tries once more. Triage,
  policy search and verdict become one call for a plain case, a second one with the larger model for a hard case.
- **Text from outside** is cut to a length, escaped, and put in one marked block. Fields the model doesn't need are left out before that.
  **Built stricter (issue 27, D-070)**: no free text goes in at all, only listed facts, because the spec wants no typed text and no names.
- **Hard case** = signs that contradict each other, a block with few signs, or an answer thrown away once.
- **Policy search stays** on our own small model. A dozen policies would fit into the prompt, but the search is part of what the project shows.

## Issues
| # | Issue | Serves | Needs |
|---|---|---|---|
| 1 | **Cases and a measuring tool for the auditor** | FR-001 to 003, US1 | issue 24 |
| 2 | **A review that text from outside can't steer** | FR-004 to 007, US2, US3 | 1 |
| 3 | **Measure the old and the new review** | SC-001 to 003 | 2, a Groq key, and the developer's check of the labels |
| 4 | **Quiet records that a policy forbids get a review** (issue 37) | US3 | 2 |
| 5 | **The auditor knows the engine's new signs** (issue 45) | US3 | 4, and issue 23 of M1 |

Issue 3 waits for the developer. Nothing else depends on it.

### Part 4: added 2026-12-28, for the developer to confirm
Not in the plan that was approved. Found by the review of PR 36; the coordinator made issue 37 of it.
- A record with a low risk and no signs was cleared before anybody looked at the policies. Now it is cleared only when it is a customer's, in an ordinary situation:
  the rule is in `auditor/api/README.md`, the choice in D-072.
- No model, prompt or outcome changes. More records reach a model, so issue 3 has to measure after this one.
- **For the developer**: whether a sanctioned country should be forbidden by a fixed rule, without a model (D-072).

### Part 5: added 2026-12-28, for the developer to confirm
Not in the plan that was approved. M1's issues and M1b's were built side by side, and the coordinator made issue 45 of the gap between them.
- The engine writes 23 different words as signs, and the auditor explained 14. Now it has one list of all of them, and a test reads the engine's code and compares.
- A first login on a new device is cleared without a model once the device was proven with a code and the session allowed. What is done after the login is reviewed. Without a code it is reviewed after 10 minutes (D-074).
- The model is told why the engine blocked. The database gives the auditor the reason of the one block that belongs to the record (D-074, P-098).
- The instructions to the model change, and fewer records reach it, so issue 3 has to measure after this one.
- **For the developer**: whether other ordinary use should be cleared too, such as every later login on a touch screen (D-074).

## Decisions (small ones the developer can still change)
- **Build before the baseline**: *rejected* waiting for the key, because the old version doesn't go away.
- **No agent framework**: *rejected* keeping LangChain (it hides the prompt and the checks), or a bigger one.
- **Escalate on facts**: *rejected* the model's own confidence, which an attacker's text can raise.
