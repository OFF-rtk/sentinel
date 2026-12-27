# Tasks: A stranger does not become the owner

**Input**: issue 23, `specs/002-security-fixes/spec.md` (FR-007 to 009, 011, 022, 023, SC-001 to SC-004, US2, US4/4),
`specs/002-security-fixes/plan.md` part 6, `research.md`, and the open points of issues 19, 20 and 22 (P-039, P-041, P-054)
**Tests**: written first and seen to fail, then committed before the code. Without another file named: `engine/tests/test_proof.py`.

## Phase 1: A device is known only after the app's proof (US2)
- [X] T001 [US2] The proof's address: who may call it, what it changes, not in a blocked session, nothing marked when it can't be saved (FR-008)
- [X] T002 [US2] A stranger's device, a missing and an empty one are never allowed, whatever was asked before (US2/1, SC-002)
- [X] T003 [US2] One proof lets the owner in on a new device, for several actions, and later sessions there need none (US2/4)
- [X] T004 [US2] `POST /sessions/{id}/proof` in `engine/main.py`, `db/migrations/0009_proven_devices.sql`, `engine/persistence/repository.py`

## Phase 2: Missing information earns nothing (US2)
- [X] T005 [US2] Typing without a usable window asks for proof (P-041); a held key doesn't
- [X] T006 [US2] People without a keyboard get through: a password manager without, touch with one proof
- [X] T007 [US2] A strange run counts at once, however fast someone asks (PRIV-35), and waiting doesn't clear it
- [X] T008 [US2] The rules in `engine/core/orchestrator.py`, the unusable window in `engine/core/processors/keyboard.py`

## Phase 3: The owner stays allowed (US2)
- [X] T009 [US2] The recorded person over the whole recording, three visits, small and large batches (SC-003, P-039)

## Phase 4: Learning only from proven sessions (US2, US4)
- [X] T010 [US2] Nothing typed by a stranger reaches the owner's models; a bot on the owner's device neither once it looks strange (US2/3, P-054)
- [X] T011 [US4] The identity model is made in normal use, from the same samples as the typing model, each once (US4/4, FR-009, FR-011)

## Phase 5: Signs that could never appear (FR-022)
- [X] T012 The last place is saved after an ALLOW and impossible travel asks for proof; the network-type sign is gone

## Phase 6: Records and checks
- [X] T013 Changed decisions in `engine/tests/test_same_decisions.py`; before and after in `results.md`
- [X] T014 The attack tests before and after; `attacks/security/RESULT.md` and `expected-failures.txt`
- [X] T015 Docs, the system spec's US4.2, problems, decision D-066
- [ ] T016 Engine tests in one run, types, lint, method tests

## Coverage

| Acceptance criterion | Test task | Implementation task |
|---|---|---|
| 0 of 10 strangers allowed | T002, T014 | T004, T008 |
| The owner in the recording is allowed | T009, T014 | T008 |
| The identity model exists after normal use | T011 | T008 |
| Must not: a stranger's samples reach the owner's models | T010 | T008 |
