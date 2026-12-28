# Trace Brief: One written contract for apps

**Spec**: `specs/004-platform/spec.md` | **Traced at commit**: `ed4c74f` | **Date**: 2026-12-28
**Citation check**: passed on 2026-12-28. The lines are those of `ed4c74f`; this issue then moves many of them

## Scope traced
- What `/v1` has to pass through and what it must not trust (FR-005 to FR-010, FR-017, FR-019, D-074).
- Not traced: how a risk is worked out, beyond the limit it is compared with.

## Entry points
- One function decides: `answer` calls `judge`, which calls the orchestrator (`engine/main.py:453-467`, `engine/main.py:474-498`)
- A batch: `check_stream`, then the orchestrator, for keys and mouse apart (`engine/main.py:325-343`, `engine/core/orchestrator.py:161-164`, `engine/core/orchestrator.py:259-262`)
- A proof: `prove_session` (`engine/main.py:265-292`)

## Behaviour today
**Sessions**
- A session without a user counts as never started (`engine/persistence/session_repository.py:412-415`), and is given no user later
- What a session changes is saved in one step, keys and mouse too when both are given (`engine/persistence/session_repository.py:235-245`). But each stream saves for itself, with its own last number
  (`engine/core/orchestrator.py:249-253`, `engine/core/orchestrator.py:341-345`)
- Saving adds the session to the list of its user, also when there is none (`engine/persistence/session_repository.py:283-284`)
- A block stops a session only together with its user (`engine/persistence/audit_logger.py:42`), so in a session without a user it would stop only the name that was tried
- Batches that aren't newer are refused (`engine/core/orchestrator.py:171-175`), also the one that was kept while its answer got lost

**The decision**
- The limit for a challenge comes from the mode, or from trust (`engine/core/orchestrator.py:506-511`)
- A proof answers every CHALLENGE of the session for 5 minutes, whatever kind it was (`engine/core/orchestrator.py:395`, `engine/core/orchestrator.py:550`), and always makes the device known (`engine/main.py:280-281`)
- An answer is kept for 60 seconds, without its signs (`engine/persistence/session_repository.py:498`, `engine/core/schemas/outputs.py:145-150`)
- An ALLOW without a bad sign teaches the models of the user whom the question names (`engine/core/orchestrator.py:793-797`)

**Where a free text of the app is trusted**

| Text | What it can do today | On `/v1` |
|---|---|---|
| The action (`auditor/api/agents/triage.py:57`) | Anything called "Login" is cleared after a code, a withdrawal too. "L-o-g-i-n" as well: only letters and digits are compared (`auditor/api/agents/triage.py:19-21`) | Only names of the settings. `login` is refused once the login is over, and no other name may look like it |
| The role (`auditor/api/agents/triage.py:30`) | `customer` clears quiet records. `intern`, `viewer` and `analyst` with a target that contains "prod", "admin" or "secret" are blocked for an hour (`engine/core/processors/context.py:208-220`): a rule that no app is told | Three words: `customer`, `staff`, `admin`. None meets that rule |
| The start of the session (`engine/persistence/audit_logger.py:198-204`) | A young age clears quiet records; a time in the future counts as age 0 | The engine notes it |
| `mfa_status` (`auditor/api/agents/record.py:91`) | Policies allow a large payment when it says `verified`, and the larger model is asked | From the proofs that were reported in this session |
| The address (`engine/core/processors/context.py:130-145`) | A text that begins like a private address, `10.anything`, has no place: no travel is noticed, and the country `private` is ordinary to the auditor (`auditor/api/agents/triage.py:31`) | A real IPv4 or IPv6 address. A private one is still taken: an app inside a network has them |
| The service (`auditor/api/agents/record.py:94`) | Shown to the model as it is | The app's name, from its key |
| The number of a question (`engine/persistence/session_repository.py:181-182`) | One name for the whole app: two sessions that both use "1" get in each other's way | It counts inside its session |
| The details (`auditor/api/agents/record.py:68-83`) | Listed names reach the model as facts, `confirmed_from_old_number` for example | As before: a program can't check them. The contract says who sees them |

**The auditor** reads the record only, never where it came from (`auditor/api/agents/reviews.py:33-45`), so a record in the same form is treated the same.

## Completeness claims
- The table above has every text of the app that a rule compares: read `auditor/api/agents/triage.py`, `record.py` and `judge.py` whole, and `grep -rnE "role|action_type|resource_target|mfa_status|service|session_start_time" engine/core engine/persistence engine/main.py`, whose other results only pass a value on or describe it
- Learning starts in one place: `grep -rn "_learn(" engine/core engine/main.py` returned its definition and one call
- `find_block` is asked in 4 places, all in `engine/main.py`: `grep -rn "find_block(" engine --include=*.py --exclude-dir=tests`, without its definition

## The contract, read twice before any code
**As somebody who builds a payouts app**
- Reports needed an address of their own, not one under the session: after an outage there may be no session, and fraud is known weeks later.
- Nothing said what to do at a logout, or with a password reset before any login. Both have a line now.
- A reason `earlier_challenge` said nothing that I could act on. Gone.
- My two pages count batches from 1 each. The contract says that numbers go on.

**As an attacker**
- *A weak proof opened everything.* A code by email at the login made the device known, and then a withdrawal that asks for a passkey was allowed without one. Now only a proof that every action takes makes a device known.
- *A report of a proof that is sent again later gives 5 new minutes.* The number of the report stops it.
- *Log in as yourself, then ask as the owner.* The first user whose login works, or who passes a proof, keeps the session.
- *Try three accounts in one session after a block for the first.* The block counts for a session without a user whatever name is asked next.
- *Call the withdrawal a login.* Refused after the login; before it nothing else can be asked.
- *Find out which names exist.* `user: null` is judged like a new device.
- *Hope for a test key in the real app.* It never says allow unless asked.
- Not closed: an app that passes the page's own word for the action, the user or a proof. Nothing in Sentinel can notice that.

## Not verifiable locally
- Whether 1 batch a second and 5 minutes fit a real app. M2b shows it.

## Open questions
- D-080, D-081 and D-085 (the developer). Option A of each is built; the plan says what a "no" would redo.
