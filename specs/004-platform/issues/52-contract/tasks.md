# Tasks: One written contract for apps

**Input**: issue 52, `specs/004-platform/` (US1 to US3, FR-005 to FR-010, FR-017, FR-019, SC-007), `research.md`, the contract in `docs/api/`
**Tests**: written first and seen to fail

## Phase 1: The contract
- [x] T001 `docs/api/README.md`, `errors.md`, `settings.md`: written, read as a builder and as an attacker

## Phase 2: Tests
- [x] T002 [US1] Every address right, wrong and repeated; errors never repeat what was sent, in `engine/tests/v1/test_addresses.py` (FR-006, FR-008, US3.3)
- [x] T003 [US1] A session before its login, in `engine/tests/v1/test_before_login.py` (FR-007)
- [x] T004 [US1] A batch is kept whole or not at all, and sent again, in `engine/tests/v1/test_behaviour.py`
- [x] T005 [US2] Settings: levels, proofs, unknown actions, in `engine/tests/v1/test_settings.py`; the command, in `engine/tests/stack/test_app_command.py` (FR-005, FR-017)
- [x] T006 [US3] Test keys leave nothing, in `engine/tests/v1/test_test_keys.py` (FR-010, US3.2, US3.5)
- [x] T007 [US3] The saved copy, the list of errors and the examples in the docs, in `engine/tests/v1/test_written_contract.py` (FR-009, US3.4)
- [x] T008 A quiet record of `/v1` is cleared as one of `/evaluate`, in `engine/tests/v1/test_records.py` (what the engine writes) and `eval/auditor/tests/test_v1_records.py` (what the auditor does with it) (D-072, D-074)

## Phase 3: Code, one commit each
- [x] T009 `db/migrations/0016_contract.sql`, `db/apps.py`
- [x] T010 The decision code learns what `/v1` needs: `engine/core/`, `engine/persistence/`, `engine/main.py`
- [x] T011 `engine/v1/`, `engine/Dockerfile`
- [x] T012 `docs/api/openapi.v1.json`

## Phase 4: Checks
- [x] T013 Attack test in `attacks/security/`, its result in `RESULT.md`
- [x] T014 Architecture docs, decisions, problems
- [x] T015 Engine suite, auditor, method, lint, types; `engine/tests/test_same_decisions.py` unchanged

## Coverage
| Acceptance criterion | Test | Code |
|---|---|---|
| Each address: right, wrong, repeated | T002 | T011 |
| An unknown action is refused | T002, T005 | T011 |
| A session that started without a user can't change its user after login | T003 | T010, T011 |
| A quiet customer's record is cleared as through `/evaluate` | T008 | T010 |
| A batch that failed halfway can be sent again | T004 | T010 |
| A test key leaves nothing in real data | T006 | T011 |
| A changed contract fails the check | T007 | T012 |
| The old formats answer as before | `test_same_decisions.py`, unchanged | T010 |
| Must not: a reason or an error repeats what was sent | T002 | T011 |
