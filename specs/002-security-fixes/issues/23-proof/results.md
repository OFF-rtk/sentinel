# Results: who gets in, before and after

**Before**: issue 22's code (`7d245cd`). **After**: `ea050d1`; what the review of PR 40 changed is measured on its own commit, named there. Measured on 2026-12-28 on one laptop.
A = ALLOW, C = CHALLENGE, B = BLOCK, one letter per question.

**One recording of one person, made in one sitting.** Everybody else is made up. These are examples, no rates, and say nothing about people in general; M3 measures.

## (a) The owner, over the whole recording
Three visits with the same 1,518 key events (about 759 keystrokes), on a device **proven before the first key**, with `engine/tests/replay/batch_sizes.py`.

| Events per batch / question every | Before | Windows learned | After | Windows learned |
|---|---|---|---|---|
| 6 / 128 | `AAAAACCCCCCC` three times | 55, 110, 165 | **36 of 36 ALLOW** | 142, 276, 410 |
| 64 / 128 | `AAAAAAACCCCC` `AAAAAACCCCCC` `AAAAAAACCCCC` | 80, 147, 227 | **36 of 36 ALLOW** | 142, 276, 410 |
| 512 / 512 | `AAA` `ACC` `ACA` | 60, 80, 100 | **9 of 9 ALLOW** | 60, 120, 169 |

**In the order of the guide** (type, get asked, prove, go on) the same recording gives other numbers, because a proof drops what was typed before and so moves every window:

| Who measured | How | Questions with a strange-typing CHALLENGE |
|---|---|---|
| Reviewer of PR 40, `ba1aec7` | their own replay, 6 visits, 72 questions | **2 of 72**, in visits 3 and 6 |
| Agent, `087ff52` | `tests/replay/visits.py owner 64 128`, 6 visits, 72 questions | 0 of 72. Only the first question asks, for the new device |

So "36 of 36" is not what every owner gets. We did not look for the cut that explains the difference: with a run of 16 of 20, a few windows more or less decide.

The margin is thin: the owner's longest run of strange windows is 16 of the 20 that are needed (`engine/tests/replay/strange_runs.py`).

**How 20 was chosen, and what the recording had to do with it.** The reason for a run: an owner's window is at 0.75 or more one time in four by definition, so one says
nothing. Windows overlap (50 keys each, a new one every 5), so 20 in a row are 145 keys, or only about 3 windows' worth of separate typing; a shorter run happens
easily by chance. 20 is also the most windows a session keeps. But the choice wasn't blind: runs of 10 and 20 were compared on this same recording (`research.md`), and 10
asked the owner in 5% of questions, 20 in none. It was not tuned further, for example to 17, and no other person has tested it. So "36 of 36" is partly the
number's own making. M3 measures it on people it has not seen.

In the fixed sessions of `engine/tests/test_same_decisions.py`, before → after:

| Session | Before | After |
|---|---|---|
| The recorded person, visit 1, 2, 3 | `AAAAAACCCCCC` `CCCCCCCCCCCC` `ACCCCCCCCCCC` | `AAAAAAAAAAAA` `CCCAAAAAAAAA` `AAAAAAAAAAAA` |
| "owner" | `AACCCCCCCCCC` | `AAAAACCCCCAA` |

Two gaps are left there: visit 2 has a mouse recording cut into pieces, which looks like a jump; in "owner" 20 strange windows really came in a row.
One proof answers each of them for 5 minutes; the fixed sessions send none.

## (b) Someone else on the owner's account

| Who, where | Before | After |
|---|---|---|
| 10 made-up strangers, own device, the takeover (`attacks/security/test_takeover_10_accounts.py`) | 10 of 10 ALLOW | **0 of 10** |
| Another typist, own device or none | ALLOW after enough questions | never ALLOW without a proof |
| Bot at the owner's own device, 64 events per batch | `AAAAAAAAA`, 99 windows learned | `AACCCCCCC`, 0 learned |
| Bot at the owner's own device, 6 events per batch | `AACCCCCCC`, 15 learned | `AACCCCCCC`, 0 learned |
| Bot at the owner's own device, 512 events per batch | `AACCCCCCC`, 15 learned | `AACCCCCCC`, 0 learned |
| "takeover-bot" (`v2.1`: `AAAAACCCC`) | `AAACCCCCC` | `AACCCCCCC` |
| Slow typist, owner's device | `CCCCC` | `AACCC` |
| Steady typist, owner's device | `CCCCC` | `AACCC` |
| Typist close to people in general, owner's device | `CCCCC` | **`AAAAA`, worse** |

## (c) New accounts

