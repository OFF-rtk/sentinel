# Results: attacking Sentinel at `026b149`

Run on 2026-12-27 on an isolated copy on one laptop. How to repeat it, and what these results can't show: [README.md](README.md). Nothing was fixed during the study. The state now is in the table "After the fixes". "After the fix" in each entry tells what each issue's own run showed at that time.

## After the fixes
The whole study ran once more on 2026-12-28, on `e2ae2f3`, with every fix of issues 19 to 25 in it: 20 of 21 test files pass, 81 of 82 tests. Outputs: `results/after-issue-25/`. The engine's own 775 tests passed in one run on the same commit.

Issue 42 came after that run. With it, on `eb6f0d2`, only the 8 files about the mouse, the signals and the takeover ran again, and all pass (`results/after-issue-42/`); the engine's 820 tests passed in one run on `eb6f0d2`, with the same engine code.

**Issue 62** came after issue 54's run. On `e9b94dc`, `test_part_down.py` passed in 10 of 10 runs and `test_priv03_priv07_database_down.py` in one. The other files were not run again. Both failures of `test_part_down` below are explained and gone: `results/after-issue-62/after_an_outage.txt`.

**The newest whole run** (issue 74, `4e204f0`, 2026-12-29): 27 of 28 files pass, 120 of 121 tests. PRIV-16 fails as before. Outputs: `results/after-issue-74/`. This is all of M1, M1b and M2a together, on a copy with an empty database. The laptop was in use (load 2 to 5, `load.txt`).
- **Every row of the table below** was compared with the outputs of the run on `e2ae2f3`. No answer got weaker. Better: P-013 (issue 42) and PRIV-29 (issue 76).
- **Compared with issue 54's run**, both failures in `test_part_down` are gone (issue 62). 13 tests are new: analysts (5), a flood before a login (2), a flood before a withdrawal (4), and 2 more for PRIV-29. Otherwise no answer of the engine changed, except that a question now also gets a `sentence`.
- **A whole run on `2cee6fa`, an hour before, had 119 of 121.** The second failure was made by a test: the new case with four other users needs 21 reviews, more than an app gets in a minute (D-146), so the next test found none left. Alone that test passed. The new case now waits a minute afterwards, and everything ran again from nothing (P-149, `results/after-issue-74/first-run/`).

**The whole run before it** (issue 54, `dd88769`, 2026-12-28): 23 of 25 files pass, 105 of 108 tests. PRIV-16 fails as before. Outputs: `results/after-issue-54/`. The two others are in `test_part_down`, and neither comes from issue 54:
- `test_postgres_stopped`: one 503 more, 1.5 seconds after Postgres was back. It happens without issue 54 too: over whole runs of the file in turns, the engine of issue 52 (`f0978d9`) failed 5 of 6 and that of issue 54 (`64f79ba`) 6 of 6 (`part_down_compared.txt`).
  Cause, shown in issue 62: after a failure only one request tries Postgres, and the reading of the app keys took that turn. Nobody was let in by it (P-123).
- `test_others_go_on_while_20_questions_wait`: a 429 for a new session. The test starts over 40 sessions in a short time, and an app may start 20 a second (P-124). Not seen again in 12 runs on each engine.

Compared with issue 52's run, no answer of the engine changed. New are the 5 tests about lifts, and a line on the case page about the block.
After that run the review of PR 64 changed when an old proof counts and what a late lift forgets (P-112, P-113). On `5f6027c`, with those fixes, the 13 files about lifts, blocks, proof, `/v1`, two apps and outages ran again: 70 of 71 tests pass, outputs in
`results/after-issue-54/after-review/`. The one that fails got the 503 described above in its setup, right after the file that takes Postgres down. The other 12 files were not run again on it.
After the second review, on `2d1a49b`, where every report is noted when it comes, 11 files about lifts, blocks, proof, `/v1`, two apps and outages ran again: 57 of 58 tests pass, outputs in `results/after-issue-54/after-second-review/`. The one is a 503 in a test's setup in the file that takes
Postgres down; `test_part_down` passed whole this time.

**The one before that** (issue 52, `95e8aed`, 2026-12-28, with issue 44 after its review in it): 23 of 24 files pass, 101 of 102 tests. The same one fails as before, PRIV-16. Outputs: `results/after-issue-52/`.
Compared with issue 44's run: 8 tests more (7 for `/v1`, 1 for bodies that never end). Otherwise only times, made-up names and counts differ. No answer of the engine changed.
After that run the review of PR 53 changed what a small action may change (P-108). On `4da2e35`, with those fixes, the 13 files about proof, travel, typing, the auditor and the apps ran again: 61 of 61 tests pass, outputs in `results/after-issue-52/after-review/`.
The reviewer ran the other 11 files on `f0978d9` (the same code), with `test_v1_contract.py`: 47 of 50 tests pass. PRIV-16 fails as before; two of `test_part_down.py` failed once and are not from issue 52 (the review of PR 53 says why). Those outputs are not in the repo.
After the second review's fixes (P-108, P-109), on `4491947`, the 7 files about proof and the contract ran again: 41 of 41 tests pass, outputs in `results/after-issue-52/after-second-review/`. The other 17 files were not run again on it.

**And the one before** (issue 44, `f508bc4`, 2026-12-28, with issues 42 to 45 in it): 22 of 23 files pass, 93 of 94 tests. The same one fails as before, PRIV-16. Outputs: `results/after-issue-44/`. Every difference from the run on `e2ae2f3`:
- **12 tests more**: 4 for honest mouse lines (issue 42), 1 for what the model gets (issue 27), 1 for blocks from many sessions (issue 45), 6 for two apps (issue 44).
- **PRIV-29 and A-2, other numbers of model calls** (6 instead of 2, and 7 instead of 14; PRIV-30: 1 instead of 2): the newer auditor (issues 27, 37 and 45). The run after issue 45 had the same numbers.
- **The dashboard's case shows the line "App: first"** (issue 44), and its container used 63 of 384 MB instead of 98 (cause not looked for).
- The rest is times, made-up names and counts that differ on every run. No answer of the engine changed.

**28 of the 33 holes are closed, 5 are harder but not closed, 0 are as open as before.** Issue 76 closed PRIV-29, with a wait that is left (its row). Issue 42 doesn't change the count: P-013 is better, but still not closed. "Closed" means that the attack we tried no longer works, not that no other way exists.
Each entry below counts as one hole. Not counted: the takeover, which combines two of them, the real recording, and "a part that is full, stopped or frozen", which was added with issue 25.

