# Feature Specification: M0 Foundation

**Milestone**: M0 Foundation | **Base commit**: `58aaccd` | **Created**: 2026-12-27 | **Status**: its plan was approved by the developer, 2026-12-27
**Input**: `docs/remaster-plan.md` (M0), decisions D-004 to D-025

## Purpose
Everything later depends on a project that runs on one laptop, checks itself, and records its own story. Today the
services need the developer's live cloud accounts, and nothing checks a change automatically.

## User Scenarios

### US1: Run everything locally (P1)
- **Given** a fresh clone and no cloud accounts, **when** the developer follows the README, **then** the engine, the
  auditor and the analyst dashboard start and answer.
- **Given** the stack is running, **then** no service contacts the old hosted database or cache.
- **Given** the stack is stopped and started again, **then** the stored data is still there.

### US2: Every change is checked (P1)
- **Given** a pull request, **when** a test fails, **then** it can't be merged.
- **Given** a pull request, **then** its checks need none of the developer's personal accounts or secrets.

### US3: The old version stays measurable (P1)
- **Given** any later change, **when** someone asks for version 2.1, **then** they get exactly the imported code.

### US4: Work follows one method, on the record (P2)
- **Given** a new session, **when** it opens the repo, **then** it finds the rules, decisions, problems and plan there.
- **Given** an agent session, **when** it tries to merge or push to `main`, **then** it is stopped.
- **Must not**: private details or unconfirmed notes about the developer become public.

### US5: The docs tell the truth (P2)
- **Given** the eight known mismatches between docs and code, **when** M0 ends, **then** none remain.

### US6: The whole system is designed before it is rebuilt (P2)
- **Given** the recovered planning, **when** M0 ends, **then** the developer has approved a system spec and a design.

## Requirements
- **FR-001** The imported code is permanently marked as version 2.1 before the engine or auditor changes.
- **FR-002** One documented command starts the whole system on the developer's laptop.
- **FR-003** Development, tests and checks need no hosted database or cache.
- **FR-004** Database structure is versioned with the code and can be built from nothing.
- **FR-005** Each service has its own database login, limited to its own data.
- **FR-006** Policy search, analyst login and the live event feed keep working after the move.
- **FR-007** Location lookup works when its data file is present; without it, the service still starts and says so.
- **FR-008** Every pull request runs the tests and code checks, and failing ones block the merge.
- **FR-009** Rules, decisions, problems, plan, case study and post drafts live in the repo.
- **FR-010** Agent sessions can't merge, push to `main`, or write to GitHub as the developer.
- **FR-011** Docs match the code for mismatches D-1 to D-8, and the engine reports one version number.
- **FR-012** A system spec and a system design exist, approved by the developer.
- **FR-013** Detection behaviour does not change in M0: same inputs, same decisions.

## Success Criteria
- **SC-001** From a fresh clone to a working system in 15 minutes or less, not counting downloads.
- **SC-002** The running stack uses 3 GB of memory or less.
- **SC-003** All tests pass with no personal account configured.
- **SC-004** Fixed input sessions give identical decisions and scores on version 2.1 and at the end of M0.
- **SC-005** No secret, work account or private detail is found in the published records.

## Edge Cases
- The location data file is missing. The database is empty on first start. A port is already in use by OpsAgent.

## Assumptions
- Existing data in the old hosted database is not moved (agent assumption: it is demo data).
- The old demo app is not moved to the local database; M2 replaces it (agent assumption).

## Out of Scope
- Security fixes (M1), the payouts app (M2), detection changes (M4), deployment (M5).
