# Attacking Sentinel: the study

We attacked our own engine, auditor and dashboard to check a list of suspected security holes. Each test states what a secure system must do, so **a failing test means that the hole is open**. Most tests have a control: the same steps without the trick, which must pass. Results are in [RESULT.md](RESULT.md).

- **Attacked version**: commit `026b149`, run on 2026-12-27.
- **Where the list came from**: reading the code, code reviews, and problems seen while building (the `P-`, `PRIV-` and `A-` numbers).
- **Why**: the results decide what the next milestone fixes. Nothing was fixed during the study.

## Limits: what these results don't say
- One laptop. Every test ran at least twice: during the study, and on a copy built from nothing. Times in seconds depend on what else the laptop is doing.
- Typing and mouse events are made up, except the owner's typing in the tests listed under "The typing recording". "10 of 10" is a count of test accounts, not a detection or false-alarm rate for real people.
- The tests call the engine directly. In an app that takes the user ID from the login, an attacker must be logged in as the owner first, for example with a stolen password.
- No real language model was used: its answers are fixed by the tests. Whether log text can talk a real model into an answer is not tested.
- "Same code in `v2.1`" in the results means that the code was read and compared, not run.

## Rules when you run this
- Only attack your own copy on your own computer. The addresses in the tests are fixed to `127.0.0.1` on purpose, and the tests stop if the name, the folder or a port isn't the copy's.
- The copy has its own Docker project (`sentinel-sectest` by default, never `sentinel`), ports, volumes and images, so a normal Sentinel stack can keep running next to it.
- **One thing at a time on one copy.** Tests share the engine's log and its database. PRIV-6 once passed wrongly here, because the recorder was typing into the same log.
- Some tests stop the copy's database, fill its Redis, or stop its dashboard. Never point them at a stack you need.

## Setup, from nothing
You need Linux with Docker and Docker Compose, git, Bash, Python 3 with `requests`, and Firefox for one test. About 5 GB of memory was available when we ran it; less wasn't tried. Our versions: Fedora 45, Docker 29.10, Compose 5.8, Python 3.15, requests 2.34, Firefox 162; for the videos ffmpeg 9.0 and KWin 6.8. Run everything from this folder.

```bash
# 0. The repo, with its whole history: a ZIP file or `--depth 1` doesn't have the attacked commit
git clone https://github.com/OFF-rtk/sentinel.git <repo>
cd <repo>/attacks/security

# 1. Build and start the isolated copy: <repo> is that clone, <copy> a folder that doesn't exist yet
bash setup.sh <repo> <copy>
export SECTEST_STACK=<copy>      # use the full path

# 2. Run everything, or one test
bash run.sh <new folder for the outputs>
python3 -B test_priv08_ban_locks_out_victim.py

# 3. Remove the copy: containers, volumes, images and folder
bash cleanup.sh "$SECTEST_STACK"
```

| Part of the copy | Address |
|---|---|
| Engine | `127.0.0.1:18100` |
| Dashboard | `127.0.0.1:13100` |
| Postgres, Redis | `127.0.0.1:15433`, `127.0.0.1:16380` |
| Auditor | `127.0.0.1:18101`, but it stays off: the tests start it for each case |

- `setup.sh` clones the repo, removes the link to GitHub, checks out the attacked commit, changes the project name, ports and image names, writes new random passwords to the copy's own `.env`, builds and starts. It stops if a port or image of the normal stack is left in the settings.
- **Other ports, or a second copy**: `export SECTEST_PROJECT=sentinel-sectest-<name> SECTEST_PORTS=<number>` before `setup.sh`, and keep both set for the tests and `cleanup.sh`. The number is added to every port of the normal stack; the default is 10000, which gives the addresses above. Keep it at 24000 or less: Linux uses ports from 32768 on for its own temporary connections. Let the numbers of two copies differ by 6000 or more: with some smaller differences, 5000 for example, one copy's engine wants the port of the other's dashboard.
- **To test a fix**: `SECTEST_COMMIT=<commit> bash setup.sh <repo> <copy>`. The tests work on the attacked version and on later ones: `common.py` reads the app key from the copy's `.env` and starts
  sessions as the app does (since issue 21). A version without either gets no key and invented session IDs, as in the study.
- **After `test_priv22_25_30_size.py`** the dashboard may have stopped (that is the result). Start it again: `cd "$SECTEST_STACK" && docker compose -p "${SECTEST_PROJECT:-sentinel-sectest}" up -d --wait --no-deps dashboard`.
- No language model key is needed.