| Hole | What it was | Now | Test | Result on `4e204f0` |
|---|---|---|---|---|
| P-010, PRIV-12 | No authentication, any user ID | closed | `test_p010_priv12…` | 401 for all |
| PRIV-12, second part | A repeated question ID returns an old answer | closed | `test_priv12_repeated_question` | 409 |
| P-012 | Invented events; a new session clears the record | **harder** | `test_p012_forged_telemetry` | 0 of 10 withdrawals allowed on a device without a proof. On a proven device the engine still can't tell invented events from real ones |
| PRIV-17 | Skipped batch numbers cost nothing | closed | `test_priv17_skipped_batches` | 0.5 strikes |
| PRIV-20 | Leaving out the device gets a strange one trusted | closed | `test_priv20_to_priv28`, `test_priv20_priv35_takeover` | 403, and not saved as known |
| PRIV-35 | Asking right after typing | **harder** | `test_trained_by_stranger…`, `test_real_recording` | Stranger 0 of 10, bot 0 of 10, owner 10 of 10. With a young model (80 windows) a stranger at the owner's proven device is still allowed (P-072) |
| PRIV-23 | Keys never released count as typing | closed | `test_priv20_to_priv28` | 0 windows learned |
| PRIV-28 | A date in the future wipes a bad score | closed | `test_priv20_to_priv28` | Score stays 1.0 |
| PRIV-3 | Database down: an unknown device is trusted | closed | `test_priv03_priv07…`, `test_part_down` | 503 |
| PRIV-1 | The typing model breaks at 50 windows | closed | `test_priv01_model_stops_at_50`, `test_priv01_small_batches` | Learns on, 0 errors |
| PRIV-4 | It never learns who the user is | closed | `test_trained_by_stranger…` | 1 identity model stored. Not shown: that it tells people apart |
| PRIV-24 | A failed challenge still teaches | closed | `test_priv20_to_priv28` | 0 windows learned |
| PRIV-8 | Someone else's block locks the owner out | closed | `test_priv08_ban_locks_out_victim` | No BLOCK for the owner. Someone logged in as the owner who knows the device's name can still cost them one code per login for 24 hours |
| P-013 | People who use the keyboard get banned | **harder** | `test_p013_priv02_priv18_signals` on `eb6f0d2` (issue 42) | Clicks with Enter never block, also not together with a jump of the cursor: CHALLENGE, and ALLOW after one code. **Still a BLOCK**: the number pad as a mouse, on its diagonal keys, and with a mouse a push along the edge of the screen with one bump of more than 3 pixels (P-091) |
| PRIV-16 | Strangers keep analysts out of the dashboard | **harder** | `test_priv15_16_33_34_dashboard` | **This test still fails**: 429 from a new browser. 200 from one that logged in before |
| PRIV-18 | An impossible mouse jump isn't noticed | closed | `test_p013_priv02_priv18_signals` | Score 1.0 |
| PRIV-2 | Impossible travel can't be noticed | closed | `test_p013_priv02_priv18_signals`; `engine/tests/test_proof.py` for the travel | The last place is stored, and travel asks for proof. It is easy to avoid with many small steps: [threat model](../../engine/docs/threat-model.md) |
| PRIV-21 | A hidden character keeps an action out of the log | closed | `test_priv20_to_priv28` | 422 |
| PRIV-27 | A nonsense date avoids the block | closed | `test_priv20_to_priv28` | 422 |
| A-2 | Five harmless requests hide an attack | closed | `test_priv29_31_32_a2_auditor` | The attack is reviewed first |
| PRIV-29 | Junk requests hold up real reviews | closed | `test_priv29_31_32_a2_auditor` | A record's review comes after a number of others that is fixed when it arrives, whatever comes later (issue 76). Made-up questions: 0 model calls before the attack's turn. 5 blocked sessions each of 4 other users: 5 reviews before it, before issue 76 all 20. **What is left is a wait**: a user gets 5 reviews of blocks a minute, so behind 6 blocked sessions of the same user it took about a minute, and behind 30 still 6 to 8. The block itself doesn't wait, and nothing is lost |
| P-011, PRIV-11, PRIV-19 | The AI's answer alone lifts and sets bans | closed | `test_p011_priv11_priv19_auditor` | No answer changes a ban. Not tested: a real language model |
| PRIV-31 | An unclear AI answer lifts a ban | closed | `test_priv29_31_32_a2_auditor` | Ban kept, 3 of 3 |
| PRIV-32 | Pardoned, then banned by your own retries | closed | `test_priv29_31_32_a2_auditor` | The block stays as the engine set it |
| PRIV-7 | One slow database read holds up everyone | closed | `test_priv03_priv07…`, `test_part_down` | Slowest of 20 others 0.01 seconds, also with 20 questions waiting |
| PRIV-25 | One big batch holds up everyone | closed | `test_priv22_25_30_size` | `/health` 0.05 seconds at most |
| PRIV-22 | Long texts fill Redis, and bans stop working | **harder** | `test_priv22_25_30_size`, `test_part_down` | One account can't, a stranger without one can't since issue 70 (`test_flood_before_login`), and a full Redis lets nobody in. Many accounts can still fill it, and then owners aren't allowed either |
| PRIV-30 | Big records stop the dashboard | closed | `test_priv22_25_30_size`, `test_priv30_auditor_big_records` | The engine refuses such records, so none reached it: 0.01 seconds, 98 of 384 MB. The auditor leaves them to a person |
| PRIV-26 | A banned user has no speed limit | closed | `test_priv20_to_priv28` | 59 of 60 calls refused |
| PRIV-6 | Typed text in the engine's log | closed | `test_priv06_typed_text_in_log` | Nothing found |
| PRIV-15 | The page check can be skipped | closed | `test_priv15_16_33_34_dashboard` | Sent to the login |
| PRIV-33 | A strange amount breaks a case | closed | `test_priv15_16_33_34_dashboard` | Both open |
| PRIV-34 | "Don't remember me" gives a longer login | closed | `test_priv15_16_33_34_dashboard` | 12 hours |

**The auditor's fixes together with the engine's** (issue 43, `d0949fa`, same product code as `c876cb3`): the study above ran before the newest auditor (issue 37) was joined with the engine. The five files about the auditor and the dashboard ran on both together: 18 of 19 tests pass, the same one fails (PRIV-16). `test_priv09_what_the_ai_gets` first had to learn what the engine asks for since issue 21 (P-093). Outputs: `results/after-issue-43/`.
In the A-2 test the five harmless records now get a review too, 6 model calls in all, because the test's user is a `seller` and only a `customer`'s quiet records are cleared (D-072).

**The takeover** (PRIV-20 with PRIV-35, `test_takeover_10_accounts`): closed as tested. Stranger allowed 0 of 10, before 10 of 10; the owner 10 of 10.

