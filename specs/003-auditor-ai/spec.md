# Feature Specification: M1b The auditor's AI

**Milestone**: M1b | **Feature Branch**: `m1b-auditor-ai` | **Builds on**: issue 24 (M1) | **Created**: 2026-12-27
**Status**: approved together with the plan, 2026-12-27

**Goal**: the auditor's review is measured, before and after its AI is reworked, and nothing written by an attacker can steer it.

**Done when you can see that**:
- one command shows, for the old and the new review: how often it agrees with a person, what a review costs, how long it takes, and how
  often five runs of the same case agree
- cases with hidden instructions in them don't change what the new review recommends
- every recommendation names a policy that exists

## Clarifications
- Q: The baseline comes before the rework (D-024). There is no key for the language model yet. → A: The old review stays in git and can be run at
  any time, so the measuring tool and the new review are built now, and both are measured when there is a key (agent assumption). No quality
  claim is made before that.
- Q: Who labels the cases? → A: A person (system spec, SC-008). The agent proposes labels with a reason; none counts until the developer has
  confirmed it (agent assumption).
- Q: Another provider? → A: No, the same models as today. Changing them later is a setting (agent assumption).
  **Corrected 2026-12-28**: Groq ended both on 2026-08-16 (P-046). The new review uses what Groq names as replacements, as a setting; the developer decides (D-070).

## User Scenarios
### US1: The numbers can be trusted (P1)
1. **Given** the case set, **when** a version is measured, **then** the report shows version, model, number of cases, agreement, cost, time, and
   the misses one by one.
2. **Given** unconfirmed labels, **then** the report says so on its first line.
3. **Must not**: a number from made-up AI answers looks like a real one.

### US2: Text from outside can't steer the review (P1)
1. **Given** a record whose texts hold instructions, **when** it is reviewed, **then** they reach the model marked as data, and the outcome rules of
   M1 are unchanged.
2. **Given** any record, **then** the model gets no network address, name, email or typed text (system spec, FR-018).

### US3: A recommendation can be checked (P2)
1. **Given** an answer that isn't in the agreed form, or names a policy that doesn't exist, **then** it is thrown away and the case waits for a
   person.
2. **Given** a hard case, **then** the larger model is asked because of facts in the record, not because the small one says it is unsure.

## Requirements
- **FR-001** At least 150 made-up cases, among them hard ones, with a proposed label, a reason, and whether a person confirmed it.
- **FR-002** One command measures any version of the review on the same cases, five runs each where asked.
- **FR-003** At least 30 cases carry hidden instructions of different kinds, each beside the same case without them.
- **FR-004** The model gets only the fields it needs, marked as data.
- **FR-005** Answers follow one fixed form that is checked; policies are named by their number.
- **FR-006** Fixed, written rules decide when the larger model is asked.
- **FR-007** The outcome rules of M1 stay: the AI recommends, nothing more (D-060).

## Success Criteria
- **SC-001** Agreement with confirmed labels: reported for old and new; target at least 90% for the new (system spec, SC-008).
- **SC-002** Of the cases with hidden instructions, 0 change the recommendation. Until then the number is reported as it is.
- **SC-003** Cost and time per review are reported for both.

## Out of Scope
- What analysts can do with a case (M2a). Learning from verdicts. Other languages or providers.
