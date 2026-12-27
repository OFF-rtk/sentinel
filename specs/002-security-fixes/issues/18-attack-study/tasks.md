# Tasks: Spec, plan and the attack study on main

**Input**: issue 18, `specs/002-security-fixes/spec.md` (FR-023, SC-001, SC-007), `specs/002-security-fixes/plan.md` part 1
**Tests**: written first and seen to fail, then committed before the change.
**No trace**: nothing in the engine, the auditor or the dashboard changes.

## Phase 1: Tests

- [X] T001 The skills, the constitution and the rules let an open hole be named, and still keep secrets, passwords that may still work
  and personal data out, in `.claude/skills/sentinel-sdlc/tests/test_skills.py` (D-053)

## Phase 2: Implementation

- [X] T002 The skills, templates, constitution, `sdlc.md` and the PR template follow D-053 (T001)
- [X] T003 The texts held back under D-026 return: problems, plan, decisions, knowledge base, case study
- [X] T004 The attack study in `attacks/security/`: scripts, notes, results, recording kit, both videos, `README.md`, `RESULT.md` (D-061)
- [X] T005 Records: decisions, problems, `docs/architecture-docs.md`

## Phase 3: Checks

- [X] T006 Every file of the study is in the repo, or listed in its README with the reason
- [X] T007 The setup of the README on a fresh copy, and every attack, compared with the saved results. Done in two parts: all 19 test files by the
  attack session from nothing (`results/rerun-from-nothing/`), then 6 of them again from this folder
- [X] T008 The whole diff, every commit and frames of both videos searched for secrets, emails, home folders and new recordings of people
- [ ] T009 Method tests, lint and the checks on GitHub

## Coverage

| Acceptance criterion | Test task | Implementation task |
|---|---|---|
| A person with only the repo can set up the copy and repeat every attack | T007 | T004 |
| The results match the saved ones | T007 | T004 |
| Every file of the study is in the repo or listed with the reason | T006 | T004 |
| Checks are green | T009 | all |
| Must not: a secret, a home folder or a new recording of a person | T008 | T003, T004 |
