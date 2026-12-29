# Tasks: A flood can't delay the review of a withdrawal

**Input**: issue 76, the three reviews of PR 72, D-122, `research.md`
**Tests**: written first

## Phase 1: Tests
- [x] T001 Turns between kinds, users and apps, with the scene of the review of PR 72, in `auditor/api/tests/test_turns.py`
- [x] T002 The upper end per app, as a setting with a default, in `auditor/api/tests/test_turns.py`
- [x] T003 Must not: a record is never reviewed, or twice, in `auditor/api/tests/test_turns.py`
- [x] T004 Two older tests name an exact order in which challenges came before anything else: `auditor/api/tests/test_too_many.py`, `auditor/api/tests/test_fixed_rules.py`

## Phase 2: Code
- [x] T005 `auditor/api/agents/reviews.py`, `auditor/api/main.py`
- [x] T006 Indexes: `db/migrations/0022_turns.sql`
- [x] T007 The setting: `compose.yaml`, `.env.example`, `auditor/api/.env.example`

## Phase 3: Checks
- [x] T008 The scene on a real stack: `attacks/security/test_flood.py`
- [x] T009 What choosing a record costs with a long queue
- [x] T010 Every suite, docs and records

## Phase 4: The review of PR 80
- [x] T011 Every record's turn comes within a bound, with random queues and attackers: `auditor/api/tests/test_waiting_ends.py`
- [x] T012 Rounds instead of the last hour's reviews, every 4th record the oldest, every second turn a block: `auditor/api/agents/reviews.py`
- [x] T013 The update beside a running auditor: `db/migrations/0022_turns.sql`, `auditor/api/tests/test_update_beside.py`
- [x] T014 Two scenes on a real stack, seen to fail on the first version: `attacks/security/test_flood.py`
- [x] T015 What it costs with 800,000 waiting records
