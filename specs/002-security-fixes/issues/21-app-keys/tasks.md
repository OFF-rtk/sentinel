# Tasks: Only known apps ask, and each session has one owner

**Input**: issue 21, `specs/002-security-fixes/spec.md` (FR-001, 002, 004, 023, SC-001, US3), `specs/002-security-fixes/plan.md` part 4,
`research.md`
**Tests**: written first and seen to fail, then committed before the code. Without another file named: `engine/tests/test_app_keys.py`.

## Phase 1: The app key (US3)
- [X] T001 [US3] Without the right key every address but `/health` answers 401 and stores nothing; the same request with it works (US3/1, FR-001)
- [X] T002 [US3] The key is compared in constant time, and is in no log, answer or storage; without a good key the engine doesn't start
- [X] T003 [US3] A page in a browser gets no permission to call
- [X] T004 [US3] `scripts/create-env.sh` makes the key, and only the engine gets it, in `engine/tests/stack/test_stack_files.py`
- [ ] T005 [US3] The key in `engine/main.py`, `compose.yaml` and `.env.example`; the CORS rule goes

## Phase 2: One session, one owner (US3)
- [X] T006 [US3] The engine names each session; one nobody started gets 404, another user or device 403, and nothing is stored (US3/2, FR-002)
- [ ] T007 [US3] `POST /sessions`, and the check before events and questions, in `engine/main.py` and `engine/persistence/session_repository.py`

## Phase 3: An answer fits one question (US3)
- [X] T008 [US3] Same question, same answer, also with others in between; another question, user or session: 409 (US3/4, US3/5, FR-004)
- [ ] T009 [US3] The answer is kept with a fingerprint of its question, in `engine/core/orchestrator.py`

## Phase 4: Limits
- [X] T010 A banned user is limited like everyone, so one session can't fill the review queue without end
- [ ] T011 The limit is counted before the ban is answered, in `engine/main.py`

## Phase 5: Records and checks
- [X] T012 The attack scripts carry the key and start sessions; replays still run on `v2.1`
- [ ] T013 The attack tests on a running engine; `attacks/security/RESULT.md` and `expected-failures.txt`
- [ ] T014 Docs, problems, decision D-064
- [ ] T015 Engine tests, types, lint, method tests

## Coverage

| Acceptance criterion | Test task | Implementation task |
|---|---|---|
| Without a key 401 and nothing stored | T001 | T005 |
| Another user or device in a session 403 | T006 | T007 |
| Another question with an old `eval_id` 409 | T008 | T009 |
| Must not: the key is in a log or in the repo | T002, T004 | T005 |
