# Trace Brief: A person can judge a case and lift a block

**Spec**: `specs/004-platform/spec.md` | **Traced at commit**: `95e8aed` | **Date**: 2026-12-28
**Citation check**: passed on 2026-12-28. The lines are those of `95e8aed`; this issue then moves some of them

## Scope traced
- What makes a block come back after it was lifted, for each of its three reasons, in Redis and in Postgres (FR-016, US5.2, US5.4, P-092).
- What the dashboard can read and write today, and what knows who is logged in (FR-016, SC-008, D-086).
- Not traced: the AI's review itself. A lift and a verdict change nothing in it.

## Entry points
- A question: `judge` takes the session's lock and reads the block inside it (`engine/main.py:573-602`)
- When something can't be read, `answer` reads the block again and asks for proof (`engine/main.py:536-554`)
- A proof, or a login reported at `/v1`: `refuse_if_blocked` (`engine/main.py:353-356`, `engine/v1/desk.py:145-151`)
- A batch: it reads the session under the lock, and asks for no block (`engine/core/orchestrator.py:177-189`, `engine/core/orchestrator.py:199-202`, `engine/core/orchestrator.py:301-304`)
- The page of a case: one route, asked every 2 seconds (`auditor/dashboard/app/api/logs/[id]/route.ts:15-29`)

## Behaviour today
**A lifted block**
- `lifted_at` exists, and the engine's one statement already ignores a block that has it (`db/migrations/0014_app_on_every_row.sql:40`, `engine/persistence/audit_logger.py:52-59`)
- Nobody can set it: the engine may insert a block and change `last_answer_at` only (`db/migrations/0008_blocks.sql:19`)

**Why the block comes back.** Three things block, in this order (`engine/core/orchestrator.py:530-537`):

| Reason | Where it stays | What happens at the next question after a lift |
|---|---|---|
| `strikes`: 3 or more | `strikes` of the session. The BLOCK itself adds 2 (`engine/core/orchestrator.py:733-734`), so it is at 5 or more | Blocked again, until 0.5 per 10 seconds have faded |
| `robot_mouse`: a robot's line | `last_score` in the mouse state (`engine/persistence/session_repository.py:114-127`) | Blocked again at once |
| `forbidden_action` | Nowhere: it is in the question (`engine/core/orchestrator.py:536-537`) | Another action is fine, but the session has 2 strikes |

**What else a block leaves**
- In the session: trust 0, no proof, no ALLOWs in a row (`engine/core/orchestrator.py:733-737`)
- For the device: a time in Redis until which new sessions are strict (`engine/persistence/session_repository.py:397-416`). A new session copies it when it starts (`engine/persistence/session_repository.py:336-345`), or gets it at its login (`engine/persistence/session_repository.py:389`)
- That time is one number for all sessions of the user on the device, and the later end wins (`engine/persistence/session_repository.py:409-416`). So nobody can tell which session caused it, and a lift can't take out its part
- For the device in Postgres: 24 hours strict after any block there that isn't lifted (`engine/persistence/audit_logger.py:29`, `engine/persistence/audit_logger.py:52-59`)
- The answer to the blocked question is kept for 60 seconds or more (`engine/persistence/session_repository.py:548`), and given again before anything else is looked at (`engine/core/orchestrator.py:417-420`)
- Typing from before the block waits in the keyboard state. It is learned at the next clean ALLOW on a known device (`engine/core/orchestrator.py:853-858`)

**What must stay**
- Batch numbers: an older batch is refused by them (`engine/core/orchestrator.py:210-214`, `engine/core/orchestrator.py:311-315`). Put back to 0, recorded batches could be sent again
- `no_input` asks for a proof when not one event came (`engine/core/orchestrator.py:583-584`). Dropping the input would cause it, so the session must remember that some had come

**Who is logged in**
- The dashboard's login is a row with a token, an end and a user, and the user has the role (`db/migrations/0006_dashboard_login.sql:10-20`, `db/migrations/0004_dashboard.sql:4-11`)
- The routes ask for the role `admin` (`auditor/dashboard/lib/access.ts:10-15`)
- The dashboard's database login may change users and sessions (`db/migrations/0004_dashboard.sql:11`, `db/migrations/0006_dashboard_login.sql:54`). So the database can check a login, but whoever controls the dashboard's server can make one: that is what D-086 leaves open
- The dashboard sees no block (`db/migrations/0014_app_on_every_row.sql:22-24`)

**Moments that can cross**
- A question and a lift: the block is read inside the session's lock (`engine/main.py:594-599`), but a lift comes from another service and doesn't take that lock
- A batch reads the mouse, then writes it back (`engine/core/orchestrator.py:301-304`). A lift that deleted Redis keys itself could be overwritten by it. So the engine forgets, under its own lock, when it next sees the session
- A block's own answer is kept after the block is saved (`engine/core/orchestrator.py:926-937`), so a lift can come between the two

## Completeness claims
- Three reasons, and no fourth: `grep -rn "block_reason = " engine/core` returned 4 lines, all in the orchestrator: its start with none, and the three
- What a block reads and leaves in Redis is all in one file: `grep -rnE "setex|psetex|\.delete\(|sadd|srem" engine --include=*.py --exclude-dir=tests` returned `session_repository.py`, and one line of `repository.py`: the last place of a user, which no block uses
- `find_block` is asked in 4 places, all in `engine/main.py`: `grep -rn "find_block(" engine --include=*.py --exclude-dir=tests`, without its definition
- Nothing in the dashboard writes to `engine` or `auditor`: `grep -rnE "INSERT|UPDATE|DELETE" auditor/dashboard/app auditor/dashboard/lib` returned nothing for them

## Not verifiable locally
- How long a person needs to judge a real case, and whether an hour of block and 24 hours of a strict device leave them enough time. Real cases would show it

## Open questions
- Does a lift go through the database or through an address of the engine, D-086? (non-blocking; the developer). Built as the plan says: one database function, called from one place in the dashboard, so an address of the engine could replace it