### Adding a test, or fixing a hole
- **Add**: a new `test_<number>_<what>.py` that starts with `from common import *`. Its test says what a secure system must do; put a control next to it. `run.sh` finds it by its name. Save what it prints in `results/`, add it to the table below and to RESULT.md, and its failing tests to `expected-failures.txt`.
- **Fix**: `run.sh` compares each test with `expected-failures.txt` and prints `CHANGED` for one that passes or fails unexpectedly. The PR of a fix removes its lines there and fills in "After the fix" in RESULT.md, with the commit and the PR. The controls must still pass.
- **A newer run of the whole study**: change the sentence that starts with "The newest whole run" and names the issue, commit, day and folder, the table "Numbers on the landing page" and the two tables in plain words under it, all in RESULT.md. Then `npx pnpm@10.34.10 run docs` in `auditor/dashboard/`. The dashboard's page `/welcome` shows them.

### Seeding: users, taught accounts and logins
There is no separate seeder. Each test makes its own users with random names (`sectest_...`), so tests don't disturb each other.
- `trained()` in `common.py` makes a user with a known device (the app's proof, since issue 23) and a typing model past 50 windows: 4 sessions of 145 made-up keystrokes, each followed by an allowed question.
- `owner_account()` in `test_priv20_priv35_takeover.py` teaches an account from the typing recording and makes `owners_device` known.
- `own_session()` in `common.py` starts a session of the real owner, who passed the app's second proof on that device. Older versions have no such address, so there it does
  nothing more than start a session. A stranger in these tests never gets one.
- The dashboard tests create a login for `analyst@example.com` with the copy's own `set-password.mjs`. The password is random and never printed.
- IP addresses are from the range reserved for examples (`203.0.113.0/24`), except one in the last-place test: an address that MaxMind's test file puts in London. `setup.sh` copies
  that file, with invented places, from `engine/tests/assets/location/` when the version has it.

### The typing recording
`engine/tests/assets/human_keyboard_recording.csv` is already public in the repo, with the developer's agreement. It is the only recording of a person used here. These need it: `test_real_recording.py`, `test_priv20_priv35_takeover.py`, `test_takeover_10_accounts.py` and the takeover video. To use your own typing, record it with `engine/tests/assets/generators/record_keystrokes.py` (it needs `evdev` and `sudo`, and it stores what you type, so type nothing private), then `export SECTEST_RECORDING=<your file>`. The tests teach the account with the first 1,200 key events (600 keystrokes) and ask with the rest, so record about 1,000 keystrokes, like the one in the repo.

## Every file
| File | What it does | Also needs |
|---|---|---|
| `setup.sh`, `cleanup.sh`, `run.sh` | Build the copy, remove it, run all tests | Docker |
| `common.py` | Helpers: made-up typing and mouse events, engine calls with the app key, starting sessions, reading the copy's Redis and Postgres | Docker |
| `test_p010_priv12_no_authentication.py` | Calls without credentials; teaching a victim's model | |
| `test_priv01_model_stops_at_50.py`, `test_priv01_small_batches.py` | The typing model at exactly 50 windows | |
| `test_priv03_priv07_database_down.py` | Unknown device and `/health` while the database is stopped | stops the copy's Postgres |
| `test_part_down.py` | Redis and Postgres stopped, frozen and full; others while questions wait; many sessions of one account (added with issue 25) | stops and freezes the copy's Postgres and Redis |
| `test_priv06_typed_text_in_log.py` | Looks for typed text in the engine's log | |
| `test_priv08_ban_locks_out_victim.py` | Someone else's block and the owner's access | |
| `test_p011_priv11_priv19_auditor.py`, `auditor_inside.py` | What the auditor does with a fixed AI answer | `SECTEST_STACK` |
| `test_p012_forged_telemetry.py` | Invented events; a session of one's own making; another user or device in a session; a new session after challenges | |
| `test_priv12_repeated_question.py` | An old answer reused for another question | |
| `test_p013_priv02_priv18_signals.py` | Clicks made with Enter, also with a jump of the cursor; the edge of the screen; impossible mouse jump; last location (three tests and a control added with issue 42) | |
| `test_priv15_16_33_34_dashboard.py` | Page check, login limit, strange amount, login length | Firefox (opened without a window) |
| `test_priv17_skipped_batches.py` | Skipped batch numbers | |
| `test_priv20_to_priv28.py` | PRIV-20, 21, 23, 24, 26, 27, 28 | |
| `test_priv22_25_30_size.py` | Size limits, in small steps | empties the copy's Redis; stops its dashboard |
| `test_priv29_31_32_a2_auditor.py`, `auditor_queue_inside.py` | The review queue, with a stand-in for the AI | `SECTEST_STACK`; empties the copy's review queue |
| `test_priv09_what_the_ai_gets.py` | What the language model gets of a record (added with issue 27; needs its code) | `SECTEST_STACK`; empties the copy's review queue |
| `test_priv30_auditor_big_records.py` | Records of 6 MB in the auditor's queue (added with issue 24) | `SECTEST_STACK`; empties the copy's review queue |
| `test_trained_by_stranger_priv04_priv05.py` | Who the typing model accepts, 10 accounts | takes minutes: it waits 21 seconds per case |
| `test_v1_contract.py` | The contract `/v1`: another user after the login, a withdrawal called a login, a thief with the mailbox, a blocked robot with other names, which accounts exist, a flood with a test key, what errors repeat (added with issue 52; needs its code) | `SECTEST_STACK`; adds an app to the copy |
| `test_two_apps.py` | One app against another, with a good key of its own: sessions, proofs, blocks, SQL as the engine, a flood of new sessions, a revoked key (added with issue 44; needs its code) | `SECTEST_STACK`; adds apps to the copy |
| `test_flood_before_login.py`, `flood_before_login.py` | Sessions that never log in, until the memory is full, and what the others get. The second is the tool, for other kinds and longer runs (added with issue 70; needs its code) | `SECTEST_STACK`; empties the copy's Redis, sets its memory, restarts its engine; adds apps to the copy |
| `test_flood.py` | 330 failed logins in the victim's name, or 400 in 40 other names, then a withdrawal after a stolen code: is it still reviewed, and how soon? And two ways to put off a review for ever: small actions of the thief's own, and names that come back (added with issues 55 and 76; needs their code) | `SECTEST_STACK`; adds apps to the copy; empties its review queue |
| `test_lift.py` | Lifting a block: without a login, as a viewer, from another page, with SQL as each service; what a robot gains by it (added with issue 54; needs its code) | `SECTEST_STACK`; adds analysts to the copy for a moment |
| `test_analysts.py` | An analyst of one app against another app: the feed, the count, one case, verdict, lift, the admin's addresses, and SQL as the dashboard (added with issue 59; needs its code) | `SECTEST_STACK`; adds two apps, their records and people to the copy, and takes the people away again |
| `test_real_recording.py` | The same with one real person's typing | `SECTEST_STACK`, the recording |
| `test_priv20_priv35_takeover.py`, `test_takeover_10_accounts.py` | The combined takeover, once and on 10 accounts | `SECTEST_STACK`, the recording |
| `expected-failures.txt` | The tests that fail while their hole is open: 43 on `026b149`, one of them a control (the owner with made-up typing); 32 since issue 24, 11 since issue 22, 2 since issue 23, 1 since issue 25 | |
| `recording/` (`record.py`, `page.html`, `positions.json`) | Makes the videos | see below |
| `videos/` | The two videos from before the fixes and the same two after them (`...-after.mp4`), each with a note on what is real in it | |
| `results/` | What each test printed; `rerun-from-nothing/` is the second run. `after-issue-<number>/` is a run after that fix. Only folder names were made relative | |
| `p0*.md`, `priv*.md`, `trained-by-stranger-*.md` | Notes written right after each test. RESULT.md is the summary | |

Each test runs with `python3 -B <file>`. `run.sh` runs all of them.

## How the videos were made
```bash
mkdir -p <temporary folder>
REC_TMP=<temporary folder> python3 -B recording/record.py lockout <output.mp4>
REC_TMP=<temporary folder> python3 -B recording/record.py takeover <output.mp4>
REC_TMP=<temporary folder> python3 -B recording/record.py look <folder>/x.mp4   # only saves look.png, to find button positions
```
- **Needs**: a KDE computer (`kwin_wayland`), `Xwayland`, `dbus-run-session`, Firefox, `ffmpeg` and `ffprobe`, the X libraries `libX11` and `libXtst`, the font Noto Sans Bold in `/usr/share/fonts/google-noto/`, and free use of port 18200 (8200 + `SECTEST_PORTS`) and display `:77`.
- `record.py` starts a virtual desktop with a new home folder and a new Firefox profile. It never shows the real desktop. It stops only what it started.
- **Real**: Firefox, the mouse and key events, the engine's answers. **Built for the video**: the shop page (`page.html`), the balance, the buttons, the captions, and the line that names a code (no code is sent). A script moves the mouse and types. Both windows run on one computer with different device IDs.
- **Between page and engine** (since issue 47): `record.py` is also the app's backend, as small as it can be. It starts the sessions and passes the page's requests on
  with the app key, which never reaches the browser. It keeps every answer of the engine for the check at the end.
- **The kit in this folder makes the videos after the fixes**, for `e5d0640`. The first two were made with the kit as it is in commit `e5d0640` itself, on the
  attacked version `026b149`: take `recording/` from there to make them again.
- Button positions are in `positions.json`, for a 1280 x 720 screen. Another Firefox version or font can move them: use `look` and correct them.
- The script saves no video when one answer of the engine differs from what the captions say, in order, or when a batch is refused. It also reads the block,
  the known devices and the trust from the copy. On `026b149` it refuses both scenes. When a later fix changes an answer, change the captions and `expected` together.

## Left out, or changed for this repo
- **Left out**: the outputs of PRIV-22's first, third and fourth try, which were not kept (RESULT.md describes them). Every other file of the study's folder is here.
- **Changed after the runs in `results/`**: the project name and ports can be set from outside, `run.sh` compares with `expected-failures.txt`, and the video notes name this folder. The tests stop when a folder or port isn't the copy's.
- **Since issue 21**, every test asks with the copy's app key and in sessions it started for a user and a device; what each test proves is the same.
  `test_p010_priv12_no_authentication.py` asks without the key, in sessions that exist, so a refusal can only come from the missing key. In
  `test_priv12_repeated_question.py` and PRIV-20's test a refusal (403, 409) counts as not allowed. In the takeover tests a session that
  started without a device goes on without one, because naming the stranger's device in the middle is refused now.
- **Two tests differ from their saved output**: `test_real_recording.py` reads the same file in another way (`results/real-recording-output.txt` shows the old line). PRIV-27's test now accepts a refusal (422) with nothing stored; before, it also wanted a record, which the spec doesn't ask for (FR-012, FR-013). It still fails on `026b149`.
- **Changed with issue 19**, because typing goes on from batch to batch now: PRIV-28 sends the same typing twice, and only the date of the last batch differs. It tries three people, and stops as "setup" when one has no bad score to clear. Over 30 made-up people, tried without a running copy, the date cleared the score in 29 on `026b149` and in 27 after issue 19; the others had nothing to clear. PRIV-17 shows the counted keystrokes instead of the waiting events.
- **Changed with the fix of issue 24**: `test_priv29_31_32_a2_auditor.py` and `auditor_queue_inside.py` read the review's stored result, because a review no longer changes a ban. The old versions are in commit `37462e3`, and are the ones to use on `026b149`.
- **Changed with the fix of issue 22**, because a block belongs to a session now and clicks without movement alone are no block:
  - `robot_line()` in `common.py` (a perfectly straight mouse line) gets a session blocked where a test needs a block. It is a BLOCK on every version.
  - `ban()` reads `engine.blocks` where that table exists, else the old key in Redis. `forget_blocks()` clears both between two steps of a test.
  - PRIV-8 has a new test with the video's clicks, two where other sessions name the owner's device, and one with a flood. P-012's test of the new session starts from a block, not from three unanswered challenges.
  - PRIV-32 asks again in the blocked session, and wants no second case.
  - PRIV-29 has a new test: one blocked session that asks on may leave only one case in the review queue.
  - PRIV-30 (auditor) puts its big records straight into the database, because the engine refuses them since issue 20.
  - PRIV-3 counts a refusal (503) as not trusted.
  - `results/after-issue-22/before/` is a run of the changed tests on `2b4f156` (issue 21), and of the two auditor tests on `073e0c2` (issues 21 and 24
    together, just before this fix). The first full run was on `125f734`; the tests touched after it were run again on `ea6c8c0`.
- **Changed with the fix of issue 23**, because a device is known only after the app's own proof:
  - PRIV-8: in the tests from the review of PR 38 the owner proves their device first. What they check is the same.
  - The owners in the tests pass that proof once (`own_session()`); strangers, bots and made-up new accounts never do. Without it the owner would be asked for
    more proof, and a test could pass because nobody gets in at all.
  - `known_devices()` reads the proven devices from Postgres, or the old list where a version has that one.
  - PRIV-2's test sends an address with a place, and also looks under the new key for the last place.
  - PRIV-23's control asks on a known device, so that only the typing decides. "No typing" is asked on an unknown one.
- **Changed with issue 27**, which removed LangChain from the auditor: the stand-ins for the AI in `auditor_inside.py` and `auditor_queue_inside.py`, and the number of model calls that
  `test_priv30_auditor_big_records.py` expects (1 instead of 2, because search terms no longer need a model). What the tests ask is the same. They passed on `5271375`, and (run on `73e0492`)
  `results/after-issue-27/must-fail-without-a-real-review.txt` shows that PRIV-29, PRIV-32 and A-2 fail when no real review happens. For the code before issue 27, use
  the versions in `f011982`.
- **Changed with issue 45**: PRIV-29 has a new test, what 6 blocked sessions of the same user do to the review of the next one. It takes about a minute.
- **Changed with issue 44**: every name in Redis starts with the app, so `kept()` and `of_device()` in `common.py` find the right one in old and new versions. `start_session()` tries again after a 429, because an app
  may start 20 sessions a second. New: `test_two_apps.py`.
- **Changed with issue 62**: `test_others_go_on_while_20_questions_wait` and its twin with one question wait a second before the outage, so that the sessions they start don't meet the limit of 20 in one second.
