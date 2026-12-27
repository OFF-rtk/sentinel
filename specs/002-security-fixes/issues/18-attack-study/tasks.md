# Tasks: Spec, plan and the attack study on main

**Input**: issue 18, `specs/002-security-fixes/spec.md` (FR-023, SC-001, SC-007), `specs/002-security-fixes/plan.md` part 1
**Tests**: written first and seen to fail, then committed before the change.
**No trace**: nothing in the engine, the auditor or the dashboard changes.

## Phase 1: Tests

- [ ] T001 The skills, the constitution and the rules let an open hole be named, and still keep secrets, passwords that may still work
  and personal data out, in `.claude/skills/sentinel-sdlc/tests/test_skills.py` (D-053)

## Phase 2: Implementation

- [ ] T002 The skills, templates, constitution, `sdlc.md` and the PR template follow D-053 (T001)
- [ ] T003 The texts held back under D-026 return: problems, plan, decisions, knowledge base, case study
- [ ] T004 The attack study in `attacks/security/`: scripts, notes, results, recording kit, both videos, `README.md`, `RESULT.md` (D-061)
- [ ] T005 Records: decisions, problems, `docs/architecture-docs.md`

## Phase 3: Checks

- [ ] T006 Every file of the study is in the repo, or listed in its README with the reason
- [ ] T007 The setup of the README on a fresh copy, and every attack that needs no private data, compared with the saved results
- [ ] T008 The whole diff, every commit and frames of both videos searched for secrets, emails, home folders and typing data
- [ ] T009 Method tests, lint and the checks on GitHub

## Coverage

| Acceptance criterion | Test task | Implementation task |
|---|---|---|
| A person with only the repo can set up the copy and repeat every attack that needs no private data | T007 | T004 |
| The results match the saved ones | T007 | T004 |
| Every file of the study is in the repo or listed with the reason | T006 | T004 |
| Checks are green | T009 | all |
| Must not: a secret, a home folder or anything made from the developer's typing beyond the engine's answers | T008 | T003, T004 |
