# Tasks: Honest movements are not taken for a robot

**Input**: issue 42, `specs/002-security-fixes/spec.md` (FR-023, SC-003), `specs/002-security-fixes/plan.md` part 9, `research.md`, P-078, D-066
**Tests**: written first and seen to fail, then committed before the code.

## Phase 1: The edge of the screen
- [x] T001 The mouse rules tell a line in which x or y never changes from other straight lines (`engine/tests/processors/test_mouse_processor.py`, `engine/tests/models/test_mouse_model.py`)
- [x] T002 All four edges: ALLOW on a known device, CHALLENGE for ever on another; a robot's line in the same session still blocks (`engine/tests/test_blocks.py`)
- [x] T011 The same when the hand leaves the edge: 1, 2, 4 and 10 of 40 points 1 to 3 pixels off (P-091, asked for by the coordinator)
- [x] T003 `engine/core/processors/mouse.py`, `engine/core/models/mouse.py`

## Phase 2: Clicks without movement and a jump
- [x] T004 Together they ask for proof, in both orders, without a strike; a stranger is never allowed (`engine/tests/test_blocks.py`)
- [x] T005 After one code the owner goes on, and the device isn't strict (`engine/tests/test_proof.py`)
- [x] T006 `engine/core/orchestrator.py`

## Phase 3: What else changes, and the records
- [x] T007 Three fixed sessions, and every changed decision (`engine/tests/replay/sessions.py`, `engine/tests/test_same_decisions.py`)
- [x] T008 Other honest ways to make a straight or even line, measured and written down, not changed (`results.md`, P-091)
- [x] T009 Docs that describe the rules, D-073, P-078, part 9 of the plan
- [x] T010 The tests, and the attack files about mouse, signals and the takeover, on the last commit; `attacks/security/RESULT.md`

## Phase 4: After the review of PR 48
- [x] T012 A loop that ends on its first pixel: out of a corner, and up and down the edge with a bump (P-091)
- [x] T013 The price in all records: even robots pass too, and a copied device number counts as the known device

## Coverage

| Acceptance criterion | Test task | Implementation task |
|---|---|---|
| Neither case ends in a BLOCK | T002, T004 | T003, T006 |
| The first asks for proof, and after one code the owner goes on | T004, T005 | T006 |
| A line in which x or y never changes is not judged as a robot's line | T001, T002 | T003 |
| The robots never get an ALLOW from an unknown device | T002, T004, T007, T010 | - |
| Every changed decision is listed before and after | T007 | - |
| Must not: a new way for a stranger to get an ALLOW | T002, T004, T010 | - |