| Who | `v2.1` | Before | After |
|---|---|---|---|
| 8 bots, each on a new account | `CACACACB` | `CAAAAAAA`, device saved | `CCCCCCCC`, device not saved, nothing learned |
| An honest new user | C, then ALLOW with new typing | the same | C, one proof, then ALLOW; later sessions on this device need none |

## (d) Without a keyboard

| Who | Before | After |
|---|---|---|
| Password manager (mouse only), known device | ALLOW | ALLOW, earns no trust |
| Mouse recording only, with cut-off movements (20 questions) | `C` × 20 | `A` × 20 |
| Touch: clicks without movement | C each time | one proof per session, then ALLOW |
| Every 4th key up left out, with mouse moves (P-041) | `AAAAAA` | C, one proof per session |
| No event at all, known device | C | C, one proof per session |

## What got worse, or stays open
- **At the owner's own device, a stranger can teach a model of fewer than 100 windows** (P-072): in `attacks/security/test_real_recording.py` it went from 80 to 327 windows, before from 80 to 320. The stranger's
  first question there was CHALLENGE and is ALLOW now. From any other device nothing is learned.
- **Someone at the owner's own device who types like people in general is allowed**, and learned. Before, the typing model stopped them, and the owner too.
- **A bot there gets 2 ALLOWs per session** before 145 keys came, and is never stopped when it logs in again before that (next section). On a model of fewer than 100 windows, typing isn't
  judged at all. After the update that is every user for about 550 keys, because old models are set aside (P-073).
- **A typing bot on an unknown device is never blocked** any more. It gets CHALLENGE for ever (P-075).
- **"Others noticed"**: 16 of 16 made-up typists against a model that learned the whole recording is the best case. Over 20 models it was 60% (`research.md`).
- **Every user proves once per device**: also the first device, and also devices that were known before this version.
- **A touch user proves once in every session.**
- **A far-away stranger with a copied device number who clicks without movement** gets CHALLENGE; for a while it was BLOCK (P-077).

## Who can be blocked without doing anything wrong (P-077, P-078)
Every reason for a BLOCK, and whether an honest person can cause it without typing. `visits.py honest` on `d5e4bb2`, made-up events, a known device.

| Reason | Honest cause | Result |
|---|---|---|
| Clicks without movement | touch, Enter on a button | alone CHALLENGE, one proof per login |
| Jump of the cursor | a page that hung, a remote desktop, Windows moving the cursor to a button | alone CHALLENGE, one proof |
| **Both in one login** | someone who uses Enter or taps, and has one jump | **2 clicks and 1 jump: BLOCK** |
| Impossible travel, alone or with any of these | mobile data, a VPN, a flight | CHALLENGE since `d5e4bb2`; with taps it was 7 of 7 BLOCK (reviewer, `81fe86b`) |
| **A perfectly straight line** | the cursor pushed along the edge of the screen | **350 px or more: 15 of 15 BLOCK**; 250 px: 0 of 5; with a wobble of about a pixel: 0 of 20 |
| Strikes | a second tab doesn't cause them when the app's server counts the batches, as the guide says. Read, not measured | |
| Forbidden action | the app names role and target | not a matter of behaviour |

After such a BLOCK the next login gets CHALLENGE and gets in with one code (`test_a_jump_and_clicks_without_movement_block_one_login_and_not_the_next`).

## A strict device
A question every 10 minutes after the owner's code: before `d5e4bb2` a code each time (the reviewer counted 10 an hour with a question every 2 minutes), now one per login.

## Logging in again before the run is long enough
At the owner's known device, a model of 264 windows; 8 made-up typists with 8 sessions each, one question at the end of each session. `visits.py others <keys>` on `087ff52`; the
reviewer of PR 40 got the same on `ba1aec7`.

| Keys per session | ALLOW | Typists who taught the model something |
|---|---|---|
| 100 | 64 of 64 | 0 of 8 |
| 140 | 64 of 64 | 0 of 8 |
| 300 | 0 of 64 | 0 of 8 |

## One jump of the cursor (P-074)
An hour on a known device, a question every 2 minutes, a code whenever asked. `visits.py jump`.

| Jumps | Codes, `ba1aec7` | Codes, `087ff52` |
|---|---|---|
| none | 0 | 0 |
| one, in the first minute | 10 | **1** |
| every 10 minutes | 10 | 6 |
| every 2 minutes | 10 | 10 |

## Fading (P-071)
A score of 1.0, then the same 200 keystrokes in 37 seconds. Fading once leaves 0.44. "Once" below means 0.44, or the new windows' own score where that is higher.

| Events per batch | Before | After |
|---|---|---|
| 400 | 0.00 | once |
| 100 | 0.03 | once |
| 2 | 0.94 | once |

Test: `test_proof.py`, `test_a_score_fades_once…`, with a tolerance of 0.05.
