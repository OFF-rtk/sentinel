# Security Requirements Checklist: M1 Security fixes

**Purpose**: are the requirements in `spec.md` complete, clear, consistent and measurable? Not a test of the code.
**Created**: 2026-12-27 | **Spec**: `spec.md` | Judged by the agent (constitution, Article IX)

- [x] CHK001 Is there a requirement for every group of confirmed problems? [Completeness] — agent: Spec §FR-001 to §FR-022; the
  plan maps each problem to its issue
- [x] CHK002 Can a test be written from every scenario? [Measurability] — agent: Spec §US1 to §US8, each with an independent test or a
  search that can be run
- [x] CHK003 Is every success criterion a number or a result that can be compared? [Measurability] — agent: Spec §SC-001 to §SC-007
- [x] CHK004 Does the spec say what happens to the genuine user, not only to the attacker? [Coverage] — agent: Spec §US1, §US2.4,
  §SC-003
- [x] CHK005 Do the rules for blocks agree with D-033 and the system spec? [Consistency] — agent: Spec §FR-005, §Clarifications
- [x] CHK006 Is it clear who may lift a block before analysts can? [Gap] — agent: Spec §Clarifications (assumption)
- [x] CHK007 Is "too little information" given an outcome? [Clarity] — agent: Spec §FR-007
- [x] CHK008 Are failures of each part covered? [Coverage] — agent: Spec §US7, §FR-017
- [x] CHK009 Is the line between M1 and M1b clear? [Consistency] — agent: Spec §Clarifications, §Out of Scope
- [x] CHK010 Is what M1 can't promise written down? [Assumption] — agent: Spec §Assumptions, §FR-023
- [x] CHK011 Does the text say that open problems are named, and keep secrets and private details out? [Gap] — agent: Spec, note at
  the top (D-053)
- [x] CHK012 Does any technology appear? [Clarity] — agent: none found