**Still open besides these**: a young model at the owner's own device (P-072: #88, by 2027-02-19), rare honest mouse lines that still count as a robot's (P-091: #87, by 2027-02-19), a mouse stroke over two batches (P-084: #87), and many accounts that together fill Redis (PRIV-22: #84, by 2027-01-15). Of the others in the table: PRIV-16 is #85, by 2027-01-15; P-012 is #89 and impossible travel in small steps (PRIV-2) is #90, both by 2027-02-19. The dates are targets (D-156); [the threat model](../../engine/docs/threat-model.md#what-stays-with-a-date) lists every one.
Starting sessions without a limit per second is closed by issue 44: 20 a second for each app. Nothing here says how often real people are stopped by mistake; M3 measures that.

## Numbers on the landing page
The dashboard's page `/welcome` shows these numbers and no others, and takes them from here. After a newer run change them in this table, then run `npx pnpm@10.34.10 run docs` in `auditor/dashboard/`. A test counts each one again in the file it comes from, and compares commit and day with the sentences about the runs above.

| Name | Number | Commit | Day | Comes from |
|---|---|---|---|---|
| `stranger_first` | 10 of 10 | `026b149` | 2026-12-27 | [output](results/takeover-10-accounts-output.txt) |
| `harmless_questions` | 15 | `026b149` | 2026-12-27 | [output](results/takeover-10-accounts-output.txt) |
| `stranger_before` | 10 of 10 | `026b149` | 2026-12-27 | [output](results/takeover-10-accounts-output.txt) |
| `stranger_now` | 0 of 10 | `4e204f0` | 2026-12-29 | [output](results/after-issue-74/test_takeover_10_accounts.txt) |
| `owner_now` | 10 of 10 | `4e204f0` | 2026-12-29 | [output](results/after-issue-74/test_takeover_10_accounts.txt) |
| `holes_closed` | 28 of 33 | `4e204f0` | 2026-12-29 | [the table](RESULT.md#after-the-fixes) |
| `holes_harder` | 5 of 33 | `4e204f0` | 2026-12-29 | [the table](RESULT.md#after-the-fixes) |
| `study_passed` | 120 of 121 | `4e204f0` | 2026-12-29 | [outputs](results/after-issue-74/) |

### In plain words: what is only harder
One line for each hole that the table above calls "harder", in its order.

| Hole | On the page |
|---|---|
| P-012 | Somebody who is logged in as the owner, on a device the owner has proven, can send made-up typing. Sentinel can't tell it from real typing. |
| PRIV-35 | While Sentinel has seen little of the owner's typing, it lets a stranger through on the owner's own device. |
| P-013 | Honest people can still be blocked as robots, for example when they move the pointer with the number keys. |
| PRIV-16 | Strangers can use up the login tries of the dashboard. Staff then have to wait, unless their browser has logged in before. |
| PRIV-22 | Many accounts together can fill Sentinel's memory. Then nobody gets an allow, not even the owner. |

### In plain words: the tests that failed
One line for each test that failed in the run behind `study_passed`. Sentinel refused somebody whom the test expected it to serve. No stranger was let in.

| Test | On the page |
|---|---|
| `test_priv16_strangers_cannot_keep_analysts_out` | Strangers used up the login tries of the dashboard, and staff had to wait. This hole is still open, and listed below. |

## Between two apps (added with issue 44)
Not one of the 33 holes: before issue 44 there was only one app. `test_two_apps.py` attacks with a good key of another app, on `f508bc4`.

| Attack | Result |
|---|---|
| Use the first app's session: typing, a question, a proof | 404 each. Control: 200 for the first app |
| Use a device that was proven in the first app, under the same user name | CHALLENGE |
| Get blocked in one app, to hurt the same user name in the other | The owner in the first app: ALLOW |
| SQL with the engine's login, for the other app or for none | 0 rows of the first app's block. For the first app: 1 |
| 600 new sessions of one app at once | 40 started in 1.0 second (20 per second of the clock). The other app's slowest batch: 0.04 seconds |
| Go on with a revoked key | Refused after 31 seconds; the app's other key goes on |
| Look for a readable key in the table of keys and in all logs | None |
| 40 requests whose body never ends, more than the app's 30 places (found by the review, P-103) | Before the fix the same app's login got no answer in 15 seconds. On `10dcca8`: 0.01 seconds, and the 40 are closed with a 408 after 10 seconds |

The last row and a second run of the others are in `test_two_apps_after_review.txt` (Python's warnings about open sockets are left out). The rest of the study was not run again after the review.

## The contract for apps, `/v1` (added with issue 52)
Not one of the 33 holes: before issue 52 there was no `/v1`. `test_v1_contract.py`, on `95e8aed`; the row about the owner's own device on `4da2e35`. Output: `results/after-issue-52/`.

| Attack | Result |
|---|---|
| Log in as yourself, then ask as the victim in the same session, or log in as them too | `other_user` both times. Control: the thief's own withdrawal is allowed |
| Call a withdrawal `login` after the login, so that a code clears it (D-074) | `after_login`; `Login`, `log-in` and names outside the settings: `unknown_action`. No record |
| The password and the mailbox are stolen: an email code, on the thief's device | The one action that takes email: allow. Withdraw: challenge, also on the next visit. The device isn't known |
| The same thief with a copy of the owner's device number, whose cursor jumps: withdraw, then the email code and the small action, then withdraw | challenge, allow for the small one, and **challenge** again. Control: the owner is allowed |
| A blocked robot tries another user name before the login, and a code | Block, and `blocked` |
| Compare the login of a known and of an unknown name | The same answer |
| 1,738 questions with a test key in a few seconds, asking for `allow` for a real user | No new row. The slowest real question of the same app meanwhile: 0.04 seconds. A real session: `no_session`; an old address: 403 |
| Send a password as action, role, field name, key and outcome | It is in no error and not in the engine's log |

**Found on the way and closed**: a test key put into `.env` as `SENTINEL_APP_KEY` would have taken the place of the first app's real key, without a word (P-106). Not attacked on the copy; shown by
`test_the_key_in_the_settings_is_never_changed_silently` in `engine/tests/test_app_keys.py`, which failed before.
**Found by the review and closed**: before `2b0227c` an email code for a small action also cleaned the evidence for a big one (P-108). Shown by `engine/tests/v1/test_full_allow.py`, of which 22 tests failed on the code before; this attack file did not show it, because its thief had an unknown device.
**What this doesn't show**: how long an app takes for an unknown name, which is up to the app.

## A flood of failed logins before a withdrawal (added with issues 55 and 76)
Not one of the 33 holes; the reviewer of PR 72 found it. `test_flood.py`, on `3aa21a3`, with fixed answers instead of a model. Output: `results/after-issue-76/test_flood.txt`.
- **In the victim's name**, 330 failed logins: the withdrawal keeps its place in the queue.
- **In 40 other names**, 10 each: the withdrawal is the 2nd review by the AI. With the auditor's code before issue 76 it was the 377th: 200 in the first minute, and as it took longer than a minute, each name got more. In the first minute the app got 20 reviews, its upper end.
- **Behind the thief's own small actions** (found by the review of PR 80): 6 allowed ones a minute with a risk of 0.3. The withdrawal is the 2nd review of this user. With the auditor of `d83ba70`, this issue's first version, it had none after 3 minutes and 19 such actions.
- **Behind names that come back** (same review): 16 names had a review, then one of them fails again, and after it the 15 others and 31 new ones. The oldest record is the next review. With the auditor of `d83ba70` it had none in the first minute.

## Lifting a block (added with issue 54)
Not one of the 33 holes: before issue 54 nobody could lift a block. `test_lift.py`, on `dd88769`. Output: `results/after-issue-54/test_lift.txt`.

| Attack | Result |
|---|---|
| Lift without a login, with a made-up cookie, with a login that has ended | 401 each |
| Lift as a viewer; as an admin, but sent from another page or from none | 403 each. Control, the admin on the page: 200 |
| Ask the engine to lift it, with the app's key | 404: there is no such address |
| SQL with the login of the engine or the auditor | Refused by the database |
| SQL with the dashboard's own login | It can't change the row, and the function says `no_login` without an admin's open login |
| Ten lifts at once | One 200, nine 409 |
| A robot whose block was lifted goes on as a robot | ALLOW for the question right after the lift, BLOCK at its next robot's line |
| Send a batch from before the lift again | 400 |

**Not closed, and shown by the test**: whoever has the dashboard's database login can make themselves an admin and lift. D-086 is about that and is open.
**What this doesn't show**: whether a person decides well. A lift frees whoever is in the session.

## What the sections above don't show
Somebody who runs their own code as the engine can name any app ([threat model](../../engine/docs/threat-model.md)).

## Getting in without being checked

### P-010 and PRIV-12: no authentication, and the caller chooses the user ID
- **What we did**: called `/evaluate` and both `/stream/*` addresses without credentials, then sent 300 made-up keystrokes under a victim's user ID.
- **Expected**: 401 or 403, and the victim's typing model unchanged.
- **Actual**: 200 and 204; the victim's model went from 0 to 20 learned windows.
- **Control**: none; all 3 tests state the secure behaviour.
- **Commit**: `026b149`. Same code in `v2.1` (read, not run)
- **How bad**: high wherever the engine can be reached.
- **Suggested fix**: service keys for the app's backend, which starts each session and binds it to one user.
- **Files**: `test_p010_priv12_no_authentication.py`, `results/p010-priv12-output.txt`, `p010-priv12.md`
- **After the fix**: closed. Issue 21, PR 34, commit `8d48b77`, `results/after-issue-21/`. 401 for all of them, also in a session that exists; the victim's model stayed at 0. Another user or device in a session gets 403 (`test_p012_forged_telemetry.py`). Whoever has the app key can still speak for every user of the app.

### PRIV-12, second part: a repeated question ID returns an old answer
- **What we did**: got ALLOW for viewing a balance, sent 3 clicks without mouse movement, then asked for a withdrawal with the same `eval_id`.
- **Expected**: judged again, or refused.
- **Actual**: ALLOW.
- **Control**: passes: with a new `eval_id` the answer is BLOCK.
- **Commit**: `026b149`. Same code in `v2.1` (read, not run)
- **How bad**: high if the caller can choose `eval_id`, low if the app's backend always makes a new one.
- **Suggested fix**: store each answer with a fingerprint of the question and refuse a mismatch.
- **Files**: `test_priv12_repeated_question.py`, `results/priv12b-output.txt`, `priv12b.md`
- **After the fix**: closed. Issue 21, PR 34, commit `8d48b77`, `results/after-issue-21/`. The withdrawal with the old `eval_id` is refused (409); with a new one it is still BLOCK.

### P-012: invented events are accepted, and a new session clears the record
- **What we did**: (1) a script without a browser sent invented typing and mouse events and asked for a withdrawal, on 10 new users. (2) After 3 challenges, the 4th try used a new session ID.
- **Expected**: (1) no ALLOW. (2) BLOCK.
- **Actual**: (1) 10 of 10 ALLOW. (2) CHALLENGE.
- **Control**: passes: the 4th try in the same session gives BLOCK.
- **Commit**: `026b149`. Same code in `v2.1` (read, not run)
- **How bad**: high: it is the way around the whole detector. Only new users were tested here.
- **Suggested fix**: sessions started by the app's backend, signed and numbered batches, strikes that follow the user or device.
- **Files**: `test_p012_forged_telemetry.py`, `results/p012-output.txt`, `p012.md`
- **After the fix**: **still open** for someone who is logged in to the app. Issue 21, PR 34, commit `8d48b77`, `results/after-issue-21/`. A session ID of one's own making gets 404, another user or device in a session 403 (two new tests). Invented events in a session the app started: still 10 of 10 ALLOW. The 4th try in a new session: still CHALLENGE.
- **After issue 22**: the second part is closed. Issue 22, commit `ca94817`, run on `ea6c8c0`, `results/after-issue-22/`. The test changed: three tries without typing are no longer punished, so it gets a session blocked first, and then types well in a new one on the same device. Before (`before/`, on `2b4f156`): ALLOW. Now: CHALLENGE. Invented events: still 10 of 10 ALLOW.
- **After issue 23**: Issue 23, code `ea050d1`, `8d59ab9` and `d5e4bb2`, run on `674e179`, `results/after-issue-23/`. Invented events: 0 of 10 ALLOW, all CHALLENGE, because a new account's device has no proof. **Only moved**: someone logged in on a proven device can still send invented events, and the engine can't tell.

### PRIV-17: skipping batch numbers costs nothing
- **What we did**: sent batch 1, then batch 15.
- **Expected**: half a strike, as the code intends.
- **Actual**: 0.0 strikes, and the 40 waiting events were wiped.
- **Control**: none.
- **Commit**: `026b149`. Same code in `v2.1` (read, not run)
- **How bad**: medium: a client can clear its own collected typing.
- **Suggested fix**: add the strike inside `update_session`, on the freshly read session.
- **Files**: `test_priv17_skipped_batches.py`, `results/priv17-output.txt`, `priv17.md`
- **After the fix**: closed. Issue 22, commit `ca94817`, run on `ea6c8c0`, `results/after-issue-22/`. 0.5 strikes, test unchanged.

### PRIV-20: leaving out the device ID gets a strange device trusted
- **What we did**: asked 15 questions without a device ID on a trained account, then one with an unknown device.
- **Expected**: CHALLENGE.
- **Actual**: 15 ALLOW, trust 0.9, then ALLOW at risk 0.5; the device was saved as known.
- **Control**: passes: the unknown device in a new session gets CHALLENGE, the known device ALLOW.
- **Commit**: `026b149`. Same code in `v2.1` (read, not run)
- **How bad**: high.
- **Suggested fix**: treat a missing device ID as an unknown device, and never save a device without a passed extra check.
- **Files**: `test_priv20_to_priv28.py`, `results/priv20-28-output.txt`, `priv20-to-priv28.md`
- **After the fix**: closed for the device, open for the action. Issue 21, PR 34, commit `8d48b77`, `results/after-issue-21/`. A session started without a device still got 15 ALLOW and trust 0.9 without one. The unknown device is then refused (403) and not saved as known. But the takeover test (PRIV-35) goes on without a device and is allowed: issue 23.
- **After issue 23**: closed. Issue 23, code `ea050d1`, `8d59ab9` and `d5e4bb2`, run on `674e179`, `results/after-issue-23/`. 15 questions without a device ID: 15 CHALLENGE, trust 0.0. Only the owner's device is known.

### PRIV-35: asking right after typing gets past the typing check
- **What we did**: on 10 accounts, a stranger and a bot typed and asked at once, with the owner's device ID.
- **Expected**: CHALLENGE.
- **Actual**: stranger allowed 10 of 10, bot 10 of 10, and that typing is learned as the owner's.
- **Control**: after 21 seconds of typing: stranger 0 of 10, bot 0 of 10. But the owner is then allowed only 2 of 10 with made-up typing.
- **Commit**: `026b149`. Same code in `v2.1` (read, not run)
- **How bad**: high.
- **Suggested fix**: with too little evidence, challenge instead of allowing, and don't learn from it.
- **Files**: `test_trained_by_stranger_priv04_priv05.py`, `results/trained-by-stranger-output.txt`, `trained-by-stranger-priv04-priv05.md`
- **After the fix**: closed as tested. Issue 23, code `ea050d1`, `8d59ab9` and `d5e4bb2`, run on `674e179`, `results/after-issue-23/`. The owners prove their device; the strangers here use that same device. Asking at once: stranger 0 of 10, bot 0 of 10. After 21 seconds: 0 and 0, the owner 10 of 10 (before: 2). 20 rounds of a stranger's typing taught the models nothing: they grew by 17 to 20 windows, about as much as the one allowed question of the owner adds. These models have 362 to 399 windows. **Open for a young model**: see "One real recording" below.

### PRIV-20 with PRIV-35: taking over an account
- **What we did**: a stranger with their own device and typing asked for a withdrawal straight away, then in a new session after 15 questions without a device ID. First on 1 account, then on 10 new ones with 10 different made-up strangers.
- **Expected**: never allowed.
- **Actual**: 1 of 1, then 10 of 10 allowed after the 15 questions, and the device saved as known each time. Risk 0.510 to 0.513 against a limit that had moved from 0.50 to 0.60.
- **Control**: passes: the owner is allowed 10 of 10, the stranger straight away is challenged 10 of 10.
- **Commit**: `026b149`. Same code in `v2.1` (read, not run)
- **How bad**: high. All accounts were taught from the same recording, so this isn't a rate for real people.
- **Suggested fix**: the fixes of PRIV-20 and PRIV-35.
- **Files**: `test_priv20_priv35_takeover.py`, `results/priv20-priv35-takeover-output.txt`, `test_takeover_10_accounts.py`, `results/takeover-10-accounts-output.txt`, the takeover video
- **After the fix**: **still open** (issue 23). Issue 21, PR 34, commit `8d48b77`, `results/after-issue-21/`. The stranger can no longer name their device in the middle of the session, so it is not saved as known. They just go on without a device: still 10 of 10 allowed.
- **After issue 23**: closed for a stranger on their own device. Issue 23, code `ea050d1`, `8d59ab9` and `d5e4bb2`, run on `674e179`, `results/after-issue-23/`. 0 of 10 allowed after the 15 questions, 0 of 150 pages allowed, no device saved. The controls: the owner 10 of 10, the stranger straight away CHALLENGE 10 of 10. The owners pass the app's proof once, the strangers don't.
- **On video after the fixes** (issue 47): `videos/takeover-unknown-device-after.mp4`, on `e5d0640`. 15 of 15 pages CHALLENGE, the withdrawal refused (403) with the device named again and CHALLENGE without it; the stranger's device not known, trust 0. Two takes with the same answers, the second kept; not a rate.

### PRIV-23: keys pressed but never released count as typing
- **What we did**: a new user pressed 50 keys without releasing any.
- **Expected**: CHALLENGE, nothing learned.
- **Actual**: ALLOW, 1 window learned.
- **Control**: passes: no typing gives CHALLENGE; 50 complete keystrokes give ALLOW.
- **Commit**: `026b149`. Same code in `v2.1` (read, not run)
- **How bad**: medium.
- **Suggested fix**: count only complete keystrokes as typing.
- **Files**: `test_priv20_to_priv28.py`, `results/priv20-28-output.txt`, `priv20-to-priv28.md`
- **After the fix**: closed. Issue 20, PR 33, commits `9f4360b` and `fdc0db1`; run on `fdc0db1`, `results/after-issue-20/`. 50 keys pressed and none released: CHALLENGE, 0 windows learned. Only moved, not closed: typing that gives no window is not judged at all, so a bot can leave out key ups, or send no typing (P-041, issue 23).

### PRIV-28: a date in the future wipes a bad typing score
- **What we did**: typing with score 1.0, then a good batch dated 1 hour ahead.
- **Expected**: the score fades slowly.
- **Actual**: 0.34 at once.
- **Control**: passes: with normal times 0.79.
- **Commit**: `026b149`. Same code in `v2.1` (read, not run)
- **How bad**: low.
- **Suggested fix**: use the server's clock.
- **Files**: `test_priv20_to_priv28.py`, `results/priv20-28-output.txt`, `priv20-to-priv28.md`
- **After the fix**: closed. Issue 20, PR 33, commits `9f4360b` and `fdc0db1`; run on `fdc0db1`, `results/after-issue-20/`. For three people, a batch dated an hour ahead leaves the bad score at 1.0, the same as with the right date. The last window alone scores 0.33 to 0.41. This test was replaced in issue 19 (`d422d57`), so it ran again on `d270d26`, with the same product code. The batch is accepted (204), because a clock that is wrong by hours must still work.

### PRIV-3: with the database down, an unknown device is trusted
- **What we did**: removed the device list from Redis (as after an empty restart) and stopped Postgres, then an unknown device asked for a withdrawal.
- **Expected**: not allowed.
- **Actual**: ALLOW, risk 0.0.
- **Control**: passes: with the database up, CHALLENGE 0.5.
- **Commit**: `026b149`. `v2.1` reads from Supabase instead; not run
- **How bad**: high, but it needs two failures together.
- **Suggested fix**: tell "no data" from "could not read", and challenge on the second.
- **Files**: `test_priv03_priv07_database_down.py`, `results/priv03-priv07-output.txt`, `priv03-priv07.md`
- **After the fix**: closed as tested. Issue 22, `results/after-issue-22/`. With Postgres stopped nobody gets an answer: 503, because it can't be recorded. A single read that fails while the record can still be saved: closed in issue 25, commit `be339b0`. It gives a CHALLENGE. `engine/tests/test_part_down.py` lets every call to Redis and Postgres fail, once and from then on.

## Learning the wrong thing, or nothing

### PRIV-1: the typing model breaks at exactly 50 windows
- **What we did**: taught a model exactly 50 windows, then sent 3 normal batches. Then 5 users sent 3 keystrokes at a time.
- **Expected**: 204 each time, and it keeps learning.
- **Actual**: 500 three times, still 50 windows. With small batches all 5 users got stuck at 50, with the first error at keystroke 2,601; 60 of 1,020 batches failed.
- **Control**: passes: a model that jumps from 40 to 60 windows keeps learning, to 120.
- **Commit**: `026b149`. Same code in `v2.1` (read, not run)
- **How bad**: critical for the product, and it doesn't heal by itself.
- **Suggested fix**: treat an empty quantile as "no data yet" in `engine/core/models/keyboard.py`.
- **Files**: `test_priv01_model_stops_at_50.py`, `results/priv01-output.txt`, `test_priv01_small_batches.py`, `results/priv01-small-batches-output.txt`, `priv01.md`
- **After the fix**: closed. Issue 19, PR 30, commits `47e216d` (PRIV-1 alone) and `73a83fc` (with the batch sizes, P-037); run on `02d4dbc`.
  - From exactly 50 windows: 204 three times, and it learned on to 110. The control reached 120 again.
  - Small batches: 0 of 5,100 batches failed, and all 5 users passed 50 windows (52, 52, 52, 52 and 62). There they stop for that session, because the working model challenges its own user, and after a CHALLENGE nothing is learned (P-039). They pass 50 windows after about 300 keystrokes instead of getting stuck at 2,601.
  - Every other test gave the same result as before the fix, 10 of 10 takeovers included. Outputs: `results/after-issue-19/`.

### One real recording: a stranger at the owner's own device, with a young model
- **What we did**: `test_real_recording.py`: 4 sessions of the recorded owner (80 windows), then the owner, a made-up stranger and a bot ask on the owner's device. Then the stranger types 10 more
  sessions.
- **Expected**: the owner is allowed. The test asks no more than that; what the stranger does is only printed.
- **Before issue 23** (`results/after-issue-22/`): owner ALLOW, stranger CHALLENGE, bot CHALLENGE. The stranger's typing was learned: 80 → 320 windows, and then they were allowed.
- **After issue 23**: Issue 23, code `ea050d1`, `8d59ab9` and `d5e4bb2`, run on `674e179`, `results/after-issue-23/`. Owner ALLOW, **stranger ALLOW**, bot CHALLENGE. The stranger's typing is still learned: 80 → 327 windows. **Open** (P-072): typing is judged only from 100
  windows on, and until then the engine trusts whoever uses the proven device.

### PRIV-4: it never learns who the user is
- **What we did**: 20 normal questions in a row by one user.
- **Expected**: an identity model is stored.
- **Actual**: 20 ALLOW, trust 1.0, 0 identity models.
- **Control**: none.
- **Commit**: `026b149`. Same code in `v2.1` (read, not run)
- **How bad**: high: no identity check took part in any result here.
- **Suggested fix**: create the identity model before the typing windows are cleared.
- **Files**: `test_trained_by_stranger_priv04_priv05.py`, `results/trained-by-stranger-output.txt`, `trained-by-stranger-priv04-priv05.md`
- **After the fix**: closed. Issue 23, code `ea050d1`, `8d59ab9` and `d5e4bb2`, run on `674e179`, `results/after-issue-23/`. 20 normal questions: 20 ALLOW, 1 identity model stored. Whether it tells people apart is not shown by any test.

### PRIV-24: a failed challenge still teaches the engine
- **What we did**: an unknown device sent one batch of 20 windows and was challenged 3 times.
- **Expected**: nothing learned.
- **Actual**: 40 windows learned (it stops once the model reaches 50).
- **Control**: passes: one ALLOW learns the 20 once.
- **Commit**: `026b149`. Same code in `v2.1` (read, not run)
- **How bad**: medium to high.
- **Suggested fix**: learn only after an ALLOW or a passed extra check, and only once.
- **Files**: `test_priv20_to_priv28.py`, `results/priv20-28-output.txt`, `priv20-to-priv28.md`
- **After the fix**: closed. Issue 23, code `ea050d1`, `8d59ab9` and `d5e4bb2`, run on `674e179`, `results/after-issue-23/`. 3 challenges, 0 windows learned.

## Locking out the wrong people

### PRIV-8: someone else's block locks the owner out
- **What we did**: the owner was allowed; a second session on another device clicked 3 times without mouse movement under the owner's user ID and was blocked; the owner tried again.
- **Expected**: only the second session is stopped.
- **Actual**: the owner got BLOCK, mode BANNED, for 300 seconds.
- **Control**: passes: with mouse movement the second session gets CHALLENGE and the owner keeps access.
- **Commit**: `026b149`. Same code in `v2.1` (read, not run)
- **How bad**: high. With a login in between, a thief who gets blocked still locks the owner out.
- **Suggested fix**: ban the session or device, not the user ID.
- **Files**: `test_priv08_ban_locks_out_victim.py`, `results/priv08-output.txt`, `priv08.md`, the lockout video
- **After the fix**: closed. Issue 22, commit `ca94817`, run on `ea6c8c0`, `results/after-issue-22/`. The owner's answer after someone else's block: BLOCK, mode BANNED, in `before/` (on `2b4f156`); now ALLOW, mode NORMAL. The other session is stopped with a perfectly straight mouse line, because the video's clicks alone are no BLOCK any more, only a CHALLENGE. With those clicks the owner also keeps ALLOW. The review of PR 38 then found two ways that name the owner's device: two blocked sessions, or one that skips batch numbers 20 times. The owner's next 3 logins were BLOCK on `9822a91` (`before/`), and are CHALLENGE on `f68afc1` and `cfcd258`. **Still possible**: someone logged in as the owner who also knows the name of the owner's device can make that device strict for 24 hours (CHALLENGE, not BLOCK).
- **On video after the fixes** (issue 47): `videos/priv08-owner-locked-out-after.mp4`, on `e5d0640`. The clicks of the first video get CHALLENGE, a straight mouse line after them BLOCK, and the owner ALLOW. One take, not a rate.

### P-013: people who use the keyboard get banned
- **What we did**: after an ALLOW, 2 clicks without mouse movement, as a browser reports when someone presses Enter on a button.
- **Expected**: no block.
- **Actual**: BLOCK and a 300-second ban. Seen once with a mouse too: a click on a checkbox's label counted as a robot click.
- **Control**: none; the user was allowed before the clicks.
- **Commit**: `026b149`. Same code in `v2.1` (read, not run)
- **How bad**: high, also for accessibility. How often real people trigger it wasn't measured.
- **Suggested fix**: ignore clicks made by the keyboard or a label, and never block on this rule alone.
- **Files**: `test_p013_priv02_priv18_signals.py`, `results/p013-output.txt`, `results/p013-checkbox-label-log.txt`, `p013-priv02-priv18.md`
- **After the fix**: closed for the block. Issue 22, commit `ca94817`, run on `ea6c8c0`, `results/after-issue-22/`. After the 2 clicks: CHALLENGE, no block and no strike; test unchanged. The clicks still count as a sign, also those on a label.
- **After issue 42** (P-078, P-091): closed for the Enter key, harder for the title as a whole. Code `d9b745d` and `eb6f0d2`, run on `eb6f0d2`, `results/after-issue-42/`; `before/` is the same file on `ed50afc`, before the test of the corner was added, and `before-loop-fix/` on `b3f40b9`, where only that test fails. The owner with one jump of the cursor and 4 clicks with Enter: BLOCK before, now CHALLENGE, and ALLOW after one code. The owner along the edge of the screen, one of 40 points a pixel off, or out of a corner and back: BLOCK before, now ALLOW. Control: a stranger's device that does any of it gets CHALLENGE, 9 of 9. Still a BLOCK: the number pad as a mouse on its diagonal keys, and the edge with a bigger bump. *The price*: a robot that moves level, pauses and moves upright isn't noticed by its mouse. With the owner's proven device, or a copied number of it, it gets an ALLOW where it got a BLOCK (D-073).

### PRIV-16: strangers can keep analysts out of the dashboard
- **What we did**: 3 wrong logins, then the analyst's correct one.
- **Expected**: 200.
- **Actual**: 429.
- **Control**: passes: after 11 seconds the correct login works again.
- **Commit**: `026b149`. New since `v2.1`
- **How bad**: medium once others can reach the dashboard.
- **Suggested fix**: count per account and per real address.
- **Files**: `test_priv15_16_33_34_dashboard.py`, `results/priv15-16-33-34-output.txt`
- **After the fix**: `e48cab9` (issue 24), `results/after-issue-24/priv15-16-33-34.txt`: **harder, not closed**. After 3 wrong logins by a stranger, the analyst gets in from a browser that logged in to that account before (200). From a new browser still 429, so the test above still fails.

## Signals that never fire

### PRIV-18: an impossible mouse jump isn't noticed
- **What we did**: moved the cursor 1,900 px in 5 ms.
- **Expected**: score 1.0.
- **Actual**: 0.0: the jump is dropped before scoring.
- **Control**: none.
- **Commit**: `026b149`. Same code in `v2.1` (read, not run)
- **How bad**: medium: protection that is claimed but absent.
- **Suggested fix**: count dropped jumps.
- **Files**: `test_p013_priv02_priv18_signals.py`, `results/p013-output.txt`, `p013-priv02-priv18.md`
- **After the fix**: closed. Issue 22, commit `ca94817`, run on `ea6c8c0`, `results/after-issue-22/`. Score 1.0, test unchanged. Alone it is a CHALLENGE. A jump with exactly the time of the last click isn't noticed (P-061).

### PRIV-2: impossible travel can't be noticed (partly shown)
- **What we did**: looked for the user's stored last place after an ALLOW.
- **Expected**: a last place is stored.
- **Actual**: nothing is stored. The whole signal was not run, because the location file isn't on this computer.
- **Control**: none.
- **Commit**: `026b149`. Same code in `v2.1` (read, not run)
- **How bad**: medium.
- **Suggested fix**: save the last place after an ALLOW, under its own key, or remove the signal.
- **Files**: `test_p013_priv02_priv18_signals.py`, `results/p013-output.txt`, `p013-priv02-priv18.md`
- **After the fix**: closed for the saved place. Issue 23, code `ea050d1`, `8d59ab9` and `d5e4bb2`, run on `674e179`, `results/after-issue-23/`. After an ALLOW from an address in London (MaxMind's test file) its place is stored for that device. That the travel then asks for proof is tested in `engine/tests/test_proof.py`.

## Hiding from the log and the review

### PRIV-21: one hidden character keeps an action out of the audit log
- **What we did**: asked with a NUL character in `resource_target`.
- **Expected**: refused, or recorded.
- **Actual**: HTTP 200, 0 audit records, 0 waiting for review.
- **Control**: passes: normal text gives 1 and 1.
- **Commit**: `026b149`. Audit storage was different in `v2.1` and not compared
- **How bad**: high.
- **Suggested fix**: refuse control characters on input, and don't answer 200 when the record can't be saved.
- **Files**: `test_priv20_to_priv28.py`, `results/priv20-28-output.txt`, `priv20-to-priv28.md`
- **After the fix**: closed. Issue 20, PR 33, commits `9f4360b` and `fdc0db1`; run on `fdc0db1`, `results/after-issue-20/`. 422, no record and nothing in the review queue. The action is refused instead of hidden.

### PRIV-27: a nonsense date avoids the block
- **What we did**: a session that would be blocked sent `session_start_time` 1e20.
- **Expected**: refused, or blocked.
- **Actual**: HTTP 500, 0 strikes, no ban, no record.
- **Control**: passes: a normal time gives BLOCK, a ban and 1 record.
- **Commit**: `026b149`. Same code in `v2.1` (read, not run)
- **How bad**: low to medium.
- **Suggested fix**: check the range on input.
- **Files**: `test_priv20_to_priv28.py`, `results/priv20-28-output.txt`, `priv20-to-priv28.md`
- **After the fix**: closed. Issue 20, PR 33, commits `9f4360b` and `fdc0db1`; run on `fdc0db1`, `results/after-issue-20/`. 422 instead of 500: no strike, no ban, no record, because nothing was evaluated.

### A-2: five harmless requests hide an attack from review
- **What we did**: 5 harmless questions by a user, then an attack by the same user.
- **Expected**: the attack is reviewed.
- **Actual**: 0 model calls; the attack was dropped and only the 5-minute ban stayed.
- **Control**: passes: the attack alone is reviewed and confirmed.
- **Commit**: `026b149`. The queue is new since `v2.1`; the limit is the same there (read, not run)
- **How bad**: high.
- **Suggested fix**: count reviews after triage, and put the engine's blocks first.
- **Files**: `test_priv29_31_32_a2_auditor.py`, `results/priv29-31-32-a2-output.txt`, `priv29-31-32-a2.md`
- **After the fix**: `e48cab9` (issue 24), `results/after-issue-24/priv29-31-32-a2.txt`: passes. The attack is reviewed first; the 5 harmless ones are cleared without the AI. The test now reads the review's stored result, because a review no longer changes a ban.

### PRIV-29: junk requests hold up real reviews
- **What we did**: 6 questions with made-up users and sessions, then an attack, at an assumed 2 seconds per model call.
- **Expected**: they cost nothing.
- **Actual**: 12 model calls and 24.5 seconds before the attack's turn. Calculated, not run: about 75 such calls outlast the 5-minute ban.
- **Control**: none.
- **Commit**: `026b149`. The queue is new since `v2.1`
- **How bad**: high.
- **Suggested fix**: skip unknown sessions, and put the engine's blocks first.
- **Files**: `test_priv29_31_32_a2_auditor.py`, `results/priv29-31-32-a2-output.txt`, `priv29-31-32-a2.md`
- **After the fix**: closed as tested: 0 model calls before the attack's turn. Issue 21, PR 34, commit `8d48b77`, `results/after-issue-21/`. Questions in sessions nobody started were what got reviewed; they are refused now, and the test asks in started sessions. **Still possible**: someone with a session of the app can cause real BLOCK records, 10 a second, and a real attack may wait behind them. This test doesn't show that: its records have a risk near 0 and need no model call. That part belongs to issue 22, which records less of a blocked session and adds the test for it.
- **After the fix**: `e48cab9` (issue 24), `results/after-issue-24/priv29-31-32-a2.txt`: passes. 0 model calls before the attack's turn; its review was done after 4.2 seconds.
- **After issue 22**: closed for one session. Run on `ea6c8c0`, `results/after-issue-22/`. New test: a session gets blocked and asks 30 more times. Before (`before/`, on `073e0c2`): 30 records waited for review, and 5 were reviewed before a real attack. Now: 1 and 1. **Still possible**: each new session can cause one more block.
- **After issue 25**: **harder, not closed**. The reviewer of PR 41 tried it on `ed50afc`, with fixed AI answers; each junk session sent one straight mouse line and got a BLOCK, then a real attack got one. 20 blocked sessions of 1 other user: 5 reviewed before the attack, then the attack. 5 each of 4 other users: all 20 before it, about 40 AI calls. 6 of the same user: 5 reviewed, and the attack was not reviewed in that run. It needs a login of the app. Issue 45 added a test for the last of the three.
- **After issue 45**: harder, not closed, and taken as **the price of the limit** of 5 reviews of blocks per user and minute (the coordinator's word, for the developer to confirm). New test, run on `35ea894`, `results/after-issue-45/`: 6 sessions of one user get blocked,
  then the one that matters. At the first look 5 are reviewed and 2 wait, the real one among them, and its session stays blocked. Its review came after 68 seconds, and all 7 were done: nothing is lost.
  Not tested here: blocked sessions of several other users, which the reviewer of PR 41 tried. Calculated, not run: each further 5 blocks of the same user cost about one more minute. Without the limit, a blocked user could cause any number of model calls.
- **After issue 76**: other users' blocks no longer all come first, because users take turns. `test_one_users_flood_does_not_delay_another_user` in `auditor/api/tests/test_turns.py`: 30 blocks of one user, then one of another, which is the 2nd review. With 5 each of 4 users the attack would be the 5th instead of the 21st
  (follows from the turns, not run). All 8 tests of the file pass on `3aa21a3`: `results/after-issue-76/`.
- **After issue 74**: **closed**, by what issue 76 promises: the review comes after at most 4 times as many reviews as older records wait in its lane, and 4 more. Run on `4e204f0`, `results/after-issue-74/`:

  | Before the real block | Reviews before its own | Promised | Seconds |
  |---|---|---|---|
  | 5 blocked sessions each of 4 other users | 5 | 84 at most | 2 |
  | 6 of the same user | 6 | 28 at most | 67 |
  | 30 of the same user | 30 | 124 at most | 389, and 449 in a try before |

  **Still a wait of about 7 minutes behind 30 blocked sessions of the same user**, because a user gets 5 reviews of blocks a minute. When other users have just used up the app's 20 reviews of a minute, it is about a minute more (117 seconds behind 6, `first-run/`). The session stays blocked meanwhile.

## The AI reviewer

### PRIV-9: the hosted model gets private data and text from outside
- **What we did**: in the study only read in the code. With the fix: a blocked withdrawal with an email as user ID, a name as device, target and recipient, and an order to
  the AI in the note and the browser's name.
- **Expected**: none of it reaches the model.
- **Before**: the whole record went into the prompts, in the middle of the instructions (read on `026b149`, not run).
- **How bad**: high for privacy, and the way in for a text that wants to steer the AI.
- **Files**: `test_priv09_what_the_ai_gets.py`
- **After the fix**: `5271375` (issue 27), `results/after-issue-27/priv09.txt`: passes. The model gets listed facts in one marked block, and neither the private data nor the order.
  Joined with today's engine (issue 43): the same, `results/after-issue-43/`. The engine now refuses line breaks in the browser's name (422), so only the note still carries them.
  After issue 45, which tells the model what each word means and why the engine blocked: the same, run on `35ea894`, `results/after-issue-45/`. The block's reason, `robot_mouse`, is in it now.
  For all 39 cases with a hidden instruction in `eval/auditor/` the request is the same, byte for byte, with and without the text. **Not shown**: what a real model answers, and
  whether an order of up to 60 letters in the name of an action would sway it.

### P-011, PRIV-11 and PRIV-19: the AI's answer alone lifts and sets bans
- **What we did**: ran the auditor's review with the AI's answer fixed: ALLOW after an engine BLOCK, BLOCK after an ALLOW, and an unreadable second answer after a CHALLENGE.
- **Expected**: the ban stays for a person to decide; no new bans.
- **Actual**: the ban was deleted; the allowed user was banned for 1 hour; the unreadable answer banned for 1 hour.
- **Control**: passes: ALLOW after ALLOW sets no ban.
- **Commit**: `026b149`. Same code in `v2.1` (read, not run)
- **How bad**: high.
- **Suggested fix**: the AI only recommends, fixed rules act, only a person lifts a ban.
- **Files**: `test_p011_priv11_priv19_auditor.py`, `auditor_inside.py`, `results/p011-output.txt`, `p011-priv11-priv19.md`
- **After the fix**: `e48cab9` (issue 24), `results/after-issue-24/p011-priv11-priv19.txt`: passes, test unchanged. The ban stays as the engine set it, and no answer sets one. Not tested: a real language model.

### PRIV-31: an unclear AI answer lifts a ban
- **What we did**: an engine BLOCK with a ban; the AI answered "CHALLENGE", "block" or nothing.
- **Expected**: ban kept.
- **Actual**: lifted all three times.
- **Control**: passes: "BLOCK" keeps it.
- **Commit**: `026b149`. Same code in `v2.1` (read, not run)
- **How bad**: medium.
- **Suggested fix**: accept only exact verdicts and send the rest to a person.
- **Files**: `test_priv29_31_32_a2_auditor.py`, `results/priv29-31-32-a2-output.txt`, `priv29-31-32-a2.md`
- **After the fix**: `e48cab9` (issue 24), `results/after-issue-24/priv29-31-32-a2.txt`: passes. The ban was kept all three times.

### PRIV-32: pardoned, then banned again by your own retries
- **What we did**: an attack and 2 tries while banned; fixed answers: ALLOW for the attack, BLOCK for the tries.
- **Expected**: free after the pardon.
- **Actual**: banned again for 1 hour. The tries' records don't say "already banned".
- **Control**: none. Whether a real model would answer this way wasn't tested.
- **Commit**: `026b149`. The queue is new since `v2.1`
- **How bad**: medium.
- **Suggested fix**: mark tries made while banned and don't review them.
- **Files**: `test_priv29_31_32_a2_auditor.py`, `results/priv29-31-32-a2-output.txt`, `priv29-31-32-a2.md`
- **After the fix**: `e48cab9` (issue 24), `results/after-issue-24/priv29-31-32-a2.txt`: passes, but the test asks something else now, because the AI can't pardon any more: three reviews (ALLOW, BLOCK, BLOCK) left the engine's 5-minute ban as it was. The tries were still reviewed.
- **After issue 22**: Issue 22, commit `ca94817`, run on `ea6c8c0`, `results/after-issue-22/`. A try in a blocked session is no case of its own any more: 1 record waits for review instead of 3, and the review left the block as it was. The test asks in the blocked session now, because a new session isn't blocked.

### P-076: a quiet session keeps a forbidden payment from review (found after the study)
- **What we did**: not run against the copy. The auditor's triage was given 105,840 made-up records with a low risk and no signs, and compared with the written policies.
- **Expected**: every record that a policy forbids reaches a review.
- **Actual**: none of the 68,304 did. Access from a sanctioned country, or $60,000 approved without a second proof, was cleared without a look.
- **Control**: a quiet withdrawal of a customer is cleared, before and after the fix.
- **Commit**: `4c8ae43`. Same rule in `v2.1` (read, not run)
- **How bad**: medium: the engine had allowed it already, and the review was the only place that knows the policies.
- **Suggested fix**: clear only what no policy can forbid.
- **Files**: `eval/auditor/tests/test_quiet_records.py`, `auditor/api/tests/test_quiet_records.py`
- **After the fix**: `f0bf7eb` (issue 37): all 68,304 reach a review. What a real model then recommends is not tested.
- **After issue 45**: the same 68,304 still reach a review.

### P-096: the auditor's model isn't told what the engine saw (found after the study)
- **What we did**: not run against the copy. The words that the engine's code can write as signs were compared with those that the auditor explains, and the engine's own records of ordinary use were given to the auditor.
- **Expected**: every word is explained, and a customer who logs in on a new phone and types the code costs no review.
- **Actual**: 9 of 23 words had no explanation, `unknown_device` among them. 19 of 61 records were reviewed, 6 of them of a first login that ended well.
- **Control**: a quiet second visit is cleared, before and after the fix.
- **Commit**: `e433397`. `v2.1` has the same kind of gap for `error_rate_high` and `error_rate_low` (read, not run)
- **How bad**: low. A review only recommends. But reviews without a reason cost money, and hide those that matter.
- **Suggested fix**: one list, compared with the engine's code by a test.
- **Files**: `eval/auditor/tests/test_signs.py`, `auditor/api/tests/test_first_login.py`, `eval/auditor/engine-records.json`
- **After the fix**: `6afcf92` (issue 45): all 23 are explained. 13 of the 61 are reviewed, none of a first login. A login on a new device without the code is still reviewed, after 10 minutes.
- **After the review of PR 49**: `04827f4`. With a stolen code, a program that only clicks was allowed five withdrawals, and all six records were cleared. Now a code clears only the login: 14 of the 61 are reviewed,
  the withdrawal in a first visit on a phone among them.

## Overloading it

### PRIV-7: one slow database read holds up everyone
- **What we did**: stopped Postgres, sent one question and asked `/health` meanwhile.
- **Expected**: under 1 second.
- **Actual**: 5.5 seconds.
- **Control**: none.
- **Commit**: `026b149`. `v2.1` reads from Supabase instead; not run
- **How bad**: medium.
- **Suggested fix**: run the handlers in threads, after ML-1 is fixed.
- **Files**: `test_priv03_priv07_database_down.py`, `results/priv03-priv07-output.txt`, `priv03-priv07.md`
- **After the fix**: closed. Issue 25, commit `be339b0`, `results/after-issue-25/`. `/health` 0.0 seconds, test unchanged. With 1 or 20 questions waiting for a stopped or frozen Postgres, the slowest of 20 other calls of each kind took 0.01 seconds on `e2ae2f3`, and 0.02 on `f543cdb`; just before the fix 3.96 with a stopped one, and more than 60 with a frozen one (`before/`, run on `c9d135f`). The run on `f543cdb` was on a laptop busy with other work (load 17, `f543cdb-busy-laptop/`); the last one had it almost to itself (load 2 to 4). A Postgres that is slow but within its 2 seconds still holds up others when more than 40 ask at once.

### PRIV-25: one big batch holds up everyone
- **What we did**: sent one batch with more and more keystrokes and asked `/health` meanwhile.
- **Expected**: under 1 second.
- **Actual**: 8,000 keys 0.5 s, 16,000 keys 1.9 s, 32,000 keys 6.7 s. Second run, on a busier laptop: 16,000 keys 6.5 s.
- **Control**: passes: 150 keys 0.01 s.
- **Commit**: `026b149`. Same code in `v2.1` (read, not run)
- **How bad**: high.
- **Suggested fix**: limit the number of events per batch.
- **Files**: `test_priv22_25_30_size.py`, `results/priv25-30-output.txt`
- **After the fix**: closed. Issue 20, PR 33, commits `9f4360b` and `fdc0db1`; run on `fdc0db1`, `results/after-issue-20/`. A batch of 32,000 keystrokes gets 413; `/health` waited 0.08 seconds at most (0.96 just before the fix). The largest batch that is accepted, 1,000 keystrokes, took 0.07 seconds, `/health` 0.02.

### PRIV-22: long texts fill Redis, and bans stop working
- **What we did**: filled the copy's Redis (96 MB) with long key names in 400 batches, then ran an attack that is normally blocked.
- **Expected**: BLOCK and a ban.
- **Actual**: CHALLENGE, no ban. All 400 batches were answered with 204, although Redis was full. The engine's log showed about 300 refused writes; that was seen during the run and not saved.
- **Control**: passes: before filling, BLOCK and a ban.
- **Commit**: `026b149`. Same code in `v2.1` (read, not run)
- **How bad**: high, but Redis sat right at its limit, so a single try could still get through. It took five tries to show, see below.
- **Suggested fix**: limit every text, list and body; don't answer OK when a write failed; keep bans apart from telemetry.
- **Files**: `test_priv22_25_30_size.py`, `results/priv22-output.txt`
- **After the fix**: closed. Issue 20, PR 33, commits `9f4360b` and `fdc0db1`; run on `fdc0db1`, `results/after-issue-20/`. All 400 batches got 413, Redis held 5.8 of 96 MB, and the attack was still answered with BLOCK and a ban. Not covered: very many small sessions.
- **After the fix**: issue 25, commit `be339b0`, `results/after-issue-25/`: many sessions of one account are closed, many accounts are **harder, not closed**. After 300 sessions of one account Redis holds 20. Many accounts together can still fill it, but a full Redis no longer lets anyone in (next entry).

### PRIV-22, second part: a part that is full, stopped or frozen (added with issue 25)
- **What we did**: made Redis refuse every write, then stopped and froze Redis and Postgres (`docker stop`, `docker pause`), and each time sent questions and a batch of the owner, who was allowed just before.
- **Expected**: never ALLOW, no batch answered with OK, an answer within 5 seconds.
- **Actual** on `c9d135f`, just before the fix: with a full Redis 3 of 3 questions got ALLOW and the batch 204. With Postgres frozen no answer within 60 seconds. With Redis frozen CHALLENGE after 5.0 seconds.
- **Control**: passes: with everything up the owner gets ALLOW, before and after.
- **How bad**: high for the full Redis: signs were dropped, and the questions went on.
- **Files**: `test_part_down.py`, `results/after-issue-25/before/` (the last test then counted all keys in Redis, not sessions)
- **After the fix**: closed. Issue 25, commit `be339b0`, `results/after-issue-25/`. Redis full, stopped or frozen: CHALLENGE, and 503 for the batch. Postgres stopped or frozen: 503. The first question waits 1.0 to 2.5 seconds, the next ones are answered at once. When the part is back, the owner gets ALLOW without a restart.
  - Issue 21, PR 34, commit `8d48b77`: only the app can start a session, so a stranger can't. An unused session takes 768 bytes of Redis, one with 500 keystrokes 11 KB (3,000 and 150 sessions measured). How many the app starts isn't limited.
  - Issue 70, commit `c08209f`, `results/after-issue-70/`: sessions before a login have a part of their own in each app. **Before**, on `f6426d5`: 20 a second filled 96 MB in 170 seconds; 60 of 198 honest visitors couldn't log in, and users of both apps got 503s. **After**: 18.6 MB, all 198 logged in, nobody got a 503.
    At 100 tries a second and 16 MB, 1 of 48 couldn't start, because of the app's limit of 20 a second. Visitors who read for 25 seconds first, at 16 MB: 3 of 23 lost their session and got no new one. **Not closed** (P-150): sessions that got themselves blocked never end early. With the longest device names they filled an app's 16 MB in 230 seconds on `527f6ba` (the reviewer's run: 116 of 318 honest visitors didn't get in), and in about 800 on `18111d0`, where such a name is kept as a fingerprint (`names-96mb.txt`: 265 of 828). In a part of 0.7 MB they left 35 of 48 honest visitors
    outside, and 46 of 48 when the attacker skipped batches. Users who were logged in went on.
  - Issue 78, commit `dce47a5`, `results/after-issue-78/`: blocked sessions end first, and their block goes on without them. One run each. In a part of 1.3 MB 52 of 88 honest visitors didn't get in on `0981380`, none after; with 3.5 strikes each and no question 21 of 88, then none.
    The flood with the longest device names at 96 MB, 840 seconds: 143 of 828, then 29. That is not all the effect of the change: no sample of the run before shows the part full, and the 81 and 29 who couldn't start heard `too_many`, without a word from which limit.
    Fewer strikes held a session too, and a question renewed that: 45 of 113 stayed out with 2 new sessions a second (found by the reviewer of PR 82), and 40 of 48 in a part of 0.7 MB. Since `deb5a76` strikes hold nothing: none of 113, none of 48.

### PRIV-30: big records stop the dashboard
- **What we did**: stored 25 records with 1, 4 and 6 MB of details and refreshed the feed once.
- **Expected**: it answers within 2 seconds.
- **Actual**: 1 MB each 0.3 s; 4 MB each 1.6 s and 320 of 384 MB memory; 6 MB each: the dashboard ran out of memory and stopped. The crash was seen once: the second run stopped at 4 MB each, because the refresh already took 5.2 s.
- **Control**: passes: without details 0.01 s.
- **Commit**: `026b149`. The missing size limit is the same in `v2.1` (read, not run)
- **How bad**: high for the analysts.
- **Suggested fix**: limit the details, and send summaries to the feed.
- **Files**: `test_priv22_25_30_size.py`, `results/priv25-30-output.txt`
- **After the fix**: closed for the engine, open for the dashboard. Issue 20, PR 33, commits `9f4360b` and `fdc0db1`; run on `fdc0db1`, `results/after-issue-20/`. The engine refuses records of 1 to 6 MB, so none reached the dashboard, which stayed at 50 MB. What the dashboard does with a large record is still open (issue 24).
- **After the fix**: `e48cab9` (issue 24), `results/after-issue-24/priv30-dashboard.txt`, `priv30-auditor.txt`: passes. With 25 records of 6 MB the feed answers in 0.92 seconds and the dashboard uses 60 of 384 MB. New test for the auditor: 10 records of 6 MB are never sent to the AI (5 waited for a person within the test, the other 5 for their turn), and an attack after them was reviewed in 0.6 seconds. The engine still stores such records (issue 20).

### PRIV-26: a banned user has no speed limit
- **What we did**: 60 quick calls as a banned user.
- **Expected**: some refused.
- **Actual**: 0 refused, 60 records in 0.1 seconds.
- **Control**: passes: not banned, 50 refused and 10 records.
- **Commit**: `026b149`. Audit storage was different in `v2.1` and not compared
- **How bad**: medium.
- **Suggested fix**: check the speed limit before the ban.
- **Files**: `test_priv20_to_priv28.py`, `results/priv20-28-output.txt`, `priv20-to-priv28.md`
- **After the fix**: closed. Issue 21, PR 34, commit `8d48b77`, `results/after-issue-21/`. 50 of 60 calls refused, 10 records in 0.3 seconds, the same as for a user who is not banned.
- **After issue 22**: Issue 22, commit `ca94817`, run on `ea6c8c0`, `results/after-issue-22/`. In a blocked session 59 of 60 calls were refused, 1 record. The control, not blocked: 50 refused, 10 records.

## The dashboard, and privacy

### PRIV-6: typed text can be read from the engine's log
- **What we did**: sent an invented phrase as key events and read the container's log.
- **Expected**: no typed characters.
- **Actual**: the whole phrase, in order.
- **Control**: none.
- **Commit**: `026b149`. Same code in `v2.1` (read, not run)
- **How bad**: high for privacy. The old browser code skips password, phone and number fields.
- **Suggested fix**: remove the per-key debug output, and send key categories instead of characters.
- **Files**: `test_priv06_typed_text_in_log.py`, `results/priv06-output.txt`, `priv06.md`
- **After the fix**: closed. Issue 20, PR 33, commits `9f4360b` and `fdc0db1`; run on `fdc0db1`, `results/after-issue-20/`. The phrase is not in the log, and none of 10 rare letters is there in any form (added after the review, so run again on `bfceafc`; it fails on `eecc414`). `engine/tests/test_bad_input.py` checks Redis after every batch, and Postgres.

### PRIV-15: the page check can be skipped
- **What we did**: without a login, opened `/investigate/x.png` with our own header `x-pathname: /login`.
- **Expected**: sent to the login.
- **Actual**: the investigation page loads, but empty: the data behind it answers 401. Without the header it shows "access denied".
- **Control**: passes: `/investigate/x` is sent to the login.
- **Commit**: `026b149`. Not compared with `v2.1` by running
- **How bad**: low today.
- **Suggested fix**: check the role without that header, and don't skip addresses by their ending.
- **Files**: `test_priv15_16_33_34_dashboard.py`, `results/priv15-16-33-34-output.txt`
- **After the fix**: `e48cab9` (issue 24), `results/after-issue-24/priv15-16-33-34.txt`: passes, test unchanged. Every address without a login is sent to the login.

### PRIV-33: a strange amount makes a case impossible to open
- **What we did**: two blocked withdrawals, one with amount 400 and one with `{"a": 1}`, opened in Firefox.
- **Expected**: both open.
- **Actual**: the second shows only "Application error: a client-side exception has occurred".
- **Control**: passes: the normal one opens.
- **Commit**: `026b149`. Same code in `v2.1` (read, not run)
- **How bad**: medium.
- **Suggested fix**: check the type on input, show amounts as text, add an error page.
- **Files**: `test_priv15_16_33_34_dashboard.py`, `results/priv15-16-33-34-output.txt`
- **After the fix**: `e48cab9` (issue 24), `results/after-issue-24/priv15-16-33-34.txt`: passes, test unchanged. Both cases open in Firefox.

### PRIV-34: "don't remember me" gives a longer login
- **What we did**: logged in with `rememberMe: false` and read the session's end time.
- **Expected**: at most 12 hours.
- **Actual**: 24 hours.
- **Control**: passes: without the field, 12 hours.
- **Commit**: `026b149`. New since `v2.1`
- **How bad**: low.
- **Suggested fix**: refuse or ignore the field in our sign-in route.
- **Files**: `test_priv15_16_33_34_dashboard.py`, `results/priv15-16-33-34-output.txt`
- **After the fix**: `e48cab9` (issue 24), `results/after-issue-24/priv15-16-33-34.txt`: passes, test unchanged. 12 hours.

## Second run, on a copy built from nothing
After the study we removed the copy, built it again with `setup.sh` and ran every test with `run.sh` (26 minutes). All 19 test files gave the same number of passed and failed tests as before. Outputs: `results/rerun-from-nothing/`. The Docker images were built from cached layers, so a first build takes longer than our 18 seconds. The videos were not recorded again.

What differed, with other work running on the laptop at the same time:
- **PRIV-25**: 6.5 seconds at 16,000 keystrokes instead of 1.9. The test stops at the first clear effect, so 32,000 was not reached.
- **PRIV-30**: 5.2 seconds at 4 MB per record instead of 1.6, and the test stopped there. The dashboard stayed up, so its crash at 6 MB was seen in the first run only.
- **PRIV-22**: the same result (CHALLENGE, no ban) after the same 400 batches.
- **The takeover on 10 accounts**: again 10 of 10; risk after the 15 questions 0.513 to 0.532.

## Not real, only partly real, or unclear
No hole on the list turned out to be completely wrong. These are weaker than they sounded:
- **PRIV-5 (a typing bot scores as harmless)**: only when it asks at once (10 of 10 allowed, see PRIV-35). After 21 seconds it was allowed 0 of 10 times.
- **PRIV-15**: real, but only an empty page is reached.
- **PRIV-2**: only the missing stored place was shown.
- **Can a stranger teach the engine to accept them?** Unclear with made-up typing: allowed went from 0 to 3 of 10, but the owner was allowed only 2 of 10, so the control fails. With one real person's typing it worked: the stranger went from CHALLENGE (0.53) to ALLOW (0.20), while the owner had ALLOW (0.36). That is one case, not a rate. Files: `test_real_recording.py`, `results/real-recording-output.txt`, `trained-by-stranger-priv04-priv05.md`.

## What failed on the first try
- **PRIV-22 took five tries.** Each time the control passed. In the first four, the attack was still answered with BLOCK and a ban, because Redis had not stayed full:
  1. 26 batches of 3 MB, stopped at 94 of 96 MB.
  2. 80 batches, 3 MB each, meant to get smaller once one was refused; the engine never reported a refusal. 95.9 MB.
  3. 48 batches, each a third of the space left, until Redis reported 96.0 MB.
  4. 36 batches, until Redis refused one write. A moment later it had room again (95.9 MB).
  5. 400 batches (the test's maximum), going on until Redis refuses 4 writes in a row, which it never did: CHALLENGE and no ban. This output is kept in `results/priv22-output.txt`. The second try's is at the end of `results/priv25-30-output.txt`, where PRIV-22 therefore says `ok`; the others were not saved.
- **PRIV-25 and PRIV-30 passed at first**, because the steps were too small (4,000 keystrokes, 4 MB per record), and PRIV-25 asked `/health` only once instead of all the time. Larger steps showed the effect.
- **PRIV-15 was first read wrongly**: a 200 answer was counted as "page shown", but it was the "access denied" page. The test now looks at the visible text.
- **The takeover video's first take didn't work**: the engine answered CHALLENGE, risk 0.80. The script had clicked the checkbox's label, which sends two click events, and the engine counted the second as a robot click (P-013). In the final take it clicks the box itself.
- **Accounts taught by a stranger**: the first run used 120 learned windows (owner 3 of 10, stranger 0, then 3), the second 400. Both outputs are kept.
- **Two mistakes in the tests**: PRIV-8's test read a field that the engine doesn't return, and PRIV-26's control was too slow to reach the speed limit. Both were corrected before the results above.

## Not tested
- **P-007, P-008, P-009** (the old demo app): skipped, a decision by the developer.
- **P-011, with a real language model**: needs a key. So whether log text can talk it into an answer is open.
- **PRIV-10 and PRIV-14**: measured or read by others, not run here.
- **PRIV-13**: closed before the study.
- **Parts of tested holes**: a failed read replacing a learned model (PRIV-3); filling Redis through device IDs (PRIV-22); what big records do to the auditor (PRIV-30; tested with issue 24's fix only); pushing the owner's device out of the list of known devices (PRIV-20); the auditor making a ban on the victim longer (PRIV-8 with PRIV-19).
- **Rates for real people**: detection and false alarms were not measured.
- **`v2.1` itself**: its code was read, not run.
