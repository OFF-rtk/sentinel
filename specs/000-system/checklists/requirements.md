# Requirements Checklist: Sentinel, the whole system

**Purpose**: is what the spec says complete, clear and measurable? Not a test of the code.
**Created**: 2026-12-27, by the agent | **Spec**: `spec.md`

- [x] CHK001 Does every actor have a story, the connecting developer included? — Spec §Summary, §US1 to §US9
- [x] CHK002 Is it stated what must not happen? — §US1.7, §US3.3, §US4.2, §US6.3, §US8.1, §Edge Cases
- [x] CHK003 Is "genuine user challenged" defined so that two people count the same? — §Definitions, Q5 (spec fixed: D-027 did not say)
- [x] CHK004 Is every promise a target, with the milestone that measures it? — §Success Criteria
- [x] CHK005 Is it clear when Sentinel gets the credit for a stopped cash-out? — §US5.3 (spec fixed)
- [x] CHK006 Is the behaviour defined when Sentinel can't answer? — §FR-003, §Edge Cases, Q4
- [x] CHK007 Is there a way through for people who can't do a typing challenge? — §US4.3, §FR-012, §FR-035 (spec fixed after the review)
- [x] CHK008 Do the attack levels match the case study and the plan? — §Definitions (plan corrected: L5 is measured in M3)
- [x] CHK009 Does every requirement belong to a milestone? — §Requirements, in the heading or behind the number (spec fixed after the review: ticked too early before)
- [x] CHK010 Is every assumption labelled, and every open choice in one place? — §Assumptions, `open-questions.md`
- [x] CHK011 Is the spec free of technologies and code structure? — whole file; the only sources it cites are decisions and records
- [x] CHK012 Does it say what stays out? — §Out of Scope
