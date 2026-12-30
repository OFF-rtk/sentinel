# Problems and fixes

Everything that went wrong, how it was found, and how we fixed it. Newest at the top of each section.
A problem stays **Open** until its fix is verified by a test, a measurement or a commit.

Entry format:
```
## P-###: short title
- **Status**: Open | Fixed (verified by …) | Won't fix (why)
- **Found**: date, by whom, how
- **What we saw**:
- **Cause**:
- **Fix**: who did what, PR or commit
- **How we know it's fixed**:
- **Lesson**:
```

---

## Open

## P-168: GitHub hid the bot's account, and every issue and PR with it
- **Status**: Open. The developer has asked GitHub to restore it.
- **Found**: 2026-12-29, by the agent of issue 78: PR 82 gave 404 for everybody but the bot.
- **What we saw**: the profile, 56 issues and 41 PRs of OFF-rtk-bot are hidden. Branches, commits and `main` are not touched. No notice and no email.
- **Cause**: not known. Likely GitHub's filter against spam: the account was 8 days old, wrote many issues, PRs and long comments in three days, and 15 issues within
  a few minutes right before.
- **Fix**: agents write as a GitHub App and less often (D-160). All texts were saved on the laptop the same hour, compared with the numbers 1 to 97: none is missing.
- **Lesson**: whoever wrote an issue decides whether it can be seen. Texts that matter also belong in the repo.

## P-162: The check "Dashboard" ran out of time while it downloaded
- **Status**: Open. It passed on the commit before in 3:50, and the tests themselves were not the cause.
- **Found**: 2026-12-29, by the agent of issue 61, on `7b8763d` (PR 81).
- **What we saw**: the check was ended at its limit of 15 minutes. The browser tests had run for 16 seconds.
- **Cause**: before them, `playwright install --with-deps` gets packages from Ubuntu's server, and that was very slow this time: single files took up to 107 seconds.
- **Next**: when it comes back, keep the browsers and their packages between runs, or take an image that has them. A longer limit would only hide it.

## P-148: Two engine tests failed while four other suites ran
- **Status**: Open. The cause is not proven.
- **Found**: 2026-12-29, by the agent of issue 74: `test_a_key_is_changed_under_steady_use` and `test_an_app_whose_requests_all_wait_does_not_stop_the_other` in `engine/tests/test_apps.py` failed once, during a run of the whole suite beside the suites of the auditor, its measuring tool, the method and the dashboard.
- **What we know**: the file alone passed 3 times out of 3, and the whole suite alone passed (1529 tests, `f512f76`). Both tests depend on time. That run was stopped before it printed the reasons, because a second engine run on the same Redis had disturbed it.
- **Lesson**: one engine run at a time on one Redis, and the run that counts goes alone.

## P-147: A browser test of the invitation page timed out once
- **Status**: Open. Not reproduced: the same test passed once before and 3 of 3 times after it.
- **Found**: 2026-12-29, by the agent of issue 74, in the dashboard's browser test on `cd1da1f`, while the dashboard's other tests ran beside it on a busy laptop.
- **What we saw**: in Chromium, `/invitation` with a wrong link didn't show "This link doesn't work" within 20 seconds. The other 24 of 25 tests passed.
- **Cause**: not known. The page asks the server once, and any answer that isn't a yes shows that text. So its script didn't run, or the request got no answer. The test keeps no picture of the page, so it can't tell which.
- **Next**: when it comes back, keep what the page showed and the failed requests before changing anything.

## P-143: Large batches of a visitor keep the engine's processor busy
- **Status**: Open: #86, fix by 2027-01-15 (D-156). It isn't new with issue 70, and it isn't solved there.
- **Found**: 2026-12-29, by the agent of issue 70, while building the flood: with 400 keys and 1,000 moves in each batch (the most that is allowed) about 5 a second got through on a laptop that was also doing other work, and everybody's answers became slow.
- **Cause**: the engine is one process. Working out the features of such a batch takes tens of milliseconds, and an app may send 300 batches a second.
- **Possible**: count the events instead of the batches for the app's limit, or more than one process. The app itself can limit visitors by address (#56).


## P-097: The auditor's cases no longer look like what the engine writes
- **Status**: Open, for issue 28. The cases and their labels were not changed.
- **Found**: 2026-12-28, by the agent of issue 45, comparing the 156 cases with the engine's code and 61 of its records.
- **What we saw**: 37 cases have a device whose number says "new", and none of them has the sign `unknown_device`, which the engine writes for each since issue 23. 6 of the 37 are allowed; the engine
  allows a new device only after a proof, and then its clicks and risk differ. 5 cases have `infra_mismatch`, which the engine no longer writes. No case has any of the 9 words of P-096. A comment in
  `genuine-new-device.yaml` still says that a new device gets no sign.
  And no blocked case has the reason that the auditor now asks the database for (P-098).
- **Cause**: cases and engine were written side by side, and the cases follow the engine before M1.
- **What follows**: a measurement on them says how a review judges older records. New cases should be made from records of the engine as it is.
- **Lesson**: cases that copy a format by hand need a check against what the real program writes.

## P-091: Other honest lines still count as a robot's
- **Status**: Open for the lines under "still a BLOCK": #87, fix by 2027-02-19, measured in M3 by 2027-01-29 (D-156). Two parts are fixed in issue 42 (D-073).
- **Found**: 2026-12-28, by the agent of issue 42, looking for other ways to a perfectly straight or even line (`engine/tests/replay/honest_lines.py`, made-up lines over 300 px).
- **Fixed, a hand that leaves the edge of the screen by up to 3 pixels**: with 1 or 2 of 40 points 1 to 3 pixels off, or 4 points 1 pixel off, it was 10 of 10 BLOCK. Now 0 of 10.
- **Fixed, a loop that ends exactly on the pixel it began on**: 10 of 10 BLOCK, however shaky; now 0 of 10. The code measures the distance from the line between the first and the last
  point, and gave 0, perfectly straight, when they are the same. A mistake, as nothing can be straight there. The reviewer of PR 48 showed how a person does it: out of a corner of the screen and
  back, which holds the cursor on one pixel, or up and down the edge with a bump (8 of 8 BLOCK each).
- **Still a BLOCK**, on every device:
  - **Exactly 45 degrees**: 10 of 10. *How likely*: by hand hardly, as every point must be on the line; at 44 degrees it is 0 of 10. With the number pad as a mouse, an assistive
    tool, it is what its diagonal keys do: likely for the few who use it, with more than 300 px in one go. Not measured.
  - **Along the edge with one bump of more than 3 pixels.** The rule uses an average, so a longer push hides a bigger bump: up to about 0.2 pixels times the number of points. One point off, in 3 of
    3 lines: 4 to 7 pixels with 40 points, 4 to 11 with 60, 4 to 19 with 100, 4 to 29 with 150. The reviewer also got it with 3 points in a row 4 to 6 pixels off, in a line of 100.
    *How likely*: unknown. 100 points are under 2 seconds of pushing.
  - **The number pad along the screen with a very fine browser clock** (0.005 ms; not with 0.1 ms).
- **Looked at, not measured**: a remote desktop and a page that hung give jumps, which only ask for proof now. A touch screen gives taps without a line. A trackpad can make a level
  line, which is fine now. A small screen seldom has room for 300 px.
- **Fix**: none yet for the open ones. Possible: judge 45 degrees by its steps and times, and count how many points are off instead of the average. Both change what the rules see for robots
  too, so they need their own tests.
- **Lesson**: an average hides one point. And a special case that returns 0 must say what 0 means to the one who reads it: here it meant "robot".

## P-084: A mouse stroke that runs over two batches loses its start
- **Status**: Open: #87, fix by 2027-02-19, measured in M3 by 2027-01-29 (D-156), because it changes what the mouse rules see.
- **Found**: 2026-12-28, by the agent of issue 25, reading `engine/core/orchestrator.py:329`. Not shown by a test.
- **What we saw**: the events of a stroke that isn't finished are kept for the next batch, but the next batch overwrites them with its own.
  So the stroke is judged without its first part. `v2.1` did the same.
- **Fix**: none yet. Adding the kept events changes strokes, scores and possibly decisions, so it needs measuring first.

## P-048: The policies ask for answers that a review can't give
- **Status**: Open, for the developer. The labels follow the rules in `eval/auditor/README.md`.
- **Found**: 2026-12-27, agent, while labelling the cases of issue 26.
- **What we saw**: five of the twelve policies ask for a CHALLENGE in some case (EXEC-01, BIO-04, TREASURY-07, 09 and 10), but a review recommends only ALLOW or BLOCK. TREASURY-10 also blocks treasurers from 00:00 to 06:00 UTC, which is
  05:30 to 11:30 in India, and says both "CHALLENGE" and "BLOCKED" for them. TREASURY-07 counts payments in 10 minutes, which one record doesn't show.
- **Cause**: the policies were written for the old demo app, before the review had fixed words for its answer.
- **Fix**: none in the policies yet. They have to be rewritten with the payouts app in any case. Since issue 27 the model is told to weigh all the facts where a policy asks
  for a CHALLENGE, as the labels do.
- **Lesson**: labelling cases by hand tests the rules as much as the model.

## P-046: Both of the auditor's language models have ended
- **Status**: Open until a real answer was seen (issue 28, needs a key). The auditor no longer asks for the ended models (issue 27), and the developer can still choose others
  (D-070).
- **Found**: 2026-12-27, agent, looking up prices for issue 26.
- **What we saw**: Groq's [list of ended models](https://console.groq.com/docs/deprecations) says that `llama-3.1-8b-instant` and
  `llama-3.3-70b-versatile` stopped on 2026-08-16 for free and developer keys. Only companies with a contract still have them. The auditor asks
  for exactly these two (`auditor/api/agents/utils.py:43`, `:49`).
- **What follows** (not tried, there is no key): with a normal key every flagged record would fail 3 times and wait for a person. `v2.1` can no longer
  be measured with the models it was built with, and the plan of M1b, "the same models as today", can't be kept.
- **Fix**: agent, issue 27: the models are settings, with Groq's suggestions as defaults. The measuring tool can ask another model instead and names it in the report. Groq suggests
  `openai/gpt-oss-20b` for the small one, and `openai/gpt-oss-120b` or a Qwen model for the large one.
- **Cut-off answers**: since issue 27 an answer has room for 4,096 tokens, and one that was cut off waits for a person. The suggested models think before they answer. If that counts towards the 1,024 tokens an answer may have, answers could be cut off, which `v2.1`
  can turn into a BLOCK. Not tested. The measuring tool saves and shows it.
- **Lesson**: a hosted model can end without anything in the repo changing. Nothing here would have told us.

## P-072: At the owner's own device, a stranger can still teach a young model
- **Status**: Open: #88, fix by 2027-02-19 (D-156). M3 measures by 2027-01-29 how much typing a model needs; M4 can change the rule.
- **Found**: 2026-12-28, by the agent of issue 23, in the printed lines of an attack test that passes (`attacks/security/results/after-issue-23/test_real_recording.txt`).
- **What we saw**: the owner's model had 80 windows. A made-up stranger on the same, proven device got ALLOW, and 10 more sessions of their typing were learned: 80 → 327
  windows. Before issue 23 it was 80 → 320, but the stranger's first question got a CHALLENGE.
- **Cause**: a model judges only from 100 windows on, because a score needs others to be compared with. Until then the proven device is the only evidence.
- **How bad**: it needs the password and the owner's own device, or only a copy of its number, early on. From any other device nothing is learned. With 362 to 399 windows, 20 rounds of a stranger's typing taught nothing.
- **Fix**: none yet. Possible: learn only in a session that has a proof of its own until the model has 100 windows. That asks new users for a code in several sessions. Measured by the reviewer of PR 40
  and written down as a choice for the developer in D-066.
- **After an update to this version it holds for everybody** until they have typed about 550 keys, because old models are set aside (P-073).
- **Lesson**: read what a passing test prints. This one only checks the owner.

## P-017: One request took 24 seconds with the database stopped
- **Status**: Fixed in issue 25: every call has a time limit (P-083). Partly solved in issue 22: without a database there is no answer, so the first failed call ends it with a 503. Before that
  it took about 6 seconds, and 22 when it also learned.
- **Found**: 2026-12-27, agent, stopping Postgres while the engine ran.
- **What we saw**: `/evaluate` answered correctly but after 24 seconds, although a connection may take at most 3.
- **Cause**: a stopped container has no address. Docker took 8 seconds per call to say so, and Postgres's time limit
  doesn't cover looking up a name. One evaluation makes several calls. The tests didn't show it: they use an address
  that refuses at once.
- **Fix**: `dns_opt` in `compose.yaml` limits a lookup to about 2 seconds.
- **Correction**: the first version of this entry gave only the 6 seconds. The review of PR 10 measured about 20 for a
  request that learns.
- **Lesson**: test an outage by stopping the real thing, not only with an address that refuses. And measure the request
  that does the most work, not the first one at hand.

> **PRIV-1 to PRIV-35** were found on 2026-12-27 while M0 was built and reviewed, and by two code reviews before M1. They were held
> back until D-053. "Real" means that an attack test showed it on `026b149`; how, and the control beside it, is in
> [`attacks/security/RESULT.md`](../../attacks/security/RESULT.md). The number after "Fix" is the GitHub issue. Line
> numbers in the open entries are as on `026b149`; the fixes of M1 move them. Numbers that
> are missing are not open holes in the engine, the auditor or the dashboard. **PRIV-13 is closed**: a real typing recording of the
> developer stands in `engine/tests/assets/`; it is their own and may stay (developer, 2026-12-27).

## PRIV-20 to PRIV-28, PRIV-35: Ways around the engine
- **Status**: Open, for M1.
- **PRIV-20 (real, high)**: without a device ID the new-device check gives no risk
  (`engine/core/processors/context.py:356`). On a trained account each such call is an ALLOW and adds trust; from 0.75 trust on, an
  unknown device gets the wider limit of 0.60, is allowed and is saved as known. **Fixed in issue 23** (`ea050d1`).
- **PRIV-35 (real, high)**: the typing risk is multiplied by a confidence that starts near 0 and is full only after 20 seconds and 15
  windows (`engine/core/orchestrator.py:605`). Whoever types and asks at once is allowed, and that typing is learned as the owner's.
  Together with PRIV-20 this takes over an account: 10 of 10 test accounts. **Fixed in issue 23** (`ea050d1`): 0 of 10. At the owner's own
  device, someone else's typing still needs about 145 keys to be noticed.
- **PRIV-21, PRIV-22 (long texts) and PRIV-23**: fixed in issue 20, see below.
- **PRIV-22, what was left**: very many small sessions could fill Redis. Without an account that is **fixed in issue 70** (P-142). Many accounts together can still fill it: a user has at most 20 sessions (issue 25), and the app limits its logins (M2b). A full Redis allows nobody. **Open**: #84, fix by 2027-01-15 (D-156).
- **PRIV-24 (real, medium to high)**: a CHALLENGE also teaches a young model and keeps the windows, so three challenges learn the
  same windows again (`engine/core/orchestrator.py:894`). Someone who fails every challenge still trains the owner's model. **Fixed in issue 23** (`ea050d1`).
- **PRIV-25, PRIV-27 and PRIV-28**: fixed in issue 20, see below.
- **PRIV-26**: fixed in issues 21 and 22, see below.

## PRIV-11, PRIV-14, PRIV-19, PRIV-29 to PRIV-34 and A-2: The review and the dashboard
- **Status**: Fixed in issue 24 (verified by `auditor/api/tests/test_fixed_rules.py`, the dashboard's tests and the attack tests), with two
  limits: PRIV-16 is only harder (#85, fix by 2027-01-15, D-156), and so is PRIV-29 (blocks from many new sessions still delay a real review; found in the review of PR 41). The engine refuses PRIV-30's records since issue 20. What the real language model
  answers was not tested: no key.
- **Fix**: the auditor only recommends and has no access to Redis (PRIV-11, 19, 31, 32). Only "ALLOW" and "BLOCK" count; the rest waits
  for a person. Blocks are reviewed first, and the limit delays instead of dropping (A-2, PRIV-14, 29). One result per record, also when
  the lock is lost (PRIV-14). The feed gets summaries, and a huge record is cut (PRIV-30). Any value can be shown (PRIV-33). The role
  check reads no header (PRIV-15). A browser that logged in to an account before has its own login limit there (PRIV-16). Every login lasts 12 hours
  (PRIV-34). Next.js is 16.5.3.
- **Found while fixing**: with two auditors, a record one had claimed was skipped once, because the other's search held its lock for a
  moment. The claim now waits for that lock; the test then passed 12 of 12 times.
- What follows is how it was before the fix; line numbers are those of `026b149`.
- **PRIV-11 and PRIV-19 (real, high)**: the AI's answer alone sets and lifts bans. BLOCK bans for 1 or 24 hours even when the engine
  answered ALLOW (`auditor/api/main.py:116`), and an answer that can't be read counts as BLOCK (`auditor/api/agents/judge.py:124`).
- **PRIV-31 (real, medium)**: any answer that isn't exactly "BLOCK" lifts the ban, also "CHALLENGE" or "block"
  (`auditor/api/main.py:126`).
- **A-2 (real, high)**: the limit of 5 reviews a minute counts records before triage, so 5 harmless calls use up a user's minute and
  the attack after them is never reviewed (`auditor/api/main.py:37`).
- **PRIV-29 (real at small scale, high)**: made-up records get a full review, oldest first, so a real attack waits behind them.
- **PRIV-32 (real in the auditor's logic, AI answers assumed, medium)**: a banned user's retries are stored as new BLOCK records.
  A retry in the queue can ban someone again right after a pardon.
- **PRIV-14 (measured once, in the review of PR 14)**: after downtime the limit counts the whole backlog at once: of 8 waiting records
  from one user, 5 were reviewed and 3 dropped. If the auditor's lock is lost during a review, its outcome can be carried out twice.
- **PRIV-30 (real, high)**: `transaction_details` has no size limit. 25 records of 6 MB made the dashboard run out of memory (seen
  once); what they do to the auditor was not run. The engine refuses such records since issue 20. What the dashboard does with large ones: 24.
- **PRIV-33 (real, medium)**: `amount` or `currency` sent as an object makes the investigation page crash, so an attacker can make their
  own case impossible to open.
- **PRIV-15 (real, low)**: page addresses that end like a picture (`/investigate/x.png`) skip the dashboard's `proxy.ts`, and
  `app/layout.tsx` trusts the `x-pathname` header, so a visitor can skip the page's role check. The page held no record in the test, and
  the data routes answered 401.
- **PRIV-16 (real, medium once others can reach the dashboard)**: all visitors share one login limit (`auditor/dashboard/lib/auth.ts:37`), so a few
  tries per 10 seconds keep every analyst out.
- **PRIV-34 (real, low)**: a login with `rememberMe: false` gets a session of 24 hours instead of 12.
- **To do, not a hole we could show**: update Next.js 16.1.1. Public advisories exist for it, and no way to reach them in our setup
  was found, by reading only.

## PRIV-1 to PRIV-10, PRIV-12, PRIV-17, PRIV-18: Engine problems found while building M0
- **Status**: Open, for M1, except those marked as fixed, PRIV-9 and PRIV-10. The engine code on `026b149` is the same as in `v2.1`.
- **PRIV-1**: fixed, see below.
- **PRIV-2 (partly shown, medium; easy to avoid with many small steps: #90, fix by 2027-02-19, D-156)**: "impossible travel" can't trigger, because nothing saves the last location. **Fixed in issue 23** (`ea050d1`): it is saved after an ALLOW,
  for each device. It works only with the optional location file.
- **PRIV-3 (real, needs two failures together, high)**: a failed database read looks like "new user", so an unknown device is trusted
  as the first one. By reading only: a nearly empty model can replace the learned one. Since issue 22 a question without a working database gets a 503, so the attack test
  passes. **Fixed in issue 25**, single failed reads and the model too, see P-081.
- **PRIV-4 (real, high)**: the identity model is never created in normal use, because the typing model empties the windows
  first (`engine/core/orchestrator.py:889`). So nothing answers someone who types like a person but isn't the owner. **Fixed in issue 23** (`ea050d1`): it is made
  and learns. Whether it tells people apart is still not proven (P-003).
- **PRIV-5 (real only when asking at once)**: a typing bot on a trained account is allowed at first. The cause is PRIV-35. **Fixed in issue 23** for an unknown device. At the
  owner's own device it still gets 2 ALLOWs per session, and is never stopped when it logs in again before 145 keys (`specs/002-security-fixes/issues/23-proof/results.md`).
- **PRIV-6**: fixed in issue 20, see below.
- **PRIV-7 (real, medium)**: one slow database read holds up everyone. With Postgres stopped, `/health` took 5.5 seconds in the attack
  test and 17.7 in an earlier review. **Fixed in issue 25**, see P-083.
- **PRIV-8**: fixed in issue 22, see below.
- **PRIV-9 (fixed in issue 27, `attacks/security/test_priv09_what_the_ai_gets.py`; before that read in the code)**: the auditor sent the whole record to the hosted language model, with the network address, user ID and
  browser text (on `f0b568c`: `auditor/api/agents/judge.py:57`, `:109`, `auditor/api/agents/triage.py:37`).
- **PRIV-10 (read in the code)**: until 50 typing windows are learned, every action without fresh typing is challenged. New users
  are therefore challenged by design, which will probably break the 5% limit (D-027). Measured in M3.
- **PRIV-12**: fixed, see below.
- **PRIV-17, PRIV-18**: fixed in issue 22, see below.
- **With Redis stopped** (ML-9), the rate limits let requests through. Blocks are in Postgres since issue 22, but without Redis every question gets a CHALLENGE. **Fixed in issue 25**: a limit that can't be read gives a CHALLENGE or 503.

> P-006 to P-014 come from the developer's audit on 2026-12-16 (D-013). The table at the end of this file tracks its
> findings. The code of the old demo app they cite is in `legacy/vault-treasury/`.

## P-020: The limits for genuine users could not be checked as planned
- **Status**: Open until M3 reports with the sample size. How to count is decided (D-035, Q5).
- **Found**: 2026-12-27, agent, writing the system spec (issue 7).
- **What we saw**: D-027 limits blocks to 0.5% of genuine users, and the plan measures it with at least 5 volunteers. One
  person out of 10 is already 10%. Showing 0.5% needs about 600 genuine sessions without a single block.
- **Cause**: the limit was set without saying what is counted or how many are needed.
- **Fix**: decided (D-035): count sessions, always print the sample size, and say "too few to show it" when it is.
- **Lesson**: with every target, write down what is counted and how much data would prove it.

## P-014: Details held back until fixed
- **Status**: Open.

## P-013: Some detection signals can never fire, and one misfires on real users
- **Status**: Fixed. Clicks without movement alone no longer block (issue 22, `ca94817`). Impossible travel can fire (PRIV-2), and the
  network-type sign, which never had data, is gone (issue 23, `ea050d1`). From the audit; shown by running it (2026-12-27, `026b149`): two clicks without mouse
  movement blocked and banned an ordinary user. How often real people do this is not measured.
- **What we saw**: impossible-travel and IP checks can't fire, because the data they need is never written. The
  teleportation rule (fewer than 3 mouse moves before a click) can hard-block real people who click without moving
  the mouse or use keyboard shortcuts. The docs say risk is combined by taking the maximum; the code adds the scores
  (commit `59ca05e`, 2026-02-21, "updated risk cumulation from max to additive").
- **Fix**: one sign asks for proof, two that agree block (D-058, D-065). In the fixed session made from a real recording with the mouse only,
  16 of 20 answers were BLOCK; now all 20 are CHALLENGE. Planned: the ablation in the harness shows which signals do anything (D-014).

## P-012: Anyone can forge the telemetry
- **Status**: Made harder in issues 21 and 22, not solved: #89, by 2027-02-19 (D-156). It can't be closed completely, because the browser makes the events. From the audit; shown by running it (2026-12-27, `026b149`): invented events were
  allowed for 10 of 10 new users, and a new session ID cleared the strikes. Not a detection rate: one script, new users only.
- **What we saw**: the browser builds the keystroke and mouse events and the server trusts them. An attacker can post
  human-looking events straight to `/stream/*` with no browser, then call the gated action, and can pick a new
  session id to reset strikes and trust.
- **Why it matters**: this is attack level L4. Commercial products have the same problem and only make it expensive.
- **Fixed in issue 21** (`8d48b77`): the app's backend is the only caller and starts every session (D-055, which replaces the signed
  batches planned first). A caller can't name its own session, and another user or device in one is refused.
- **Fixed in issue 22** (`ca94817`): a new session on the same device is strict: for 24 hours after a block, and until earlier strikes fade.
- **Still open**: good forgeries stay possible for someone with a logged-in session. Money stays protected by limits and cooling-off
  periods regardless.

## P-011: The auditor can be talked into lifting a ban
- **Status**: Fixed in issue 24 for what an answer can do: no answer changes a ban (`auditor/api/tests/test_fixed_rules.py`). Talking the AI
  into a wrong recommendation is still possible in theory; that is M1b. From the audit. Shown by running it (2026-12-27, `026b149`): an ALLOW from the AI lifts a ban.
  **Not tested**: whether text in a record can talk the real model into that answer (it needs a language model key).
- **What we saw**: `auditor/api/agents/judge.py:57` puts the whole raw log, including fields the
  attacker controls such as the user-agent string, into the prompt as `json.dumps(log_entry)`. An ALLOW verdict
  leads to the ban being deleted (`auditor/api/agents/enforcer.py:178`, `r.delete(f"blacklist:{user_id}")`).
- **Fix**: planned: the LLM can only confirm, escalate or recommend; only a human lifts a ban; validated structured
  output; an injection test suite with a pass rate before and after (D-012). The AI's own part is M1b (D-054).

## P-009: Pending and deactivated users keep API access
- **Status**: Open: #83, fix by 2027-01-08 (D-156). From the audit; not re-checked. Not attacked, because the payouts app replaces the old demo app (D-054).
- **What we saw**: the backend never checks account status after login, and deactivating a user doesn't end their
  sessions. The behavioural step-up is enforced only in the browser.
- **Fix**: planned in the new demo app: one server-side guard for status and step-up. A user who is
  pending or deactivated can do nothing, from the next request on. This gets a test from the first day.

## P-008: A payment can be approved twice, and balances can go negative
- **Status**: Open: #83, fix by 2027-01-08 (D-156). From the audit; re-checked 2026-12-27 by reading. Not attacked, because the payouts app replaces the old demo app (D-054).
- **What we saw**: `legacy/vault-treasury/backend/src/payments/payments.service.ts` `approve()` (`:271`) reads the balance,
  works out the new value in code (`:407`) and writes it back (`:410`) in separate steps, with no lock or balance
  check. Two approvals at the same moment can both succeed.
- **Fix**: planned in the new demo app: one database transaction with row locks, a balance check, idempotency keys,
  and a double-entry ledger (D-014). A payout can't be approved twice, also not by two requests at the same moment, and a
  balance can't go below zero: a test from the first day.

## P-007: All users may share one database login
- **Status**: Open: #83, fix by 2027-01-08 (D-156). From the audit; partly re-checked 2026-12-27; never run, so not confirmed. Not attacked, because the payouts app replaces the old demo app (D-054).
- **What we saw**: `legacy/vault-treasury/backend/src/database/supabase.service.ts:20-23` creates one primary client, and
  its comment says "auth context gets set by signInWithPassword() on login". `auth.service.ts:30` signs in on a
  client. If that is the shared client, queries after a login run as whoever logged in last.
- **Fix**: planned in the new demo app: a database client per request, carrying the caller's own token.

## P-006: The host app has bigger holes than the ones Sentinel closes
- **Status**: Open: #83, fix by 2027-01-08 (D-156). The audit's headline finding.
- **What we saw**: P-007 to P-011 together: the treasury app could be attacked without beating Sentinel at all.
  Real payment systems also rely on dual approval, phishing-resistant MFA and binding the approval to the exact
  amount and payee, and the demo had none of these.
- **Lesson**: a security layer is only as good as the system it sits in. This is why D-012 sets "production grade"
  as the bar for the whole system, not only the detector.

## P-004: The browser code sends the real keys users type
- **Status**: Fixed for new apps in issue 56: `sdk/browser` sends the kind of a key and its times, never which key (verified by `sdk/tests/browser.test.ts` in Firefox and Chromium). Open in the old demo app (`legacy/`), until the payouts app replaces it (M2b). The engine keeps no key since issue 20 (D-063).
- **Found**: 2026-12-27, agent, reading `legacy/vault-treasury/frontend/src/components/sentinel/SentinelProvider.tsx`.
- **What we saw**: password, tel and number fields are skipped (`:18`), but every other field sends `e.key`, the actual
  character (`:126`, `:137`). Text fields like a memo or an account name are sent as typed.
- **Cause**: the models only need timings, but the full key was sent for convenience.
- **Fix**: planned: send timings and a key category (letter, digit, space, backspace…), never the character. The
  effect on detection is measured by comparing `v2.1` with the fixed version in M3 (D-024).

## P-003: The bug list is out of date, and the fixes were never measured
- **Status**: Open: the documents are corrected (issue 6), but nothing proves yet that the two fixes work.
- **Found**: 2026-12-16 by the audit (doc drift D-3), re-checked 2026-12-27 by the agent.
- **What we saw**: `engine/bugs.md` listed BUG-002 and BUG-003 as Open, but both fixes are in the code:
  the identity cold-start guard was removed (`engine/core/orchestrator.py:821`), and the typing model now learns from all
  windows (`:873`). Identity learning is still capped at the last 5 windows (`IDENTITY_MAX_WINDOWS = 5`, `:89`).
- **Correction**: on 2026-12-27 the agent first wrote that the BUG-003 fix was missing, from reading only the
  constant. The audit's note was right; this entry was corrected the same day.
- **Cause**: fixes were made without updating the bug list, and nothing measured whether the typing score now works.
- **Fix**: planned: the harness measures the typing signal alone (ablation). If it is still 0.0, that is the first
  real bug fix of the remaster.
- **Lesson so far**: a bug is not fixed until something shows it's fixed. And read the code path, not just a constant.

## P-002: The auditor is tested on data it generates itself
- **Status**: Open.
- **Found**: 2026-12-27, agent, during the repo review.
- **What we saw**: `sentinel-auditor/auditor/api/setup/generate_fake.py` creates the audit logs and decides which ones
  are "hacker". Scoring the auditor on them proves nothing. `tests/test_brains.py` is 33 lines.
- **Cause**: there was no labelled set of real or realistic cases.
- **Fix**: planned: a hand-labelled set of 150–300 cases, including hard ones.

## P-001: No measured evidence that Sentinel works
- **Status**: Open.
- **Found**: 2026-12-27, agent, searching all three repos for numbers.
- **What we saw**: no detection rate, false-alarm rate or speed figure anywhere. The only "<5ms" figure is Upstash
  Redis's own speed. The only evidence is a demo against `sentinel-bot`, which types at a constant 50 ms and jumps the
  cursor to its targets. All human test data is one person's recordings (about 1,500 keyboard rows, 16,000 mouse rows).
  About 20 thresholds in `core/orchestrator.py` were set by hand.
- **Cause**: the project was built feature-first; measuring was never a step.
- **Fix**: planned: M3, the baseline on the payouts app under the DraftKings attack, for `v2.1` and the fixed version (D-024).
- **Lesson so far**: a demo shows that something can work, not how often it does.

---

## Fixed

## P-169: A test of the guard passed only on the developer's laptop
- **Status**: Fixed in issue 165 (verified by the method's tests with an empty home folder: 663 passed).
- **Found**: 2026-12-30, by GitHub's check "Method tests" on PR 166, at `df33255`. On the laptop all 660 tests had passed.
- **What we saw**: `test_the_real_hook_lets_through` failed for the one command that writes as the App. The guard refused it as "signed-out". With an empty home folder the laptop shows the same: 1 failed, 659 passed.
- **Cause**: the guard runs `~/.config/sentinel-agent/token.sh` to see whether the App gives a token. That file exists only on the laptop. The test still faked `gh`, which the guard asked before D-160, and so ran the real script.
- **Fix**: only the tests changed, not the guard. The test gets its own home folder with a script that prints a made-up word. A new test runs the real hook with no script, one that prints nothing and one that fails: all three are refused.
- **How we know it's fixed**: 663 tests pass with an empty home folder and with the normal one.
- **Lesson**: a test makes every file it needs. Tests that touch the home folder also run once with an empty one before the push.

## P-167: The flood tool measured with the memory of the run before
- **Status**: Fixed in issue 78 (the part has its right size from the first second in `results/after-issue-78/test_flood_before_login.txt`, also in the second test).
- **Found**: 2026-12-29, by the agent of issue 78: with 4 MB for Redis an app's part grew to 2.3 MB instead of 0.7, Redis was full after 20 seconds, and users who were logged in got a 503.
- **Cause**: the engine reads Redis's limit once a minute, and the run before had 96 MB. That run was thrown away.
- **Fix**: the tool restarts the copy's engine after it changed the limit.
- **Real life**: whoever makes Redis smaller while Sentinel runs has the same minute.
- **Lesson**: compare a number with what it should be before believing the ones beside it.

## P-166: Questions in an ended blocked session counted for whoever they named
- **Status**: Fixed in issue 78 (verified by `test_an_ended_blocked_session_does_not_use_up_a_users_questions`).
- **Found**: 2026-12-29, by the agent of issue 78, reading what happens when a blocked session is gone.
- **What we saw**: a question before a login isn't counted for the user it names, because anybody can name anybody. When the blocked session had ended, the engine no longer knew that it had no user, and counted. So a stranger could use up the 30 questions a second of any user, except the first of each session. It was possible after 30 minutes without use; ending them early would have made it easy.
- **Fix**: a blocked session that has ended counts for no user. Its own limit of 10 a second stays.
- **Lesson**: when something may end earlier than before, look at every answer that is given without it.

## P-165: A few strikes held a session as long as the attacker liked
- **Status**: Fixed in issue 78 (verified by `test_a_few_strikes_do_not_hold_a_session_and_do_not_end_it_sooner` and the floods below).
- **Found**: 2026-12-29, by the agent of issue 78, who wrote that it was at most 60 seconds. The reviewer of PR 82 showed that this was wrong.
- **What we saw**: a session with 3 strikes or fewer stayed while they faded. A question starts that time again, so one question and a few skipped batches renewed it. With 2 new sessions a second and a part of 1.3 MB 45 of 113 honest visitors didn't get in. With 20 a second and no renewing 40 of 48 in a part of 0.7 MB.
- **Fix**: strikes hold nothing (D-155). The first try, one hold of a minute at most, stopped the renewing and left 42 of 48 and 49 of 88 outside in the other flood.
- **How we know it's fixed**: 0 of 113, 0 of 48 and 0 of 88, one run each ([numbers](../../engine/docs/storage.md#sessions-before-a-login)).
- **Lesson**: "at most" needs a test that tries to get past it. And before limiting a rule, ask what it protects: this one protected nothing.

## P-163: The landing page said less than Sentinel does, and one result looked worse than it was
- **Status**: Fixed in issue 61 (verified by `auditor/dashboard/tests/welcome.test.tsx`: every `reasons` word of the contract, the failed tests, commit and day; and by reading).
- **Found**: 2026-12-29, by the review of PR 81.
- **What we saw**: "Sentinel looks at three things" left out the place, which comes from the visitor's network address, and what happened before. "105 of 108 attack tests pass" could be read as attacks that got through. "10 of 10 allowed" didn't say that a stranger who asked straight away was asked for proof on all 10. The numbers' test let a wrong day pass, and a commit from the same paragraph.
- **Cause**: agent, issue 61. The page was checked for claims that are too strong and not for things left out, and every number was right, so the tests were quiet.
- **Fix**: agent, issue 61. The page names everything that can change an answer and says that the address is sent and kept, what a passed test means and why each other one failed. The answer time is gone, because its raw output isn't in the repo.
- **Lesson**: a right number can still mislead. Ask of each sentence what a stranger would take from it, and what they would want to know that it doesn't say.

## P-161: The login page was wider than a phone
- **Status**: Fixed in issue 61 (verified by "/login fits a phone" in `auditor/dashboard/tests/browser/pages.browser.ts`, at 320 and 360 pixels in Firefox and Chromium, which failed first with 460 and 480).
- **Found**: 2026-12-29, by the reviewer of PR 79. The landing page links there.
- **What we saw**: at a width of 320 pixels the page was 460 wide, so it moved sideways under the finger.
- **Cause**: the glow behind the form is 600 pixels wide and stands in the middle. The box around it cuts off what is too wide, but only for things placed inside it, and the glow was placed by the whole page.
- **Fix**: agent, issue 61. The box is now what the glow is placed by (`relative`, one word).
- **Lesson**: the width test ran only for the newest pages. It should name every page a stranger can open.

## P-160: The login page claimed an encryption that nobody checked
- **Status**: Fixed in issue 61 (verified by "asks only the dashboard, and works" in `auditor/dashboard/tests/browser/pages.browser.ts`, which reads every page in Firefox and Chromium, and failed first on the login page).
- **Found**: 2026-12-29, by the agent of issue 61, while adding the link to the landing page.
- **What we saw**: under the form stood "PROTOCOL: TLS 1.3 | CIPHER: AES-256-GCM | SESSION: ENCRYPTED" and "Secure Connection Established", as fixed texts. On the local stack the page comes over plain HTTP.
- **Cause**: decoration from the old dashboard.
- **Fix**: agent, issue 61. Both are gone, with nothing in their place: the browser itself shows whether a connection is encrypted. First left for the redesign; the coordinator asked for it now, because people type a password there.
- **Lesson**: a fixed text about safety is a claim, and needs something behind it like any number.

## P-159: A clock that was ahead stopped the reviews of an app
- **Status**: Fixed in issue 76, before it was merged (verified by `test_a_clock_that_was_ahead_stops_no_reviews`).
- **Found**: 2026-12-29, by the review of PR 80. A computer that also starts Windows can come up with a clock some hours ahead.
- **What we saw**: 20 reviews written with a clock 5.5 hours ahead, then the clock was set right. They counted as "the last 60 seconds" for those hours, so nobody else in the app got a review.
- **Cause**: "later than a minute ago" is also true for a time in the future.
- **Fix**: the order comes from numbers and not from times. Where a time counts, one in the future isn't believed.
- **Lesson**: a time window needs two ends.

## P-158: The migration of issue 76 could deadlock with the running auditor
- **Status**: Fixed in issue 76, before it was merged (verified by `auditor/api/tests/test_update_beside.py`).
- **Found**: 2026-12-29, by the review of PR 80, in 5 of 5 runs. Twice Postgres ended the migration, so the update would have failed.
- **Cause**: `CREATE INDEX` let the auditor go on, and `DROP INDEX` then waited for its review while the auditor waited to delete its record. Any lock that waits also stops the engine, because whoever comes after it waits too.
- **Fix**: one lock for all, taken first, in tries of 0.3 seconds with a pause between them. After 3 minutes the update ends with a text that says what to do, and nothing has changed. Beside the old auditor with 800,000 records: 3 of 3 went through in 2.2 to 8.3 seconds, and the engine waited at most 2.3 seconds for a record, while the indexes were built. In the second review it was 4.4 to 5.8 seconds. The engine gives up after 2, so decisions get `503 not_kept` for that time: safe, but update at a quiet time.
- **Lesson**: try a migration while the old version works, not only on a quiet database.

## P-157: The fair turns let a thief hide the withdrawal again
- **Status**: Fixed in issue 76, before it was merged (verified by `auditor/api/tests/test_waiting_ends.py`, two tests in `test_turns.py` and two scenes in `attacks/security/test_flood.py`, `3aa21a3`).
- **Found**: 2026-12-29, by the review of PR 80. The test with random queues then found the third one.
- **What we saw**: three ways to put off a record for ever. Six small allowed actions a minute with a slightly higher risk kept the thief's own withdrawal waiting. Names that came back hid whoever waited longest: 215 reviews came first. And a review in the quiet lane also moved the same user back in the lane with signs.
- **Cause**: each rule was fair to somebody, and none said when a certain record's turn comes. All my tests were scenes that I had thought of.
- **Fix**: rounds, and every 4th review is for the oldest (D-145). The second review found that older records that fail made the bound three times as long, so a record that was tried is no longer taken as the oldest. So there is a bound that can be checked, and a test checks it for every record of random queues, attackers included.
- **Lesson**: "fair" isn't a property that a test can check, "at most so many before it" is. And my first two attack scenes for this passed on the broken version too: one had the wrong risk, the other lost its records to a rate limit. Run a new scene against the old code before believing it.

## P-156: Failed logins in many names delayed the review of a withdrawal
- **Status**: Fixed in issue 76 (verified by `test_a_withdrawal_behind_failed_logins_of_40_names_is_among_the_first` in `auditor/api/tests/test_turns.py` and by `attacks/security/test_flood.py` on a real stack, `e555c63`).
- **Found**: 2026-12-28, by the review of PR 72.
- **What we saw**: 10 failed logins for each of 40 names, then a withdrawal after a stolen code. 200 reviews by the AI came before it. Whoever kept that up for a day pushed it out of the review.
- **Cause**: one line for all, blocks and challenges before anything allowed. The limit was per user, and the attacker chooses how many users there are.
- **Fix**: apps, kinds and users take turns, and an app has an upper end (D-145, D-146). The withdrawal is now the 2nd review.
- **What stays**: with more records than the AI may review, some wait up to 24 hours and then go to a person. An attack that was refused waits behind one record of each name that was there before it.
- **Lesson**: a limit per user is no limit when users can be invented. And "the worst first" is an order that an attacker can use.

## P-155: The new way to choose a record could take 7 seconds in a flood
- **Status**: Fixed in issue 76, before it was reviewed (verified by `test_a_long_flood_does_not_stop_the_choosing`, which fails on the first version). Since P-157 the query is another one; the test stays.
- **Found**: 2026-12-29, by the agent of issue 76, in one of two measurements of its own query with 210,000 waiting records.
- **What we saw**: the same query took 0.07 seconds in the first run and was cancelled after 5 in the second.
- **Cause**: Postgres plans with statistics that it renews by itself now and then. When they were from the moment the flood was all there was, it expected to find each user's record at once, and read 100,000 records for each of about 1,000 users: 7.4 seconds. The auditor would have stopped exactly during a flood.
- **Fix**: the query asks for each user's record in the order of an index that starts with the user. Then the plan is the same whatever the statistics say: 0.09 seconds.
- **Lesson**: measure a query more than once, and with old statistics too. My first explanation was a guess, and the test for it passed on the broken version. Only the plans showed which state of the statistics it takes.

## P-150: Blocked sessions could keep new visitors of one app out
- **Status**: Fixed in issue 78 (verified by `engine/tests/v1/test_room_before_login.py` and the floods below).
- **Found**: 2026-12-29, by the agent of issue 70, and measured at the usual memory by the reviewer of PR 75: with 96 MB and three apps an app's 16 MB were full after 230 seconds, and 116 of 318 honest visitors didn't get in. Since long device names are kept as fingerprints it took about 800 seconds.
- **Cause**: a session with a block never ended to make room, and a stranger can get one blocked with one batch. One tiny batch in 30 minutes kept it. The same held for more than 3 strikes, with 7 tiny batches and no question.
- **Fix**: they end first (D-155). The block is in Postgres and goes on without its session.
- **How we know it's fixed**: one run each. In a part of 1.3 MB 52 of 88 honest visitors didn't get in before and none after; with strikes 21 of 88 and none. The flood at 96 MB: 143 of 828, then 29, and nobody lost a session. That one says less: no sample of the run before shows the part full, and the output doesn't say from which limit the `too_many` came that 81 and 29 heard ([numbers](../../engine/docs/storage.md#sessions-before-a-login)).
- **Lesson**: the first idea, to end them last, sounds more careful and helps nobody. A small model with the real storage code showed it in 45 seconds, before anything was built.

## P-146: The type check's cache got into a commit
- **Status**: Fixed in issue 74 (verified: `git check-ignore auditor/api/.mypy_cache` names the rule, and `git ls-files` lists no cache).
- **Found**: 2026-12-29, by the agent of issue 74, in `git status` after the type check had ended.
- **What we saw**: commit `73fae0c`, a small rename, also held 48 files of `auditor/api/.mypy_cache`, 0.8 MB. They hold no home folder and no names of people.
- **Cause**: the agent committed everything (`git add -A`) while the type check ran beside it. mypy keeps its cache out of git with a file of its own in that folder, but writes that file last. Our `.gitignore` didn't name the cache.
- **Fix**: agent, issue 74. A new commit removes the files, and `.gitignore` names `.mypy_cache/`. They stay in the history, because our guard lets no session rewrite commits.
- **Lesson**: look at `git status` right before each commit, and add files by name while other programs run.

## P-144: A proof that was sent again cleared strikes that came after it
- **Status**: Fixed in issue 68 (verified by `engine/tests/v1/test_older_strikes.py`; 26 of its first 34 tests failed before the change, the other 8 show what had to stay as it was).
- **Found**: 2026-12-28, by the agent of issue 54; the reviewer of PR 64 measured it: 5 gaps in the batch numbers after the first try gave 2.5 strikes, and the repeat set them to 0, once.
- **What it was worth**: little. It takes a real second proof, a first report that failed, and an app that repeats late. A new proof at that moment does the same.
- **Cause**: the repeat knew how old the proof was, and used that for its age only. The strikes were one number, without a sign of when they came.
- **Fix**: the session counts all strikes it ever got, the note of the first try holds that count, and the repeat keeps the difference. The strictness of the device had the same mistake, also for strikes of other sessions, and follows the same rule (D-136).
- **Found while building it**: a BLOCK whose record can't be saved is taken back, with its count. A report that came in that moment has noted a higher count than the session has later, and the difference was below zero: a credit of up to 2 strikes. It can't go below zero now
  (`test_a_block_that_was_taken_back_gives_no_credit`, failed first). In that moment up to 2 newer strikes can still be cleared.
- **Lesson**: a count that "only grows" doesn't when a change can be undone. Look for what takes it back.

## P-142: A stranger without an account could fill Redis for every app
- **Status**: Fixed in issue 70 (verified by `engine/tests/v1/test_room_before_login.py` and the flood below). The rest of PRIV-22, for whoever has no account.
- **Found**: 2026-12-28, by the reviewer of PR 64, calculated. Measured 2026-12-29 by the agent of issue 70.
- **What we saw**: an app starts a session for each visitor before the login. At the app's limit of 20 a second, 2,933 sessions with one batch each filled the 96 MB in 170 seconds. Then users who were logged in got a 503, also in another app: 33 of 82 batches.
- **Cause**: a session without a user counts for no user's limit, and all apps share one memory.
- **Fix**: a part of the memory for each app's sessions before a login (D-133). When it is full, the one that would end first ends. Sessions are also stored smaller.
- **How we know it's fixed**: the same flood fills 18.6 MB, all 198 honest visitors log in (138 before), and no batch of either user is refused. Not closed: a flood of blocked sessions can take an app's whole part, and then its new visitors wait ([numbers](../../engine/docs/storage.md#sessions-before-a-login)).
- **Lesson**: one of my own runs of all tests and a flood used the same Redis at the same time, and each spoiled the other. Both were thrown away and run again, one after the other. Whatever empties a store needs one of its own.

## P-139: A test of the test keys can fail when an earlier test's counters run out
- **Status**: Open. The test is from issue 52, and issue 55 didn't change it.
- **Found**: 2026-12-29, by the agent of issue 55: `test_a_test_key_works_on_v1_only` failed once in a run of the whole engine suite. Alone, and with all of `engine/tests/v1`, it passed.
- **What we saw**: the test compares everything in Redis before and after, also the counters per second. Those of the tests before it live for 2 seconds. When they ran out between the two looks, the two lists differed.
- **A fix**: ask only that no counter was added.

## P-138: The job that ends a long queue was stopped by the long queue
- **Status**: Fixed in issue 55, before it was merged (measured with `engine/tests/replay/old_data_cost.py --queue 800000`).
- **Found**: 2026-12-29, by the review of PR 72, and twice more by the agent of issue 55 when it measured its own fix.
- **What we saw**: with 800,000 waiting records every round took over 2 seconds and was cancelled. Deletions were in the same statement, so they were taken back too: anybody who only tries to log in could have kept a deleted user's name in the records. Rounds of a fixed size
  were still cancelled: Postgres read the whole table because one user had half of it (3.1 seconds for one count), and then stepped over 400,000 records that had just been deleted to find the next one.
- **Fix**: each part of the job is a statement of its own. A round of the queue looks at a fixed number of ids and may not read the whole table. Now the longest takes 0.37 seconds (`39f8b6e`).
- **And once more after the second review**: an index on `event_id` was missing, so 500 old records cost a look at the whole queue. And 1,000 users with 300 waiting records each stopped a round again, because it counted 300 for each of up to 1,000 users. Now each user is counted once and a round
  ends in time: 300,000 such records, the longest 0.48 seconds (`6e48655`).
- **With two engines** a deletion could be left for an hour: the lock was taken by the other one's work on the queue, and that counted as "somebody does it already". Now they take turns (`test_a_deletion_does_not_wait_an_hour_because_another_engine_works`).
- **Lesson**: "500 rows at a time" limits what is changed, not what is read. Only a measurement at the real size shows the difference.

## P-137: A second invitation in the same tab saved the password for the first person
- **Status**: Fixed in issue 59, before the merge (verified by "another link in the same tab starts over" in `auditor/dashboard/tests/people-page.test.tsx`, which failed first).
- **Found**: 2026-12-28, by the reviewer of PR 71, in Firefox and Chromium.
- **What happened**: with the link of person A open, the reviewer pasted the link of person B into the same tab. The address was B's, the page stayed A's, and the password was saved for A.
- **Cause**: the secret stands after the `#`, so that no server sees it (D-125). A browser doesn't load a page again when only that part changes, and ours read it once.
- **Fix**: the page listens for the change and starts a new form for each link.
- **Lesson**: what an address holds after the `#` can change while the page stays. A page that reads it once is right only for the first link.

## P-136: What was taken away stayed on an open page
- **Status**: Fixed (verified by `auditor/dashboard/tests/people-page.test.tsx`)
- **Found**: 2026-12-29, by the agent of issue 59, while tracing how the pages ask for data.
- **What we saw**: a page asks its server every 2 seconds. When the answer was "not allowed" (403) it did nothing, and a case that was once shown stayed on the screen also after "there is no such case" (404).
- **Cause**: until now only an admin got in, so nobody could lose one part of what they see. Only a login that ended was thought of.
- **Fix**: agent, issue 59. Both answers empty the page, and a 403 makes the server decide again whether the page is shown at all.
- **How we know it's fixed**: three tests that open a page, take it away and look again. They failed before.
- **Lesson**: an open page is a copy of what somebody was allowed to see. Taking away has to reach it too.

## P-135: The numbers of the rows told how many records all apps have
- **Status**: Fixed (verified by `auditor/dashboard/tests/analysts.test.ts`). It harmed nobody: only an admin could see it, who sees all apps anyway.
- **Found**: 2026-12-29, by the agent of issue 59, while looking for every number that a page gets.
- **What we saw**: the feed and each case sent the number of the record's row, and each step of a review its own. Postgres counts these through all apps. An analyst of one app who compares two of their cases would learn how many records all other apps had in between.
- **Cause**: the page used the number as a name for the row. The app filter of issue 44 was about rows, not about what a row says.
- **Fix**: agent, issue 59. The record is known by its event ID, and steps are numbered within their case.
- **How we know it's fixed**: a test saves the same case twice, with other apps' records in between, and compares every answer. It failed before.
- **Lesson**: a number that counts is data. The question for each field is not only "whose row is it" but "what was counted for it".

## P-134: A flood of failed logins would have hidden the withdrawal after it
- **Status**: Fixed in issue 55, before it was merged (verified by `test_what_was_let_in_is_never_pushed_out_by_what_was_refused` in `auditor/api/tests/test_too_many.py` and `attacks/security/test_flood.py`).
- **Found**: 2026-12-29, by the review of PR 72.
- **What we saw**: when too many records of a user waited, those with the lowest risk went first. A failed login from a strange device has 0.5, a withdrawal that was allowed after a stolen code 0.0. So 330 failed logins pushed the withdrawal out, and our docs said that
  nothing let in could be lost that way. A flood from before the update also became one case per record, because the 24 hours were checked before the limit.
- **Cause**: the risk says how sure the engine was, not how much a mistake costs. What was refused can wait; what was let in has happened.
- **Fix**: blocks, challenges and allowed actions are counted apart, also in the auditor's 5 reviews a minute. The limit comes before the 24 hours.
- **Lesson**: the order in which things are dropped is a decision about security, so it needs an attack test like any other.

## P-133: A dashboard test depends on which test file runs first
- **Status**: Fixed in issue 58, seen when the lines were joined (issue 74): `feed.test.ts` empties the tables before it starts.
- **Found**: 2026-12-29, by the agent of issue 55: `the feed is the newest 25 records` in `auditor/dashboard/tests/feed.test.ts` failed in 2 of 5 runs of all tests, and never in 3 runs beside `records.test.ts` only.
- **Cause**: it expects its own records to be the newest. All files share one database, `verdict.test.ts` and `apps.test.ts` add newer records, and vitest runs the files in an order that it changes from run to run.
- **Fix**: agent, issue 58 (`96cbabb`). It empties the tables first, as `records.test.ts` does.

## P-132: An end for waiting records would have buried the analysts
- **Status**: Fixed in issue 55, before it was merged (verified by `test_after_a_day_without_the_auditor_no_ordinary_request_becomes_a_case`).
- **Found**: 2026-12-29, by the agent of issue 55, in its own first version.
- **What we saw**: "after 24 hours a record goes to a person" sounds safe. But every request waits in that queue, also the ordinary ones that the auditor clears without the AI. After a day without the auditor each of them would have become a case.
- **Fix**: what the engine allowed without any sign becomes `NOT_REVIEWED` instead.
- **Lesson**: "give it to a person" is only safe as long as the person can still find the one that matters.

## P-131: The first hourly job would have failed with many users
- **Status**: Fixed in issue 55, before it was merged (measured, see `engine/docs/storage.md`).
- **Found**: 2026-12-29, by the agent of issue 55, measuring with 100,000 records.
- **What we saw**: a run with nothing to do took 0.24 seconds with 3,000 old profiles. A profile's date changes only with a proof or with learning, so every regular user looked old, and the job searched their records again each hour. It grows with the number of users, and a
  statement ends after 2 seconds: then the job would have failed every time.
- **Fix**: the job writes the last visit into the profile, so each is looked up once in 90 days, and at most 500 in one round. An index by user and time finds it without reading the user's other records: with 1,050 records for each of 50 users the longest round went from 2.4 to 0.4 seconds.
- **Lesson**: a job that is fast on an empty database says nothing. Measure the run that finds nothing to do, because that is most of them.

## P-130: The engine's log named users and sessions
- **Status**: Fixed in issue 55 (verified by `test_the_log_of_a_real_engine_names_nobody` in `engine/tests/v1/test_deletion.py`, which reads everything a real process writes).
- **Found**: 2026-12-29, by the agent of issue 55, reading for what a deletion has to cover.
- **What we saw**: the model store wrote the user's name with each save. An error of Postgres was logged with its text, which quotes the values of a refused row. And uvicorn logs the path of each request: with the new address that is the deleted user's name.
- **Fix**: no line names a user or session. Of an error the log has its kind, and its text only where it can't quote anything (`engine/persistence/errors.py`). The access log shows the address as the code writes it, `/v1/users/{user:path}`.
- **Lesson**: other people's code logs too. Only the output of the real process shows what is in the log.

## P-128: Another page could use the admin's own clicks to change an app
- **Status**: Fixed in issue 58, before the merge (verified by `auditor/dashboard/tests/frame.test.ts`, which failed first, and by the same attack in Firefox and Chromium).
- **Found**: 2026-12-28, by the reviewer of PR 69.
- **What we saw**: a page on another port of this computer showed the dashboard in an invisible frame over a button of its own. Two clicks of a logged-in admin revoked a key, and the notes named the admin.
- **Cause**: the dashboard never said who may frame it. Checking where a request comes from doesn't help: it comes from our own page. The hole is older than the screens for apps, but a lift needs a typed reason and these buttons only clicks.
- **Fix**: every path says that nobody may frame it (`frame-ancestors 'none'`, `X-Frame-Options: DENY`).
- **Also found in this review**: after a server error the page said "Nothing was saved", although Postgres may have saved a key and only its answer got lost. Now it says that nobody knows, and to revoke a key you don't know. Settings nested 5,000 levels deep, or 20,000 actions, ended in an error without a reason; now they are refused in words.
- **Found by the second review, in the fix itself**: after "too large" the rest of the body stayed unread on an open connection, and the browser's next request on it could wait for ever. That answer now closes the connection.
- **Lesson**: "another website can't send this form" has two halves: it can't send the request, and it can't make the person send it.

## P-127: The dashboard loads a picture from somebody else's website
- **Status**: Fixed in issue 67 (verified by `auditor/dashboard/tests/browser/pages.browser.ts` in Firefox and Chromium, which failed first).
- **Found**: 2026-12-28, by the agent of issue 58, while opening the dashboard in a real browser.
- **What we saw**: the login page, "Access denied" and the main page draw a grain over the background with `noise.svg` from `grainy-gradients.vercel.app`. On 2026-12-28 that address sent browsers on to a second site, `bytehavenai.com`, which we don't know either. So both can see the address of everybody who opens these pages, and when. It gets no login and no data of ours.
- **Cause**: a picture's address was copied from an example. Nothing said what a page may load, so nobody noticed.
- **Fix**: the grain is a small file of our own, `public/noise.svg`, drawn after the old look in `assets/Holo-globe.png`. And a rule that every page brings makes the browser refuse files of others, and scripts that don't carry the page's number (D-129).
- **How we know it's fixed**: the test opens every page and lists what it asks for. Before, 4 of 10 visits in each browser asked the other website; now none does. It runs on every pull request, and a page that isn't in its list fails it.
- **Lesson**: "we load nothing from others" holds only as long as something checks it. The browser can.

## P-126: Of two people who change an app's settings, the second undid the first without a word
- **Status**: Fixed for the screens in issue 58, before the merge (verified by "whoever started from older settings doesn't undo what somebody else saved" in `auditor/dashboard/tests/admin.test.ts`). The command still doesn't check it.
- **Found**: 2026-12-28, by the agent of issue 58, in the trace.
- **Cause**: settings are saved whole, and `engine.add_settings()` gives the next number to whoever comes. With one admin and one file that did no harm. With a screen, two people can have the same settings open.
- **Fix**: the page sends the number it started from. When there is a newer one, nothing is saved, and the page says why and keeps what was written.
- **Lesson**: what is safe for a command that one person runs is not yet safe for a page that stays open.

## P-125: The sentence's box took the keyboard while somebody typed a password elsewhere
- **Status**: Fixed in issue 57, before the merge (verified by "somebody who has moved on to another field" in `sdk/tests/sentence.test.ts`, 12 of whose 18 runs failed first, in both browsers).
- **Found**: 2026-12-29, by the second review of PR 65. It came with the fix for the first review, which wanted the keyboard back in the box after a wrong try.
- **What we saw**: the answer took 0.4 seconds, meanwhile the person went to a password field. The field got `hun`, and the box showed `ater2` as readable text. No character left the page that isn't the sentence's own.
- **Cause**: the box took the keyboard wherever it was by then. The same when it opened late. And when it went away with Enter still down, the key's repeats pressed the app's button.
- **Fix**: it takes the keyboard only from a button or from nowhere, and gives it back only when nobody has it. It ends when the key is up, so the repeats reach neither the app's button nor its form.
- **Lesson**: moving the keyboard after a wait is taking it from somebody. Each fix for accessibility needs the test "and if they are elsewhere by now?".

## P-124: A test of an outage met the limit for new sessions
- **Status**: Fixed in issue 62 (verified by starting it 0.03 seconds before a new second: a 429 before, passes after).
- **Found**: 2026-12-28, by the attack study of issue 54, once: `test_others_go_on_while_20_questions_wait` got a 429.
- **Cause**: it starts 21 sessions, then 20 more. An app may start 20 in one second, counted by the clock. When the first group ran over the change of a second, its rest and the 20 fell into the same one.
- **Fix**: the test waits a second between the two groups. The limit is right and stays.
- **Lesson**: a test that fails now and then can depend on where in a second it starts. Choose that moment, and it fails every time.

## P-123: After an outage, one request came back and refused the others
- **Status**: Fixed in issue 62 (verified by `test_the_reading_of_the_keys_does_not_cost_a_question_its_answer` and `test_everybody_who_asks_at_once_after_an_outage_is_answered` in `engine/tests/test_part_down.py`, which failed first, and by 10 of 10 runs of `attacks/security/test_part_down.py`).
- **Found**: 2026-12-28, by the review of PR 53 and the attack study of issue 54: a 503 about 1.5 seconds after Postgres was back.
- **What we saw**: the attack file failed in most runs, always in the setup of the test after an outage. It never let anybody in.
- **Cause**: after a failure one request tries Postgres and all others are refused until it is done. That try works within about 10 milliseconds, but whoever came in between already had a 503. A log line for each try showed who took it: the reading of the app keys, which starts beside a
  question once their copy is 30 seconds old. The question came 2 milliseconds after it.
- **The same fault failed a check on GitHub**: `test_a_postgres_that_hangs_ends_in_a_503`, once on the branch of issue 56. With the copy of the keys made old on purpose it fails 4 of 4 times without the fix and passes 10 of 10 with it.
- **The guess was right, and too small**: with a young copy of the keys, 10 users who asked at the same moment after an outage got one answer and nine 503s.
- **Fix**: whoever comes during the one try waits for its result, at most in its first 0.25 seconds (D-112).
- **Lesson**: when the suspect is confirmed, look for others who can do the same. A fix for the keys alone would have made the test pass and left the fault.

## P-122: A sentence and a code together ended a pause in learning
- **Status**: Fixed in issue 57, before the merge (verified by `test_a_sentence_does_not_end_a_pause_in_learning` and `test_a_code_does_the_same_with_and_without_a_sentence`, which failed first).
- **Found**: 2026-12-29, by the review of PR 65. After impossible travel, a code alone left the pause running (20 windows learned, then 20). With a typed sentence beside it the pause was over (20, then 40).
- **Cause**: the engine skipped the pause whenever a sentence was used up, not only when the sentence was what gave the answer. No test had both together.
- **Fix**: the pause is worked out as for any other question, and put back as it was only when the sentence is what answers. The review's shorter fix covers a code; this one also covers a question that is allowed without either.
- **Lesson**: "it changes nothing" has to be tested beside everything that does change something. Now each of the 13 kinds of evidence runs with a code, with and without a sentence, and the results have to be equal.

## P-121: Second tries and lifts: five gaps in the typed sentence
- **Status**: Fixed in issue 57, before the PR was ready. Verified by tests for the first four: `test_a_try_whose_answer_got_lost_counts_once`, `test_a_sentence_from_before_a_lift_does_not_count`, `test_tries_never_use_up_the_apps_reports` and "a block that it hears of here counts" in `sdk/tests/sentence.test.ts`. The fifth has no test of its own.
- **Found**: 2026-12-29, by the agent, going through what the reviews of PR 63 and 64 kept finding: a second try, a repeat at the same moment, and each way out after an error.
- **What was wrong**: (1) a wrong try whose answer got lost was sent again and counted twice. (2) The try was saved into the session as it was read before a lift, which would have undone the lift; only possible when Redis was away while the block was written.
  (3) The app's server heard "blocked" and forgot it, so with Sentinel away right after, the rule `go_on` counted. (4) Tries counted against the app's reports, so a flood of them could have refused the codes of other users. (5) The box waited for its answer without an end.
- **Fix**: each try has a number of its own (`attempt`); the session is read again after the lift; the block is noted; tries share the limits of behaviour, in the engine and in the app's server; the box gives up after 10 seconds and says so.
- **Lesson**: what a review finds in one address is a list of questions for the next one.

## P-120: No test noticed that a typed sentence cleared "batches are missing"
- **Status**: Fixed in issue 57, before the first push (verified by `test_a_quiet_session_changes_as_little` in `engine/tests/v1/test_sentence.py`: 2 of its 3 cases fail without the rule).
- **Found**: 2026-12-28, by the agent, breaking its own guards one at a time. Without the rule that an allow for a sentence is never a full one, the 16 tests chosen for it still passed, with 13 kinds of evidence among them.
- **What we saw**: on a known device whose batches are missing the risk is low, so the allow counted as one for every action and set the number of missing batches to 0. The withdrawal after it would no longer have heard that behaviour is missing.
- **Cause**: `every_action` looks at the risk before missing evidence raises it to 0.50. That did no harm while such a question could only be a challenge. The shared tests excuse `behaviour_incomplete`, because a normal full allow may tell it once.
- **Fix**: the rule is written out (`typed_answers` in the orchestrator), with a test that looks at the session itself.
- **Lesson**: as in P-117. And a new way to an ALLOW has to be checked against every rule that was written when that ALLOW couldn't happen.

## P-119: In the quickstart's own form the question overtook the last keys
- **Status**: Fixed in issue 56, before the merge (verified by "a form that stays on the page" in `sdk/tests/browser.test.ts`, which failed first in both browsers).
- **Found**: 2026-12-28, by the review of PR 63: in 4 of 8 tries, and a first visit became two devices in 10 of 10.
- **Cause**: at a `submit` event the page code sent everything at once and forgot it, in case the page goes away. `flush()` then found nothing to wait for. When that batch wasn't taken, it was lost.
- **Fix**: a batch is kept until it was taken, however it was sent, and `flush()` waits for all of them. A form that the page handles itself isn't a page that goes away.
- **Lesson**: no test had the form that the quickstart shows. An example needs a test of its order, not only of its result.
- **Found beside it**, the same day: on GitHub a test of a leaving page timed out once after 30 s, in Firefox, on the branch of issue 57. `flush()` itself always ended within its half second, also in a page that is leaving (tested in both browsers). But a request that never got an answer
  held up every batch after it, until the browser gave up. It ends after 10 seconds now and is sent again (`sdk/tests/limits.test.ts`, failed first). *The time-out itself, likely but not proven*: a browser's remote control may give no answer for a leaving page. We saw that in Chromium; Firefox didn't hang in 197 tries.
  The tests now wait 2 seconds at most for such a page and look at what reached the server.
- **And in the second review**: a batch whose answer got lost came again and counted twice, so honest typing could look like `unusual_mouse`. It has a number of its own now (`sdk/tests/visit.test.ts`, failed first). On a marked PIN pad only the click stayed in the page; the move before it told the digit (`sdk/tests/browser.test.ts`, failed first).

## P-118: A visitor could turn Sentinel's refusal into a yes
- **Status**: Fixed in issue 56, before the merge (verified by `sdk/tests/rules.test.ts`, by `sdk/tests/engine/engine.test.ts` with the real engine, and by `test_a_broken_body_is_the_senders_mistake_not_ours`; they failed first, except those with the real engine, which came after the fix).
- **Found**: 2026-12-28, by the review of PR 63. Only actions with the rule `go_on` were open.
- **What we saw**: lists nested 3,000 deep in a value from the page gave error 500, and 10,000 deep the question could not even be written. Both counted as "Sentinel is away", so the rule `go_on` counted. The same with a question that waited behind the visitor's own big batches.
- **Cause**: (1) everything that wasn't a 4xx counted as an outage; (2) the engine answered 500 at `/v1` for a body it can't read, because the library raises another class of error than the one we caught. The old addresses answered 422 already.
- **Fix**: only what a visitor can't cause is an outage (D-103). The engine answers 422 `unreadable`. The page's address takes no larger batches than the page sends.
- **The second review found two more ways**, also fixed: load by the same person's other visits (30 large batches: `go_on` 4 of 4), and a real, stolen code while the own queue was full. The limits and what is left: D-103.
- **And a third, found by our own test on GitHub**, whose faster machine used up the app's 50 questions a second: Sentinel then says `too_many`, we counted that as the app's side, and a stolen code was enough, 5 of 6 on the laptop. Now it is held. A test that fails on another machine isn't always the test's fault.
- **The third review found a price of the new limits**: an app's own storage that hung for a moment kept its share for ever. After 14 such batches everybody got 429 until a restart, and the log said nothing. Each call to the storage has an end now, and the log names the limit (`sdk/tests/visit.test.ts`, failed first). A limit needs a way back for every way out, also for work that never ends.
- **Lesson**: "when in doubt it is an outage" is an open door as soon as an outage opens doors. Ask of each error who can cause it.

## P-117: The page code would have dropped every second mouse move
- **Status**: Fixed in issue 56, before the first push (verified by `sdk/tests/limits.test.ts`, two of whose tests failed first).
- **Found**: 2026-12-28, by the agent, breaking its own guards one at a time: without the limit of 60 moves a second no test failed.
- **Cause**: a browser gives one move per frame, about every 16.6 ms, a little early or late. A limit of "not before 16.7 ms" drops the early ones: 41 of 60 were left. On real browsers nobody would have noticed, only that the mouse looks jerky to the engine.
- **Fix**: the limit counts the places of 60 moves a second and lets each come up to 2 ms early. Tested with exact times, because a real browser on a 60 Hz screen can't go faster.
- **Lesson**: a guard that no test misses isn't tested. Looking for the reason found the real fault beside it.

## P-116: In Firefox a one-time code counted as an ordinary field
- **Status**: Fixed in issue 56, before the first push (verified by `secret field once` in `sdk/tests/browser.test.ts`, which failed first in Firefox).
- **Found**: 2026-12-28, by the test in a real Firefox. The same test passed in Chromium.
- **What we saw**: for a field with `autocomplete="one-time-code"` the new page code sent the kind of each key: letter, digit, and so on. Never which key.
- **Cause**: it read `field.autocomplete`. Firefox gives an empty text there for words it doesn't know, and it doesn't know this one.
- **Fix**: it reads the attribute as it was written, in capitals too.
- **Lesson**: as in P-032: one browser says nothing about the other. What a browser tells about a page isn't always what the page says.

## P-115: npm crashed while it installed the tools of the ready-made code
- **Status**: Fixed in issue 56 (`npm ci` in `sdk/` works, on GitHub too: the check "SDK").
- **Found**: 2026-12-28, by the agent, with npm 10.9.9: "Cannot read properties of null (reading 'edgesOut')".
- **Cause**: a fault in npm, while it works out packages that the test tool `vitest` could use but doesn't need.
- **Fix**: `legacy-peer-deps=true` in `sdk/.npmrc`, which skips that step. No package is missing by it.
- **Lesson**: after a failed install, `npx tsc` fetches a stranger's package of that name. `npx --no-install tsc` only runs what is there.

## P-113: What a robot did after a late lift was forgotten once
- **Status**: Fixed in issue 54, before any merge (verified by `test_what_comes_after_a_late_lift_counts` in `engine/tests/test_lifts.py`, which failed first).
- **Found**: 2026-12-28, by the reviewer of PR 64.
- **What we saw**: a block whose hour was over, one question, then the lift, then a robot's line. The next question said ALLOW; only a second line blocked.
- **Cause**: a batch looked for a lift only while the session's last answer was BLOCK. The question in between had changed that, so the next question started the session over, with the new line in it.
- **Fix**: the session notes that it was blocked, and only a lift takes that away.

## P-112: A proof that a lift had ended came back when its report was sent again
- **Status**: Fixed in issue 54, before any merge (verified by `test_a_proof_from_before_the_lift_that_is_sent_again_stays_ended` in `engine/tests/test_lifts.py` and `test_a_proof_sent_again_is_as_old_as_at_its_first_try` in `engine/tests/v1/test_full_allow.py`; 8 cases failed first).
- **Found**: 2026-12-28, by the reviewer of PR 53.
- **What we saw**: a proof whose saving got no answer is taken back, and the app sends the report again (P-109). It then counted from the moment of the repeat, up to 30 minutes after the user typed the code. And after a block and a lift, the repeat made the old proof count, although
  D-086 says that it stays ended.
- **Cause**: the note about a report that was taken back said only that there was one, not from when.
- **Fix**: the note holds the time of the first try and the session's lift at that time.
- **The first fix was not enough** (found by the reviewer of PR 64): the note was written only when the change itself failed. With Postgres away from the start (503), or a report during the block (409), there was none, and after the lift the old code opened an unproven phone.
  Now every error of a proof report leaves the note. It also says whether a change was taken back: else a repeat that fails would renew a proof that had already counted. Shown by `test_a_proof_whose_first_report_failed_anywhere_stays_ended_after_a_lift` and
  `test_a_proof_that_counted_is_not_renewed_by_a_repeat_that_fails`, where each Postgres call of the report fails in turn.
- **The second fix was not enough either** (found by the second review of PR 64): the note lasted 30 minutes and a block can be lifted for 24 hours; and a 429, which a stranger can cause with many wrong logins, left none. Now every report is noted when it comes and not when it fails, for as long as the session
  lasts. `test_a_proof_stays_ended_wherever_its_first_report_failed` lets every call to Redis and Postgres fail in turn, in three ways.
- **And the third had a race** (found by the third review): the note was read before the session's lock. A repeat that crossed the first copy, whose answer from Postgres got lost, answered 204 without the change, and the login or proof was gone for good. The note is read again under the lock now
  (`test_a_repeat_that_crosses_a_report_whose_answer_gets_lost_brings_the_change`, both cases failed first).
- **Lesson**: P-109 and the lift were each right alone. Two branches that both change what a session remembers have to be tested together. And patching one exit after the other took three rounds: write down every exit first, then look for a rule that needs none of them.

## P-111: The case page asked again and again without a pause, in its tests
- **Status**: Fixed in issue 54 (verified by `auditor/dashboard/tests/case.test.tsx`, which hung for its whole 5 seconds before).
- **Found**: 2026-12-28, by the agent of issue 54, when the page's old tests stopped answering after its own change.
- **Cause**: the page now stored a new object with every answer, so every answer drew it again. The tests' stand-in for the router is a new one at each drawing, which makes the page ask at once instead of after 2 seconds. In the real app the router stays the same,
  so there it would only have drawn itself every 2 seconds for nothing.
- **Fix**: an answer that says the same as the last one changes nothing.

## P-109: A report could be confirmed without its effect
- **Status**: Fixed in issue 52, before the merge (verified by `test_a_report_whose_saving_got_no_answer_works_when_sent_again` in `engine/tests/v1/test_full_allow.py`, which failed first).
- **Found**: 2026-12-28, by the second review of PR 53.
- **What we saw**: Postgres kept a report, but its answer got lost on the way. The engine put the session back and told the app to try again, as it should. The same report then got a 204, because it was there already, and the login or the proof was
  still missing in the session. Sending it again never helped.
- **Fix**: a note in Redis says that this report was taken back. Sent again, it brings its change, once.
- **Lesson**: "no answer" from a database is not "it didn't happen". A test that only refuses to save can't show that; one has to save and then lose the answer.

## P-108: A small action could clean the evidence for a big one
- **Status**: Fixed in issue 52, before the merge (verified by `engine/tests/v1/test_full_allow.py`).
- **Found**: 2026-12-28, by the reviewer of PR 53, reading the code; the agent of issue 52 then found five more of the same kind.
- **What we saw**: a thief with the password and the mailbox. The email code opens only "change language", as planned, and the device stays unknown. But on a device that is already known, the code or its allow also removed strange typing and a jump of
  the cursor, moved the last place, ended the mode with lower limits, raised trust and taught the typing models. After that "withdraw" had less against it than before. An allow of the relaxed level did a part of the same. And the auditor took the
  small allow as proof for a login that never got one.
- **Also found by the reviewer**: a login didn't notice a strict device; silence after a login was not noticed; a proof counted although its report could not be saved.
- **Found in the second review** (`f0978d9`): one sign was still lost. Typing that could not be read, from before the login, was dropped when an email code gave the session its user. The test compared only sessions that start with a user; now it also
  compares those that don't.
- **Cause**: M1 had one kind of proof and one limit, so "allowed" meant "allowed for everything". The contract changed that, and only the obvious places were changed with it.
- **Fix**: one function says whether an allow would have been one for every action. Everything that grows or forgets asks it.
- **Lesson**: when a word gets a second meaning, look at every place that uses it. And test the rule (never milder), not only the cases we thought of.

## P-107: Logins with invented names can fill the auditor's queue
- **Status**: Fixed in issues 52 and 55 (verified by `auditor/api/tests/test_too_many.py`).
- **Found**: 2026-12-28, by the agent of issue 52, after the coordinator asked how large it is. Tested with fixed answers instead of a model.
- **What we saw**: anybody can try to log in with invented names, without an account. An app may ask 50 questions a second, so 3,000 a minute, and each is a challenge that needs a review. The model was asked for only 5 a minute, because `/v1` gives
  all of them one name. But the auditor first looked at each record to see whether a code was typed, 57 ms each: a case behind 3,000 of them waited 172 seconds, with one auditor.
- **Fixed**: nobody can type a code for a name that isn't there, so the auditor doesn't look. The same case now waits 0.9 seconds. Test: `test_logins_with_unknown_names_share_the_limit_of_one_user` in `auditor/api/tests/test_first_login.py`.
- **What was left after issue 52**: 5 of up to 3,000 a minute are reviewed, and the rest stayed in the queue for good.
- **Fixed in issue 55** (D-122): of one user at most 300 of a kind wait, those with the highest risk. The rest becomes one case for a person that says how many there were; none is cleared. After 24 hours a record ends too. With 3,000 records in the test: 300 wait, 1 case, 2,699 `NOT_REVIEWED`.
- **What stays**: an attack that was refused like the flood, with the same risk, can be among those that nobody reviewed. What was let in keeps its place (P-134). The app's own limit on logins helps most (M2b).
- **Lesson**: a limit on the expensive step isn't a limit on the queue in front of it.

## P-106: A test key in `.env` would have replaced the first app's real key
- **Status**: Fixed in issue 52, before it could happen (verified by `test_the_key_in_the_settings_is_never_changed_silently` in `engine/tests/test_app_keys.py`, which failed first).
- **Found**: 2026-12-28, by the agent of issue 52, while merging the fix of P-104 with the new test keys. Neither branch had the problem alone.
- **What we saw**: the start took the test key for a new key of the first app and revoked the real one. Every login of that app would have got the fixed answer of a test key.
- **Fix**: a test key there changes nothing, and `migrate` prints a warning.
- **Lesson**: when two branches meet, read what each new kind of thing does in the other's rules. The merge itself had no conflict there.

## P-104: A key in `.env` could stop the first app without a word
- **Status**: Fixed in issue 44, before the merge (verified by `test_the_key_in_the_settings_is_never_changed_silently` and `test_the_key_in_the_settings_in_every_order` in `engine/tests/test_app_keys.py`).
- **Found**: 2026-12-28, by the review of PR 51, from reading; confirmed with a test.
- **What we saw**: with the key of another app in `.env`, the start revoked the first app's key and said nothing. The same with a key that was revoked before: the working one stopped too.
- **Cause**: the database function first revoked every other key, and only then looked whether the new one could take their place.
- **Fix**: it looks first. A key that can't be the first app's changes nothing, and there is a warning, also when a new key replaces the old one.
- **Not complete at first**: the second review found one more order. A key made by the command and then put in `.env` went on working after another key replaced it there, because only
  keys that `.env` itself had brought were ended. For somebody who replaces a leaked key, that is the worst case. Now the key counts as one of `.env` from then on, and a test goes through all
  11,110 orders of up to four steps.
- **Lesson**: check that the new one works before the old one goes, also when it is only one line of settings. When a small function depends on the order of things, test every order, not the ones that were reported.

## P-103: Thirty requests that never ended stopped a whole app
- **Status**: Fixed in issue 44, before the merge (verified by `test_bodies_that_never_end_do_not_stop_their_own_app` in `engine/tests/test_apps.py` and, over real connections, by `attacks/security/test_two_apps.py`).
- **Found**: 2026-12-28, by the review of PR 51, with 30 connections that never finished their body. The app's next login got no answer in 15 seconds; other apps were fine.
- **Cause**: a request took one of its app's 30 places when its key was checked, and only then waited for its body. Nothing ended that wait.
- **Fix**: the place is taken when the whole body is there, because only then is a thread used. A body has 10 seconds, then the answer is 408 and the connection is closed.
- **Lesson**: a limit that protects others can be filled on purpose. Take a scarce place as late as possible, and never while waiting for the other side.

## P-102: A proof in one app could have cleared the login of another app's user
- **Status**: Fixed in issue 44, before the two changes ever ran together (verified by `test_a_proof_in_another_app_does_not_clear_a_login` in `auditor/api/tests/test_apps.py`).
- **Found**: 2026-12-28, by the agent of issue 44, reading issue 45's database function while merging its branch.
- **What we saw**: `auditor.new_device_proven` looks for records with the same session and user name. It runs as the owner of the tables, so the new rule in Postgres
  doesn't hold for it. Session names are made by the engine, so a real mix-up would need an old record with an ID that an app chose.
- **Cause**: two issues written side by side; each was right alone.
- **Fix**: the function compares the app too, and so does `auditor.block_reason`, where a mix-up needs a wrong row first (`0014_app_on_every_row.sql`).
- **Lesson**: a function that runs with the owner's rights is outside the second check. Each one has to compare the app itself, and a merge is the moment to look for them.

## P-101: An app could start any number of sessions
- **Status**: Fixed in issue 44 (verified by `engine/tests/test_apps.py` and `attacks/security/test_two_apps.py`). The number is chosen, not measured.
- **Found**: known since issue 21 (D-064) and left for M2a.
- **What we saw**: batches and questions had a limit per second, `POST /sessions` had none.
- **Fix**: 20 new sessions a second for each app, which the admin can change. On the attack copy one app's 600 tries within 0.9 seconds started 34 sessions, and another app's slowest batch meanwhile took 0.06 seconds.
- **What stays**: a login may get a 429 when more than 20 people log in within the same second. The app tries again a second later. An app with more users needs a higher limit.
- **Lesson**: a limit belongs to whoever can cause the load. Per user it would let a stranger use up the owner's logins.

## P-098: The auditor wasn't told why the engine blocked
- **Status**: Fixed (verified by `auditor/api/tests/test_block_reason.py`, `eval/auditor/tests/test_signs.py` and `test_the_auditor_can_ask_why_this_record_blocked` in `engine/tests/test_blocks.py`).
  What a real model makes of the reason is not tested: no key.
- **Found**: 2026-12-28, by the agent of issue 45, reading the engine for its words. The agent of issue 43 saw it in the output of PRIV-9's attack test.
- **What we saw**: a block for a robot's mouse line, or for strikes, saves its reason in `engine.blocks` only. Its record can hold `unknown_device` and a risk of 1, so the review saw a BLOCK and nothing that explained it.
  Two blocks of one session with different reasons had exactly the same signs.
- **Cause**: issue 22 put the reason with the block, on the engine's chain. The auditor was built on the other one and may not read the blocks.
- **Fix**: agent, issue 45 (D-074): the database tells the auditor the reason of the block that was saved with this record, and the model gets it in our own words, or "not known".
- **Lesson**: comparing two lists of words shows what is unknown, not what never arrives. That needs a record of the real engine, followed to the model's input.

## P-096: The auditor didn't know 9 of the engine's 23 words, and every first login cost a model call
- **Status**: Fixed (verified by `eval/auditor/tests/test_signs.py` and `auditor/api/tests/test_first_login.py`, `6afcf92`). What a real model makes of the explanations is not tested: no key.
- **Found**: 2026-12-28, by the coordinator, when both chains came together; the agent of issue 45 counted the words.
- **What we saw**: `unknown_device`, `strict_device`, `unreadable_typing`, `no_input`, `mouse_jump`, `damaged_model`, `storage_unreachable`, `error_rate_high` and `error_rate_low` reached the model without a word of what they
  mean. The issue named four of them. The last two are older than M1. On 61 records that the engine wrote for ordinary use, 19 were reviewed, 6 of them for a first login that a code had settled.
- **Cause**: M1's engine and M1b's auditor were built side by side, and nothing compared them. The words were a list in a prompt, written from memory.
- **Fix**: agent, issue 45 (D-074): one list, a test that reads the engine's code, and a first login that was proven is cleared.
  The review of PR 49 found that this went too far: with a stolen code, five withdrawals of a program that only clicks were cleared too. Now only the login is, and the case no longer claims in which session the code was typed.
- **How we know it's fixed**: the test fails for a word added, renamed or removed on one side. On the same 61 records 14 are reviewed, and none of them is the login on a new device.
- **Lesson**: the issue asked for a rule about `unknown_device`. Real records showed that a phone also has clicks without movement, before and after the code. Look at real records before writing the rule.

## P-093: An attack test of the auditor didn't run on the joined code, and nothing said so
- **Status**: Fixed (issue 43; `test_priv09_what_the_ai_gets` passes on `d0949fa`, and fails when a name is slipped into the model's text).
- **Found**: 2026-12-28, by the agent of issue 43, counting the test files: 22, where the attack study of issue 25 had 21.
- **What we saw**: the test asked without a key and made up its session's ID, so the engine refused it. Its setup also used clicks without movement, which no longer block alone, and line breaks in
  the browser's name, which the engine refuses.
- **Cause**: the test was written on the auditor's chain, where the engine was still the old one. The merge had no conflict there, and the checks on GitHub don't run the attack tests.
- **Fix**: the test starts a session like the others and uses the straight line that the engine blocks.
- **Lesson**: after joining two chains, compare the list of test files with the list of results, not only the results with what was expected.

## P-076: Quiet records that a policy forbids were never reviewed
- **Status**: Fixed (verified by `eval/auditor/tests/test_quiet_records.py` and `auditor/api/tests/test_quiet_records.py` on `f0bf7eb`). The recommendation of a real model is not tested: no key.
- **Found**: 2026-12-28, by the reviewer session of PR 36. `v2.1` does the same (read, not run).
- **What we saw**: a payment from a sanctioned country, or $60,000 approved by a treasurer, was `CLEARED` when the engine found the session quiet. In 105,840 made-up quiet records, a policy
  forbids 68,304, and all of them were cleared. In the cases it was 2 of 156.
- **Cause**: triage looked at the engine's risk and signs only, and they are about behaviour, not about what is done. A missing risk counted as 0. The test of the policy search
  skipped cleared records, so "every policy was found" hid them.
- **Fix**: agent, issue 37 (D-072): only a customer's record in an ordinary situation is cleared; a missing or strange fact means a review; the same for records too large for a model.
  The search test now counts a wrongly cleared record as a miss.
- **How we know it's fixed**: 0 of the 68,304 are cleared. On the local stack, by hand: a quiet record from Iran and a $60,000 approval wait for a person (no key), an ordinary one is cleared.
- **After the review of PR 39**: with the first fix, 5 quiet records of a member of staff in a minute held back the same user's block, because they now count towards the limit.
  Blocks have a limit of their own since then (`test_the_limit_of_other_records_does_not_hold_back_a_block`). A negative risk or age was cleared, and is now reviewed.
- **Lesson**: a check that skips something has to count what it skipped. Sending more into a queue also changes who waits in it.

## P-059: The text of an error could reach the analyst as the reason
- **Status**: Fixed (verified by `test_a_form_that_groq_refuses_is_an_answer_thrown_away` and `test_the_text_of_an_error_stays_out_of_the_case`). Never seen from Groq itself: no key.
- **Found**: 2026-12-28, by the reviewer session of PR 35, with a small local server that answers 400.
- **What we saw**: when Groq refuses what the model wrote, the review failed 3 times with the same model, and the error's text, which can quote the model, became the
  reason the analyst reads. The measuring tool didn't save such a review, so it would have looked missing instead of wrong.
- **Cause**: every error was taken for a failure of the service.
- **Fix**: agent, issue 27: a refused form counts as an answer thrown away, so the larger model is asked, then a person. The measuring tool saves it as `refused`. For any other
  error, the case shows only its kind, such as `BadRequestError (400)`.
- **Limit**: Groq doesn't document all fields of this error. It is recognised by its message or by `failed_generation`; one in another form is still tried 3 times, then a person.
- **Lesson**: an error's text is outside text too.

## P-058: The rule "BLOCK, no exceptions" was never shown for a lone impossible journey
- **Status**: Fixed (verified by `test_every_policy_that_decides_another_record_is_found`, run by hand with the real embedding model on 2026-12-28 on `b9b4a2d`).
- **Found**: 2026-12-28, by the reviewer session of PR 35, with 2,112 records that aren't the cases.
- **What we saw**: TREASURY-11 blocks a risk over 0.85 with `impossible_travel`. The search for that sign found BIO-04 and EXEC-01 first, and the limit of 2 cut TREASURY-11 off.
  In our own 145,800 combinations, 258,870 of 269,190 deciding policies were found; all 10,320 misses were this one.
- **Cause**: no search term said that the risk is high. The two cases with this rule and `impossible_travel` also have a typing sign, whose term finds it, so "24 of 24" hid the gap (P-057).
- **Fix**: agent, issue 27: a risk over 0.7 with one of the three signs that policies name gets a search term of its own. The limit stays 2. Now 269,190 of 269,190, with 7.6 of 12
  policies shown on average.
- **Limit**: the combinations use the names of actions that the policies use, and check only policies that forbid. Whether a policy that permits is found isn't checked. GitHub skips the test.
- **Lesson**: measure a search on other records than those it was built on.

## P-057: The policy search missed the rule about sanctioned countries
- **Status**: Fixed for sanctioned countries; a second gap was found in the review, P-058 (verified by `eval/auditor/tests/test_policy_search.py`, run by hand with the real embedding model on 2026-12-28).
- **Found**: 2026-12-28, agent, while replacing the model's search terms by facts in issue 27.
- **What we saw**: the search takes the nearest policy per term. For "access from country SY" that is EXEC-01 about travelling, and AML-03, which blocks Syria, comes second.
  In the cases of `eval/auditor/`, a policy decides 24 times (nine different policies). With terms made from facts, the search found it 16 times.
- **Cause**: one policy per term, unchanged since `v2.1`. How often it missed one with a model's search terms was never measured.
- **Fix**: agent, issue 27: two per term. Then it was found all 24 times, with 6.4 of 12 policies shown on average instead of 3.3.
- **Limit**: the 24 of 24 proves little, because the limit of 2 was chosen on the same cases. The list of details and the prompt's rules were shaped on them too
  (D-070). The test needs the embedding model, so GitHub skips it.
- **Lesson**: a search in front of a model needs a test of its own. A wrong answer would have looked like the model's fault.

## P-056: An answer that contradicts itself was read as ALLOW
- **Status**: Fixed (verified by `test_an_answer_in_another_form_is_thrown_away`).
- **Found**: 2026-12-28, in the review of issue 24's code.
- **What we saw**: `{"decision": "ALLOW", "verdict": "BLOCK"}` counted as ALLOW.
- **Cause**: `verdict` was accepted as another name for `decision`, but only when `decision` was missing, and unknown keys were ignored.
- **Fix**: agent, issue 27: exactly the three agreed keys, or the answer is thrown away.
- **Lesson**: being generous about the form of an answer means choosing between its parts.

## P-050: One simple rule was right in 81% of the auditor's cases
- **Status**: Fixed (verified by `eval/auditor/tests/test_cases.py::test_no_simple_rule_gives_the_labels_away`).
- **Found**: 2026-12-27, by the reviewer session of PR 32.
- **What we saw**: "BLOCK when there is no second proof" agreed with 93 of the 115 labels. All 16 customers were attackers, so nothing showed whether a
  review locks out honest customers.
- **Cause**: the agent wrote the honest people as careful ones, and tested only that the engine's decision doesn't give the label away.
- **Fix**: agent, PR 32: 27 honest customers and staff, 25 of all honest cases without a second proof, 3 attackers with one. No label was changed. The rule now gets
  103 of 156 (66%), eight simple rules are held at 70% or less, and the report shows the strongest ones.
- **Second look**: the second review found a rule of two facts, "no second proof and no history in the record", that got 112 of 145 (77%). The cases lacked thieves in
  accounts with a long history, which the thief inherits, and honest newcomers without one. With 6 and 5 of them it gets 112 of 156 (72%), and is shown as the number to beat.
- **Lesson**: before a score is believed, look what a rule of one line gets.

## P-049: Answers of different models could mix in one measurement
- **Status**: Fixed (verified by `test_answers_of_different_models_never_mix` and `test_answers_of_different_models_get_columns_of_their_own`).
- **Found**: 2026-12-27, by the reviewer session of PR 32, before any real measurement.
- **What we saw**: with the two stand-in models swapped, the tool asked nothing and showed the first run's answers as the new result.
- **Cause**: the file's name held the new models but not which model each replaced. The report also put two files of one version into one column.
- **Fix**: agent, PR 32: the name holds both, and the report has a column per version, commit and choice of models.
- **Lesson**: a saved answer needs everything that produced it in its key.

## P-047: The same record gives the model a different prompt after a restart
- **Status**: Fixed (verified by `test_the_same_record_gives_the_same_request_after_a_restart`).
- **Found**: 2026-12-27, agent, while making runs repeatable for issue 26.
- **What we saw**: the policies found are put through a Python `set` (`auditor/api/agents/intel.py:29`), whose order for texts changes at every
  start. Three starts gave three orders of the same three policies. Whether that changes an answer is not measured.
- **Fix**: agent, issue 27: the policies are always shown in the order of their numbers. For older versions the measuring tool fixes the order per run, so that five runs see different orders and can be repeated.
- **Lesson**: "the same input" has to be checked where the model gets it.

## P-078: An honest person could cause a BLOCK with the mouse
- **Status**: Fixed in issue 42 for the two cases below (D-073). Rarer lines are P-091.
- **Found**: 2026-12-28, agent, looking through all reasons for a BLOCK after P-077.
- **What we saw** (`engine/tests/replay/visits.py honest`, `d5e4bb2` and again `752db15`, made-up events, on a known device):
  - 2 clicks without movement (Enter on a button, or taps) and one jump of the cursor in the same login: BLOCK. Either alone: CHALLENGE. A jump can come from a page that hung, a
    remote desktop, or Windows moving the cursor to a button.
  - The cursor pushed 350 pixels or more along the edge of the screen: 15 of 15 BLOCK, because the line is perfectly straight. If it moves sideways by a pixel: 0 of 15.
- **Cause**: the rules ask "can a hand do this?", and forget what a screen, a keyboard or another program adds. Both rules are older than issue 23 (D-065 and the straight line of `v2.1`).
- **How bad**: that login ended and the device was strict for 24 hours. The next login got in with one code, so it was no lockout for good, unless the person did it again.
- **Fix**: the pair asks for proof, and a line that stays within 3 pixels of level or upright is no longer judged by its straightness alone.
- **How we know it's fixed**: the same script: the pair C for 2 to 5 clicks, the edge 15 of 15 ALLOW. Tests in `engine/tests/test_blocks.py` and `test_proof.py`.
- **Lesson**: ask for every rule that blocks "how could an honest person cause this?" before it ships.

## P-085: Two tests of an outage tested nothing in the whole run
- **Status**: Fixed in issue 25, before review ended.
- **Found**: 2026-12-28, agent: 2 of 714 tests failed in the one whole run. In groups all had passed.
- **What we saw**: Postgres was "away" in the test, and the engine answered 200.
- **Cause**: two new tests replaced a function on the shared database object. Undoing that leaves the old function on the object, where it hides
  the one later tests put on the class. The laptop was very busy at that moment, so it first looked like a time limit; the traceback showed the opposite.
- **Fix**: those tests change the class too.
- **Lesson**: P-053 again, only the whole run shows it. And read the traceback before blaming the load.

## P-088: Smaller faults the review of PR 41 found
- **Status**: Fixed in issue 25 (`engine/tests/test_part_down.py`).
- **Learning held the session's lock**: on a busy laptop a batch waited too long and got a 503. Learning now starts after the lock is released.
- **The limit of 20 sessions ended the one that began first**, also when it was the only one in use. Now the one unused for the longest time.
- **A session that was ended came back**, when a batch was just working on it. Now it gets a 404.
- **A damaged model was replaced silently**, and the typing wasn't judged. Now it asks for a proof first.
- **The second review found two more**: the list behind the limit ended 30 minutes after the last start, so with 20 sessions kept in use 20 more could be started, again and
  again (80 in its test). And a batch whose session ended just before it was locked got a 204, and left a session of nobody. Both fixed the same day.
- **Lesson**: a new rule ("at most 20") needs a test for the person it must not hit, not only for the one it stops.

## P-087: Questions that got no answer blocked the owner
- **Status**: Fixed in issue 25 (`test_a_question_that_ends_in_a_503_changes_nothing`).
- **Found**: 2026-12-28, by the review of PR 41: records could be read but not saved, as with a full disk. The same question six times gave six 503 and 9 strikes.
  When records worked again, the owner was blocked for an hour, and a proof was refused.
- **Cause**: the session with its strikes is saved before the record. When the record failed, the strikes stayed.
- **Fix**: they are put back. **Limit**: if Redis goes away at that same moment too, one strike can stay.
- **Lesson**: "no answer" must also mean "nothing happened". The tests looked only at the answers and the records, not at what stayed in the session.

## P-086: A test blamed Postgres for the time the processor needed
- **Status**: Fixed in issue 25.
- **Found**: 2026-12-28, agent: the test with 60 questions at once failed once on a busy laptop. Repeated with half a core: 2.4 seconds instead of under 1.
- **What we measured** (load 17 to 19): with a healthy Postgres the same crowd holds up another request as long: 0.6 to 1.5 seconds on one core, 1.0 to 3.1 on half a
  core. With a hanging one 0.4 to 0.9. All 360 questions to the healthy one got their normal answer, so no time limit was hit.
- **Fix**: the test compares with the healthy crowd, and counts how many questions really wait at Postgres (at most 5 of 60; 60 without the pause).
  The first new version compared times only, and still passed without the pause.
- **Lesson**: a time alone doesn't say what took it. Put the healthy case next to it, count what can be counted, and switch the fix off to see the test fail.

## P-083: One hanging call held up everyone, without end
- **Status**: Fixed in issue 25 (`engine/tests/test_part_down.py`, `attacks/security/test_part_down.py`).
- **Found**: PRIV-7, 2026-12-27. That a frozen part (not stopped, just silent) never let go: 2026-12-28, agent.
- **Cause**: the engine worked on one request at a time (blocking calls in `async` functions), and nothing limited how long Redis or an open
  Postgres connection may stay silent.
- **Fix**: each request has its own thread, every call has a time limit, and after a failed try the next ones fail at once for a second.
- **Lesson**: "stopped" is the kind failure: it answers at once. Test "silent" too (`docker pause`).

## P-082: Two requests of one session at once could undo each other
- **Status**: Fixed in issue 25 (ten tests in `engine/tests/test_part_down.py` that fail when the lock is switched off).
- **Found**: 2026-12-28, agents of issues 22, 23 and 25, reading the code. The audit had it as ML-1.
- **What could happen**: accepted keystrokes lost, a proof undone by a question of the same moment, one question judged twice, an ALLOW next to a BLOCK.
- **Cause**: the state was read before it was locked. It rarely showed, because the engine did one request at a time (P-083). Fixing only that would have made it real.
- **Fix**: one lock per session (D-068).
- **Lesson**: a slow design can hide a wrong one. Make it fast and the hidden bug comes out, so fix both together.

## P-081: Six failed reads each gave an ALLOW
- **Status**: Fixed in issue 25 (`engine/tests/test_part_down.py`: every call to Redis and Postgres fails once, and from then on).
- **Found**: 2026-12-28, agent, letting each read fail alone. PRIV-3 and ML-9 were two cases of it.
- **What we saw**: typing, mouse, last place, the kept answer and both typing models: when one of these reads failed, the question got an ALLOW.
  Batches that Redis refused were answered with 204, "kept". Someone who was blocked got a CHALLENGE while Redis was away.
- **Cause**: each storage function caught its own errors and returned "nothing there", which looks like a new user without bad signs.
- **Fix**: errors go up to one place that answers CHALLENGE or 503 (D-068).
- **Lesson**: "I couldn't look" and "I looked, there is nothing" must never be the same value.

## PRIV-8, PRIV-17, PRIV-18 and PRIV-26: Blocks hit the wrong one, or did not count
- **Status**: Fixed (verified by `engine/tests/test_blocks.py` and the attack study, `ca94817`, issue 22).
- **Found**: 2026-12-27, while M0 was built and by a code review before M1.
- **What we saw**: a BLOCK banned the user ID for 5 minutes, so whoever got blocked under someone's name locked that person out (PRIV-8). Skipping
  batch numbers should cost half a strike, but it was never saved (PRIV-17). A jump of the cursor could never be noticed (PRIV-18). A banned user could
  ask without limit, and each try wrote a BLOCK record for review (PRIV-26). A repeated question got its old answer and a second record.
- **Cause**: the ban was a Redis key with the user's ID. The half strike was added to a copy of the session that nobody saved. The mouse processor
  dropped every step over 8 px/ms, and the rule looked for more than 9.
- **Fix**: a block belongs to a session and is saved with its record; what follows the user's device asks for proof (D-057, D-065, P-062).
- **Limit**: someone logged in as the owner who also knows the name of the owner's device can make that device strict for 24 hours.
- **Lesson**: before punishing, ask who could have caused this, and who pays for it.

## P-073: Models a stranger had taught kept judging the owner after the update
- **Status**: Fixed in PR 40 (migration `0010`), verified by `engine/tests/test_update.py`.
- **Found**: 2026-12-28, by the review of PR 40.
- **What we saw**: the first version of PR 40 made devices start again, but kept the models. A model of 300 windows and more, all typed by a stranger, still judged. The owner
  then looks strange; a strange run is never learned; so the model never gets better and the owner needs a code again and again.
- **Cause**: the rule "only proven typing" was made for new data. Nobody asked what the old data was worth. All tests started with an empty database.
- **Fix**: `0010` sets all old models aside, in a table no service can read. Everybody starts again with their first proven session. *Price*: typing is judged again
  only after about 550 keys, and P-072 holds for everybody until then.
- **Lesson**: a new rule about what to trust needs an answer for everything stored under the old one, and a test that starts with an old database.

## P-074: One jump of the cursor cost the owner a code every 5 minutes
- **Status**: Fixed in PR 40, verified by `test_one_jump_of_the_cursor_costs_the_owner_one_code`.
- **Found**: 2026-12-28, by the review of PR 40.
- **What we saw**: a question every 2 minutes for an hour, one jump in the first minute (a page that was hidden, a second screen): 10 codes. Now 1. A jump every 10 minutes: 10 → 6. One
  every 2 minutes: 10 → 10, because each is a new one.
- **Cause**: a session keeps its worst mouse score. The proof answered the question, not the jump, so after 5 minutes the same old jump asked again.
- **Fix**: a proof makes the engine forget the jump. Strokes keep their score: a robot's line still blocks after a proof.
- **Lesson**: "the proof answers it" must also say for how long the question stays.

## P-077: An owner on a touch screen whose address changed was locked out of their own device
- **Status**: Fixed in PR 40 (`d5e4bb2`), verified by `test_an_owner_who_moved_is_never_blocked`.
- **Found**: 2026-12-28, by the second review of PR 40, by running it.
- **What we saw**: the owner proves a phone at home, then only taps from an address 3,000 miles away (mobile data, a VPN): 7 of 7 logins in 8 hours BLOCK. At 300 miles the first
  hour. Before issue 23 it was a CHALLENGE. Now every login gets a CHALLENGE, and ALLOW after the code.
- **Cause**: two signs that agree are a BLOCK (D-065). A tap always looks like a click without movement, and issue 23 made "impossible travel" work for the first time. So the owner had
  both signs in every login. A BLOCK comes before any code, a proof doesn't end one, and the last place moves only after an ALLOW, so nothing could end it.
- **Fix**: travel asks for proof and never counts towards a BLOCK. *Price*: a far-away stranger with a copied device number who clicks without movement gets CHALLENGE instead of BLOCK. Still no ALLOW.
- **Lesson**: P-075 asked "can the owner cause this sign?" for typing only. The question belongs to every *pair* of signs, and most of all when a sign that never worked is repaired.

## P-075: Typing could block the owner on a new device, and a stranger could move their last place
- **Status**: Fixed in PR 40, verified by `test_an_owner_who_types_strangely_on_a_new_device_is_never_blocked` and `test_a_copied_device_name_does_not_move_the_owner`.
- **Found**: 2026-12-28, when the rule of P-062 ("nothing in another session blocks the owner") was checked against PR 40.
- **What we saw**: on a device the user never used, strange typing gave a strike per question, so the fourth one was a BLOCK; with clicks made by Enter the first.
  The owner on a phone types differently. And someone with a copied device number could save a place far away: "impossible travel" plus clicks made by Enter then
  blocked the owner at home.
- **Cause**: typing was still treated as evidence against the person, although P-039 had shown how weak it is. The last place was saved after every ALLOW on a known device.
- **Fix**: typing asks for proof and never blocks. Travel counts towards a BLOCK only from a place that a session with its own proof saved; from any other it asks for proof.
  That was not enough: see P-077.
  *Price*: a typing bot on an unknown device is no longer blocked. It gets CHALLENGE for ever, and nothing it types is learned.
- **Lesson**: ask of every sign: can the owner cause it, and can someone else cause it for them?

## P-071: A bad typing score faded by the size of the batch
- **Status**: Fixed in issue 23 (`ea050d1`), verified by `test_a_score_fades_once` in `engine/tests/test_proof.py`, for 3 batch sizes.
- **Found**: 2026-12-27, by the agent of issue 19, reading the code; measured 2026-12-28 in issue 23. Older than M1.
- **What we saw**: a score of 1.0, then the same 200 keystrokes in 37 seconds. Fading once leaves 0.44. It left 0.00 in one batch, 0.03 in batches of 100 events, 0.40 in
  batches of 20 and 0.94 in batches of 2.
- **Cause**: every window of a batch faded the score again, from the time of the batch before. And in small batches most had no window, but moved that time on.
- **Fix**: the score has its own time, which moves only when a window is scored. Decisions no longer use this score: they count windows (P-039).
- **Lesson**: a client chooses the size of its batches, so nothing may depend on it.

## P-039: The typing model is too strict with its own user
- **Status**: Fixed for our one recording, in issue 23 (`ea050d1`). Whether it holds for other people is not known: M3 measures.
- **Found**: 2026-12-27, agent, comparing decisions before and after the fix of P-037.
- **What we saw**: one recorded person types the same text three times. As soon as their model has 50 windows, they get a CHALLENGE and
  then BLOCKs. On `v2.1` with large batches the first CHALLENGE comes in visit 2. With small batches it never comes, because PRIV-1
  had stopped the model: every action was allowed, those of a typing bot too. With both fixes it comes in visit 1, for small batches.
  All numbers: `specs/002-security-fixes/issues/19-learning/results.md`.
- **Cause**: the risk is the place of a score among the scores learned so far (`engine/core/models/keyboard.py`,
  `_compute_percentile_risk`). An ordinary window is above the middle half of the time, and a session keeps its highest one. The limit
  for ALLOW is 0.50. After a CHALLENGE nothing more is learned. Before issue 22, 3 strikes then were a BLOCK.
- **After issue 22**, the same person in the fixed sessions of `test_same_decisions.py`: `AAAAAACCCCCC CCCCCCCCCCCC ACCCCCCCCCCC`. No BLOCK, but
  29 of 36 questions still end in a CHALLENGE. The price: another typist or a bot on the owner's own device is no longer blocked either.
- **How strict**: in 40 cuts of the recording, the typing score alone lets its own user through in 18 (17 with the windows of `v2.1`).
- **Fix**: a single high score says nothing any more. Only 20 windows in a row at 0.75 or more count as strange, from 100 learned windows on (D-066). Rejected
  after measuring: "only the far tail counts", which noticed 3% of others.
- **How we know it's fixed**: the same person, three visits, whole recording, with the device proven before the first key: 36 of 36 ALLOW in batches of 6 and of 64 events, 9 of
  9 in batches of 512, and the model learns in every visit. In the guide's order (type, get asked, prove) the reviewer of PR 40 counted 2 questions of 72 with
  a strange-typing CHALLENGE, in visits 3 and 6; our own replay of that order had none. Two ways of cutting the same recording give two numbers: the margin is real but thin. Numbers and what got worse: `specs/002-security-fixes/issues/23-proof/results.md`. The longest strange run of the owner is 16 of 20.
- **Lesson**: a crash can hide a false alarm. After fixing it, look at who gets challenged, not only at the errors.

## P-041: Typing that gives no window is not judged
- **Status**: Fixed in issue 23 (`ea050d1`), verified by `engine/tests/test_proof.py`.
- **Found**: 2026-12-28, by the reviewer session of PR 33; measured again by the agent.
- **What we saw**: a bot that leaves out every 4th key up is allowed since issue 20. On an account with a trained model, 60 robotic keys per
  question, 6 questions:

  | What the bot sends | Before issue 20 (`eecc414`) | Now |
  |---|---|---|
  | All key ups | C B B B B B | C B B B B B |
  | Every 4th key up left out | B B B B B B | A A A A A A, risk 0.00 |
  | No typing, only a few mouse moves | A A A A A A | A A A A A A |

- **Cause**: a window counts only with 40 complete key presses of 50 (PRIV-23). The bot has 36 or 37, so there is no window and no score, and no
  score counts as no risk.
- **How bad**: it gives an attacker nothing new. Sending no typing at all gives the same ALLOW today, and did before.
- **Fix**: 50 keys that give no usable window ask for the app's proof, and so does a session without any event. One proof per session answers it, for people whose
  device causes it. Only mouse events on a known device stay an ALLOW, because a password manager looks the same; they earn no trust and teach nothing.
- **Lesson**: refusing to judge bad data is only safe when "not judged" is not the same as "fine".

## P-054: Bots get further since typing goes on between batches
- **Status**: Fixed in issue 23 (`ea050d1`), verified by `engine/tests/test_same_decisions.py`.
- **Found**: 2026-12-27, agent, comparing decisions before and after the fix of P-037; written down after the review of PR 30.
- **What we saw** in the fixed sessions, one letter per question (Allow, Challenge, Block), `v2.1` → now:
  - a bot on the account of the recorded person: `AAAAACCCC` → `AAAAAAAAA`. It is never challenged now;
  - 8 bots, each on a new account: `CACACACB` → `CAAAAAAA`. Their device is now saved as known.
- **Cause**: small batches give more windows. So the bot's own typing is learned faster as the owner's, and its risk falls. On a new account
  every question finds new typing, so the cold start asks only once, and no strikes add up. The holes behind it are older: PRIV-24, PRIV-35
  and learning from a stranger.
- **Fix**: nothing is learned and no device is saved without the app's proof, and an open run of strange windows is never learned. The bot on the person's account:
  `AACCCCCCC`, nothing learned. The 8 bots: `CCCCCCCC`, no device saved. **Left**: 2 ALLOWs **per session** for a bot at the owner's own
  device. One that logs in again before 145 keys is never stopped by typing: 64 of 64 sessions with 100 or 140 keys allowed, 0 of 64 with 300. It taught the model nothing.
- **Lesson**: a fix for genuine users helps attackers too, as long as the engine learns from everyone.

## P-062: The first fix of the lockout still let others block the owner
- **Status**: Fixed in PR 38 (`f68afc1`; verified by `test_sessions_that_name_the_owners_device_never_get_the_owner_blocked` and the attack test for PRIV-8)
- **Found**: 2026-12-28, by the review of PR 38, by running it. The last two ways below: by the agent, looking for more after the review.
- **What we saw**: the owner's next three logins were BLOCK after two sessions got blocked that named the owner's device, and after one that only
  skipped batch numbers 20 times (`9822a91`). Now: CHALLENGE.
- **Cause**: a new session started with the strikes of earlier ones on its device, and 3 strikes block. One of the PR's own tests even asked for that BLOCK,
  while the decision said "never a block". Two more ways to the same end: batches refused for the limit per user, which a stranger can use up, counted as
  skipped (4 strikes in the test, with the refusals forced; a real flood that refused 267 of 400 batches gave none); and Redis keeps 20 known devices and
  drops any of them, after which strange typing on the owner's own device could block.
- **Fix**: only a session's own strikes block it; those of earlier sessions ask for proof until they fade. Refused batches are no skipped ones. A device
  missing in Redis is looked up in Postgres. The guide's client no longer uses up a batch number without an answer (three short outages gave strikes).
- **Still open**: with Redis away a blocked session gets CHALLENGE instead of BLOCK (issue 25). What this entry left for issue 23 (typing that blocks, learning
  from everyone, a last place set by others) is closed there, P-075.
- **Found by the second review** (`a3e3c45`): strict put the session in mode CHALLENGE, which also lowers the limit for a BLOCK. On a device not known yet,
  strange typing of the owner was then a BLOCK at the first question instead of a CHALLENGE. Strict no longer changes the session
  (`test_strict_does_not_lower_the_limit_for_a_block`).
- **Lesson**: write the rule ("nothing in another session blocks the owner") as a test, not only the cases one thought of.

## P-061: The new rule for cursor jumps took a real person for a robot
- **Status**: Fixed before the PR (verified by `test_the_recorded_person_never_jumps`)
- **Found**: 2026-12-28, agent, by the test with the developer's own mouse recording.
- **What we saw**: over 160 "jumps" in one recording, up to 3,093 pixels in 0 ms.
- **Cause**: a touchpad reports a tap and the next touch, somewhere else, with one and the same time. The limit (120 px/ms) had been chosen from
  the steps that have a duration, so these were missed.
- **Fix**: a step right after a click with the same time has no speed and is not judged.
- **Limit**: a script that gives its jump the time of its last click isn't noticed by this rule.
- **Lesson**: try a rule on a real recording before believing a number taken from it.

## P-040: The first fix of issue 24 still guessed some answers, and two of its attack tests proved too little
- **Status**: Fixed in PR 31 (verified by `test_nothing_is_guessed_from_part_of_an_answer`, `login-limit.test.ts`, `records.test.ts`, and by
  running the attack tests with a stand-in AI that fails or can't be read: they fail now)
- **Found**: 2026-12-27, by the review of PR 31, by running it.
- **What we saw**: an answer that only quoted `{"decision":"ALLOW"}` from the record and then said BLOCK was stored as "recommends ALLOW". The
  attack tests for PRIV-29 and PRIV-32 also passed when no real review happened. Every login handed out a mark that gave 3 more
  guesses at any account. One old waiting block fell off the list behind 25 newer cases.
- **Cause**: LangChain's `JsonOutputParser` also takes JSON from the middle of a text, or JSON that was cut off; our tests only had text without
  any JSON. The attack tests counted steps and any stored result. The mark named a browser, not an account.
- **Fix**: `read_answer` in `auditor/api/agents/judge.py` reads the whole answer or nothing; the tests ask for the exact results; the
  mark is signed for one account; blocks come first in the list, with the total.
- **Lesson**: run a changed test once against something broken. If it still passes, it proves nothing.

## P-010: The ML service had no authentication
- **Status**: Fixed (verified by tests and the attack study, `8d48b77`, issue 21). From the audit; shown by running it (2026-12-27, `026b149`).
- **What we saw**: `engine/main.py` had no auth on any route, and CORS allowed every origin and header. Anyone who could reach the port could
  send events for any user: trigger a 5-minute ban, or feed their typing model bad data.
- **Fix**: an app key for everything but `/health`, no CORS rule, and sessions that the app starts for one user and one device (D-055, D-064).
- **How we know it's fixed**: `engine/tests/test_app_keys.py`; the 3 attack tests that failed pass. A stranger's 300 keystrokes teach the victim's
  model nothing.
- **Limit**: it closes the door for strangers. Whoever has the key can speak for every user of the app.

## PRIV-12: The caller chose the user, and an old answer fitted a new question
- **Status**: Fixed (verified by tests and the attack study, `8d48b77`, issue 21).
- **Found**: 2026-12-27, a code review before M1; real, high.
- **What we saw**: every request named its user freely, also in the middle of someone else's session. And a repeated `eval_id` returned an
  answer without looking at the question: an ALLOW for viewing a balance was given to a withdrawal.
- **Cause**: the engine stored only *that* an `eval_id` was answered, and then returned the session's **last** answer. So even the same question
  could get the answer of another one that came in between.
- **Fix**: a session has one owner; each answer is kept with a hash of its question (D-064).
- **How we know it's fixed**: `engine/tests/test_app_keys.py`, `attacks/security/test_priv12_repeated_question.py`.
- **Lesson**: "already answered" is only useful next to what was asked and what was said.

## P-051: After the update, not even `docker compose stop` worked
- **Status**: Explained, not changed.
- **Found**: 2026-12-28, agent, stopping a test database after adding `SENTINEL_APP_KEY` to `compose.yaml`.
- **What we saw**: every `docker compose` command, also `stop` and `down`, ended with "required variable SENTINEL_APP_KEY is missing".
- **Cause**: Compose fills in the whole file before it does anything, and an older `.env` lacks the new setting. The strict form is on purpose:
  without it the engine would get an empty key.
- **Fix**: `bash scripts/create-env.sh` adds what is missing and keeps the passwords. It also fills in a key that is there but empty. The message says so, and so does the top `README.md`.

## P-055: The guide's sample code turned a refusal into an ALLOW
- **Status**: Fixed (verified by `engine/tests/test_client_guide.py`, issue 21).
- **Found**: 2026-12-28, by the reviewer session of PR 34, who ran the guide's Python client.
- **What we saw**: the sample treated every error as "Sentinel is down" and then allowed harmless-looking actions. Since issue 21 the engine refuses
  more: another device, an ended session, a changed question. An app that copied the sample would have allowed exactly those.
- **Cause**: the sample was written when an error could only mean "down". The new refusals were added to the engine and to the table of codes,
  but not to the sample. Nothing ran it.
- **Fix**: a refusal is never an ALLOW. Only without an answer the app's own rule counts, and an action it doesn't list is held (D-034). The client also
  goes on in a new session when one ends. A test takes the code out of the guide and runs it.
- **Second look** (same reviewer): a broken answer, such as a proxy's web page with status 200, made the client crash. It gave no ALLOW, but the user
  saw an error. It is held now.
- **Lesson**: sample code gets copied, so it is product code. Run it in a test, also with answers the engine never gives.

## P-060: The settings script took a real password for an empty one
- **Status**: Fixed (verified by `test_create_env_keeps_passwords_that_really_are_change_me`, issue 21).
- **Found**: 2026-12-28, by the reviewer session of PR 34, before anyone ran it.
- **What we saw**: with an `.env` once copied from `.env.example` by hand, the database's password really is `change-me`. The script called it empty,
  stopped, and didn't add the new app key. Without that key no `docker compose` command works.
- **Cause**: the pattern for "no app key yet" (empty, or `change-me`) was used for passwords too, in the fix for an empty key.
- **Fix**: such a password is kept, with a warning. The script also writes a new file and renames it, so a full disk can't cut `.env` short.
- **Lesson**: a placeholder can be a real value once a database was made with it.

## P-053: The tests passed in three groups and failed in one run
- **Status**: Fixed (GitHub's "Engine tests" on PR 34, issue 21).
- **Found**: 2026-12-28, by the check on GitHub: 216 of 455 tests got 401. On the laptop, all 455 had passed in three separate runs.
- **Cause**: two test files import `tests.conftest`, the others `conftest`. Python takes these for two modules and runs the file twice, and each time
  it made a new app key. So the engine knew one key and the tests sent the other. In separate runs the two never met.
- **Fix**: the key is made once per run and kept in the environment, where the second loading finds it.
- **Lesson**: groups are fine for speed, but only one whole run shows what tests do to each other. Say in the PR which of the two was run.

## P-052: Tests that compare all of Redis failed when an entry ended meanwhile
- **Status**: Fixed (the tests of `test_bad_input.py` and `test_app_keys.py` pass together, issue 21).
- **Found**: 2026-12-28, agent: 33 tests of `test_bad_input.py` failed, others in each run.
- **Cause**: they read all of Redis before and after a request. Kept answers end after 60 seconds, and those of earlier tests ended in between. Before
  issue 21, a question without events left no kept answer, so it didn't show.
- **Fix**: each of these tests starts with an empty test database (Redis number 15, used by tests only).
- **Lesson**: a test that looks at everything must own everything it looks at.

## PRIV-6, 21, 22, 23, 25, 27, 28 and 30: Bad input was accepted, and typed keys were logged
- **Status**: Fixed in issue 20, except what is left of PRIV-22 and PRIV-30 (see Open).
- **Found**: 2026-12-27, while building M0 and in the attack study.
- **What we saw**: a hidden character made an audit record disappear, a nonsense date gave error 500 instead of a block, long texts filled Redis,
  a batch of 32,000 keys held up everyone, 50 keys that never came up counted as typing, a time in the future wiped a bad score, and every
  typed key was in the log.
- **Cause**: the API checked types only, not sizes, ranges or characters. The typing score faded by the client's clock. Debug output was left on.
- **Fix**: limits on everything that comes in, the engine's own clock, windows only from complete key presses, and no key in the log or in
  Redis (D-063).
- **How we know**: `engine/tests/test_bad_input.py` and `engine/tests/processors/test_keyboard_processor.py`; the attack tests before and after are in
  `attacks/security/RESULT.md`.
- **Lesson**: a type check is not an input check. Give every field a limit when it is added.

## P-037: Typing between two batches was lost after each full window
- **Status**: Fixed in issue 19. Closed.
- **Found**: 2026-12-27, by the reviewer session of PR 17.
- **What we saw**: the same 300 keystrokes gave 51 typing windows in 1 batch, and 6 in 150 batches of 2 keystrokes. With the
  small batches that the guide recommends, learning 50 windows took about 2,500 keystrokes instead of about 300.
- **Cause**: after a window, the events that waited were dropped, and the next batch started counting from zero.
- **Fix**: the session keeps what the next window needs: the times of the last 60 key presses, the keys that are still down, and the
  count. A key down whose key up got lost would now wait for the rest of the session and be paired with a later press, up to 74 seconds
  later in the recording. It is dropped after 50 keystrokes.
- **How we know**: `engine/tests/test_learning.py`: 51 windows with the same values for batches of 1, 2, 6, 99, 100 and 250 events.
  It changes decisions; `engine/tests/test_same_decisions.py` lists each one.
- **Lesson**: try a rule the way a client really sends its data, not only with one large batch.

## PRIV-1: The typing model stopped at exactly 50 windows
- **Status**: Fixed in issue 19, in a commit of its own (`47e216d`). Closed.
- **What we saw**: with exactly 50 windows learned, every later typing batch got error 500 and the model never learned again. With
  small batches 5 of 5 test users got stuck there, after 2,601 keystrokes.
- **Cause**: the score was compared with an estimate that gets its first value from window 51.
- **Fix**: an estimate without a value means "no data yet", and the raw score counts, as it does before window 50. A stuck model
  works again by itself.
- **How we know**: `engine/tests/test_learning.py`, with a model made by the code of `v2.1`, and the attack tests before and after.
- **Lesson**: "from 50 on" and "after 50" are different. Test the number itself, not only both sides of it.

## P-036: The auditor's test commands did not work on a new Fedora
- **Status**: Fixed (the new commands were run from a fresh clone: all 16 tests and the type check pass; issue 6).
- **Found**: 2026-12-27, agent, following `auditor/api/README.md` in a fresh clone.
- **What we saw**: `python3.13: command not found`. Fedora 45 comes with Python 3.15.
- **Cause**: the commands had only run where Python 3.13 was already installed.
- **Fix**: the README gets Python 3.13 with `uv`, as the engine's README does with 3.11.
- **Lesson**: "works from a fresh clone" also needs a computer without the tools.

## P-035: The documents promised things the code doesn't do
- **Status**: Fixed in issue 6. The version numbers are compared by `engine/tests/test_version.py`; the rest was compared by
  hand with the code or by running it, so it can drift again.
- **Found**: 2026-12-16 by the audit (D-1 to D-8); the rest 2026-12-27 by the agent, reading each document next to the code.
- **What we saw**, for example:
  - The risk was described as the highest of the weighted signals in one document and as their sum in another. It is the sum.
  - The engine gave three version numbers: 2.0.0, 2.1.0 and "v3.1".
  - Trust had three named stages that don't exist; there are two modes and a score. The typing signal counts fully after 15
    windows, not 50. `anomaly_vectors` was listed in the answer of `/evaluate`, which doesn't have it.
  - Speed and accuracy figures that nobody measured: "<5ms", "<200ms", "90% of traffic", "high fidelity".
  - The dashboard's arcs were said to show the speed of an attack. They only connect each place with one fixed point.
- **Cause**: no automatic check compared the documents with the code. Why each sentence was written is not known.
- **Fix**: each document now says what the code does; figures without a result in the repo are gone (P-001).
- **Lesson**: write what the code does, and let a test check what a test can check.

## P-034: The new Dashboard check let warnings through
- **Status**: Fixed (verified by `engine/tests/stack/test_checks.py`, and by planting an unused import: now it fails).
- **Found**: 2026-12-27, by the reviewer session of PR 16, planting an unused import and a missing dependency.
- **Cause**: ESLint ends without an error when it finds only warnings, and those two rules are warnings here.
- **Fix**: `--max-warnings 0`. The code had no warnings, so nothing else changed.
- **Lesson**: break each rule that a check is meant to hold, not only one test.

## P-033: The dashboard's tests passed only where the stack had run before
- **Status**: Fixed (verified by the check "Dashboard", which starts with a new Postgres on every run).
- **Found**: 2026-12-27, by the developer session of issue 15, running them on a new Postgres: 16 of 18 did not run.
- **What we saw**: the database refused the login `sentinel_dashboard`.
- **Cause**: only the stack's `migrate` step gave that login its password. The tests build their own tables, but relied on
  the password being there from an earlier start.
- **Fix**: the tests set it themselves, as the auditor's tests already did.
- **Lesson**: the same as P-031: a test that needs something set up must set it up, or say so.

## P-032: The dashboard crashed in Firefox right after the login
- **Status**: Fixed (verified by `auditor/dashboard/tests/globe.test.tsx` and by the QA steps in Firefox 162 and Chromium, PR 14).
- **Found**: 2026-12-27, by the developer, testing PR 14 in Firefox.
- **What we saw**: "Application error: a client-side exception has occurred". The feed was gone too.
- **Cause**: `three` 0.182, the globe's drawing library, reads a WebGPU constant while loading, and this Firefox has no
  WebGPU. `main` has the same version. Every browser check until then ran in Chromium, while the developer uses Firefox.
- **Fix**: `three` 0.183.2, which has its own value for that constant. If the globe still can't load or draw, a short message
  takes its place and the rest of the page stays. The globe's map now comes from the dashboard itself; the old pictures
  came from another website, and Firefox blocked them.
- **Lesson**: test in the browser the developer uses. QA steps name the browsers they were tried in.

## P-031: A test passed only where the bot is signed in to GitHub
- **Status**: Fixed (verified by the check "Method tests" on PR 13, on a machine without any account).
- **Found**: 2026-12-27, by the first run of the new checks: 637 passed, 1 failed. On the laptop all 638 passed.
- **Cause**: the test of the guard's hook asked the real `gh` for the bot's login.
- **Fix**: the test puts a stand-in for `gh` in front; what it expects is unchanged.
- **Lesson**: "works without an account" (SC-003) is only tested on a machine that has none.

## P-030: The testing doc claimed coverage that nobody had measured
- **Status**: Fixed (measured in issue 5; the limit is now checked on every PR).
- **Found**: 2026-12-27, agent, comparing `engine/docs/testing.md` with a real run.
- **What we saw**: the doc said at least 90% of the models is tested, with a green tick. Measured: 66% of
  `core/models/keyboard.py` and 83% of `core/models/mouse.py`.
- **Cause**: the numbers were written as goals and ticked by hand. The check that ran asked for 80%, over three folders.
- **Fix**: the doc shows measured numbers, and the workflow keeps the 80% limit. Raising the coverage is not part of issue 5.
- **Lesson**: a tick in a document is a claim. Let the check print the number.

## P-028: A stop during a review lost the record
- **Status**: Fixed (verified by a test that stops the auditor half-way, and by `docker stop`, PR 14).
- **Found**: 2026-12-27, by the reviewer session of PR 14, stopping the auditor during a slow review.
- **Cause**: taking a record deleted it before the review, as the old webhook also handed each record over only once.
- **Fix**: the record stays in the queue, locked, until its review has ended (D-045).
- **Lesson**: a queue needs a test that stops the worker half-way.

## P-027: Two engine tests failed when all tests ran together
- **Status**: Fixed (verified by running the whole folder in one go, PR 14).
- **Found**: 2026-12-27, by the reviewer session of PR 14. Issue 4 had run the folder in parts and added up the results.
- **Cause**: the storage tests write audit records, the new trigger copies them, and they stayed in the review queue.
- **Fix**: those tests empty the queue too.
- **Lesson**: run the tests the way the README says. Parts that pass don't prove the whole.

## P-026: The password script worked in the tests but not in the container
- **Status**: Fixed (verified by running it in the container, issue 4).
- **Found**: 2026-12-27, by the developer session of issue 4, starting the stack by hand.
- **What we saw**: `Cannot find package 'better-auth'`, while all 16 dashboard tests passed.
- **Cause**: Next.js's small build packs libraries into its own files, so a script beside it can't load them.
- **Fix**: the build packs the script into one file too (`build:script` in `auditor/dashboard/package.json`).
- **Lesson**: tests that run on the laptop don't prove the image. Run every documented command where it will run.

## P-025: The dashboard's image could not be built after the import
- **Status**: Fixed (verified by building and starting it, issue 4).
- **Found**: 2026-12-27, by the developer session of issue 4, reading the code.
- **Cause**: the Dockerfile copies Next.js's "standalone" build, but that setting was switched off in `next.config.ts`.
- **Fix**: the setting is on. The versions of Node.js, Python, pnpm and PyTorch are now fixed too.

## P-022: The design made an exception to a decision without saying so
- **Status**: Fixed in PR 12 (no automatic test: every document that mentions typed characters was searched and compared).
- **Found**: 2026-12-27, by the coordinator, comparing PR 12 with the decisions log at the developer's request. Two
  reviews had not mentioned it.
- **What we saw**: D-012 point 5 says "never the characters typed". The design let the browser send characters of the
  challenge sentence, and no decision said that this was an exception.
- **Cause**: the agent wrote the exception as the fix of a review point, and checked it against the spec and not against
  the decisions log.
- **Fix**: the developer decided it (D-042). D-012, the constitution, the spec and the design now say the same.
- **Lesson**: a fix can break a decision as easily as new work can. Compare each one with the log before writing it.

## P-021: The first system spec dropped things without saying so
- **Status**: Fixed in PR 12 (no automatic test: checked by comparing with the old spec, the old decisions and D-014 again).
- **Found**: 2026-12-27, by the reviewer session of PR 12.
- **What we saw**: the list of changes said that everything not listed was kept. Six things were gone and not listed, among
  them the public benchmarks, the bots kept out of tuning, and measuring the auditor before its rework (D-024). The
  self-check said that every requirement had a milestone, and several did not.
- **Cause**: the agent compared the big themes, and ticked its own checklist from memory.
- **Fix**: each one is back in the spec; the list has a "Kept" table that says where.
- **Lesson**: "nothing else changed" is a claim like any other. Go through the old text line by line before writing it.

## P-019: The comparison with v2.1 did not look at what Postgres stored
- **Status**: Fixed (verified by `engine/tests/test_same_decisions.py`, which now fails when saving is broken).
- **Found**: 2026-12-27, review of PR 10, by breaking the save in a copy: still "0 different".
- **Cause**: the test kept each audit record when the engine built it, before it was saved.
- **Fix**: it also reads the records back from Postgres and compares those. It empties the tables first, because other
  tests in the same run use them. New decisions in small steps around each limit close another gap: moving the 0.50
  limit to 0.45 was not noticed before.
- **Lesson**: to trust a test, break each thing it claims to check.

## P-018: A compiled Python file with a private path was almost published
- **Status**: Fixed (checked: no compiled file in the branch).
- **Found**: 2026-12-27, agent, reading the list of files in a commit before any push.
- **What we saw**: `db/__pycache__/` was in a local commit. Compiled files contain the full path of their source.
- **Cause**: only `engine/.gitignore` ignored them, and `db/` is new.
- **Fix**: the top `.gitignore` ignores `__pycache__/` everywhere; the commit was redone before the first push.
- **Lesson**: a text scan of the diff doesn't look inside binary files. Read the list of files too.

## P-016: The engine's container could not be built after the import
- **Status**: Fixed (verified by building it from a fresh clone, issue 3).
- **Found**: 2026-12-27, agent, reading `engine/Dockerfile` for issue 3.
- **What we saw**: the build copies `assets/`, but that folder disappeared with the location file (P-005).
- **Cause**: git keeps no empty folders, and nothing built the container after the import.
- **Fix**: the build no longer copies it. `assets/` holds a README, and compose shows the folder to the engine.
- **Lesson**: removing a file from history needs a build afterwards, not only a search for what opens it.

## P-015: The tooling's own tests missed three bugs
- **Status**: Fixed (verified by tests in `.claude/skills/sentinel-sdlc/tests/`).
- **Found**: 2026-12-27, issue 2: (1) and (2) by the agent that built it, (3) by the reviewer session.
- **What we saw**: (1) the guard judged `git -c x=y -C <folder> commit --amend` by the wrong folder; (2) for a board that
  does not exist, the board helper showed GitHub's raw error instead of what to do; (3) `curl` writes to GitHub's API
  were never checked: the filter in front of the guard skipped them.
- **Cause**: (1) the search for `-C` stopped at the value of the first option; (2) the fake GitHub in the tests answered
  "nothing found", and the real one answers with an error; (3) a comment said that "gh" also matches "github". It does
  not (g-i-t-h), and the tests called the guard directly, past the filter.
- **How we found it**: (1) by reading the new code again after its tests passed; (2) by sending the real queries, read-only,
  with a board number that does not exist; (3) by sending example commands through the real hook.
- **Fix**: a failing test for each, then the fix, by the agent that built it (PR 9). Every blocked example now also goes
  through the filter in a test.
- **Lesson**: a fake is a guess about the real service, so ask the real one once and copy its answer. And test the whole
  path, not only the part that holds the logic.

## P-038: An attack test passed although its hole was open
- **Status**: Reduced. The second way below is closed (`engine/tests/stack/test_attack_study.py`); for the first, only the README says it.
- **Found**: 2026-12-27, agent, checking the attack study's copy for issue 18.
- **What we saw**: PRIV-6 passed. It looks for typed text in the engine's log, and that hole is open.
- **Cause**: the video recorder ran on the same copy at the same moment. Its typing landed in the same log, and the test compares only
  the end of what it reads.
- **A second way**, found by the reviewer session of PR 29: a test sent its events to another copy's dashboard, which had taken the
  port, and PRIV-6 passed again. In the same review: two auditor tests worked in any folder that `SECTEST_STACK` named, also the
  normal stack's.
- **How we found it**: `run.sh` now compares each test with `expected-failures.txt`, and reported the change.
- **Fix**: `attacks/security/README.md`: one thing at a time on one copy. `common.py` stops unless the name, the folder and the port are
  the copy's.
- **Lesson**: a test that passes when a hole should be open is as suspicious as one that fails. Compare with what you expect.

## P-005: A licensed GeoIP database is committed to the repo
- **Status**: Fixed (verified by `engine/tests/test_location_file.py`, issue 3). Removed from every commit of the new
  repo (D-022, 2026-12-27); the engine runs without it.
- **Found**: 2026-12-27, agent, during the repo review.
- **What we saw**: `sentinel-core/assets/GeoLite2-City.mmdb` (63 MB) is in git.
- **Cause**: committed so the app could look up locations without a download step.
- **Risk**: makes every clone 63 MB heavier, and MaxMind's GeoLite2 licence limits redistributing the file.
- **Fix**: the file is optional and added by hand with the developer's own MaxMind key (`engine/assets/README.md`,
  D-030). Without it the engine starts and says so once.

---

## Before this log (from the project's history)

Recorded from `sentinel-core/bugs.md` and the git history, fixed by the developer before the remaster.

## H-001: Model data corrupted by two saves at once
- **Status**: Fixed by the developer, 2026-02-17 (`sentinel-core/bugs.md`, BUG-001).
- **What we saw**: some users got CHALLENGE (risk 0.5) on every action, forever. Logs showed an invalid base64 model blob.
- **Cause**: the keyboard stream fires every 2–3 seconds; two requests could load, train and save the same user's
  ~945 KB model at once. A retry read a half-written blob and saved the corruption permanently.
- **Fix**: a per-user lock around learning, plus a validity check on save and on load.
- **Still open**: the root design (rewriting a ~945 KB blob every few seconds) is unchanged. Not verified by a
  concurrency test.

## H-002: Identity model never created (BUG-002)
- See P-003. Fixed in code; not verified by a test or number.

## H-003: New users stuck in a challenge loop
- **Status**: Fixed by the developer, 2026-02-13 (commit "BugFix: Challenge loop on new user").
- **Fix**: Trust On First Use: the first session's device context is pinned, and later changes are flagged.

## H-004: CI could not reach Redis
- **Status**: Fixed by the developer, 2026-02-06 (four commits that day).
- **What we saw**: the integration tests failed in GitHub Actions.
- **Fix**: switched to a Redis image with password support, ran it with `--requirepass`, and set `PYTHONPATH`.

---

## The 2026-12-16 audit, finding by finding

One row is held back (P-014). Issue numbers 19 to 25 are the issues of M1.

| Audit ID | Severity | Finding | Tracked as | Plan |
|---|---|---|---|---|
| V-1 | Critical | One database client shared by every request | P-007 | Payouts app (M2b) |
| V-4 | High | Payment approval not atomic, no balance check | P-008 | Payouts app |
| V-3 | High | Pending and deactivated users keep access | P-009 | Payouts app |
| V-2 | Medium | Behavioural step-up enforced only in the browser | P-009 | Payouts app: the server enforces it |
| ML-6 | High | No authentication; CORS `*` | P-010 | Fixed in issue 21 |
| A-1 | High | The AI's answer can lift a ban | P-011 | M1, issue 24; the prompts in M1b |
| ML-3 | High | Teleportation rule can hard-block humans | P-013 | Fixed in issue 22 |
| ML-1 | High | Lost updates in session state | P-082 | Fixed in issue 25 |
| ML-2 | Medium | Navigator layer mostly inert | P-013, PRIV-2 | Fixed in issue 23 |
| ML-4 | Medium | Model loaded up to 4 times per request; debug printing per keystroke | PRIV-6 | Fixed: printing in issue 20, loading in issue 55 (once per question) |
| ML-5 | Medium | Blocking calls inside async handlers | PRIV-7 | Fixed in issue 25 |
| ML-7 | Medium | `pickle.loads` on database content | - | Fixed in issue 55: only with the engine's signature |
| ML-8 | Low | A repeated question returns the wrong answer | PRIV-12 | Fixed in issue 21 |
| ML-9 | Low | Rate limit and ban check let requests through on Redis errors | P-081 | Fixed in issue 25 |
| ML-10 | Low | The BUG-001 lock only works inside one process | - | M2a, with model storage |
| ML-11 | Info | Cold start challenges every gated action | PRIV-10 | M3 measures |
| ML-12 | Info | `mfa_status` is never used in scoring | - | Not used for trust (D-056) |
| V-5 | Medium | Sentinel's address defaults to the backend's own port | - | Payouts app |
| V-6 | Medium | Step-up "idle" timeout doesn't slide | - | Payouts app |
| V-7 | Medium | Client controls IP, device ID and session ID | P-012 | The session ID: fixed in issue 21. What the app passes on: payouts app |
| V-8 | Low | Noisy logs with user data | - | Payouts app |
| V-9 | Info | New Sentinel session per page | - | Payouts app |
| V-10 | Low | ERP simulator state per process | - | Dropped with the old demo app |
| V-11 | Low | No backend tests | - | Payouts app |
| A-2 | Medium | Records over the rate limit dropped unreviewed | A-2 above | M1, issue 24 |
| A-3 | Low | Missing `confidence` crashes the judge | PRIV-31 | M1, issue 24 |
| A-4 | Medium | Language model calls block the event loop | - | Reviews run in their own thread since issue 4; not re-checked |
| A-5 | Low | Small mismatches between API and dashboard; CORS fallback `*` | - | The CORS part went with issue 4; the rest not re-checked |
| X-2 | Info | Every service holds the master database key | - | Fixed on the local stack: one login per service (D-029) |
| X-1 | Low | Two composes use the same container name and port | issue 3 | Fixed for the engine: its two old compose files are replaced by the one at the top. The auditor's is gone too (issue 4) |
| D-1 to D-8 | Doc drift | Docs disagree with the code | P-035, P-003 (D-3) | Fixed in issue 6. D-2 and D-6 are in the frozen old demo app and stay as they are |
## P-092: The draft plan of M2a would have lifted blocks that come back at once
- **Status**: Fixed in issue 54 (verified by `engine/tests/test_lifts.py`).
- **Found**: 2026-12-28, by the agent of issue 43, tracing M1 as it was built. Read in the code. The reviewer of PR 46 then ran it, by removing the block's row: the same session's next question was a BLOCK again.
- **What we saw**: the draft said that the engine only has to ignore a block that is marked as lifted. But the session keeps what led to the block. A robot's mouse line stays at the top
  score (`engine/core/orchestrator.py:325`, `:490`), and a BLOCK adds two strikes (`:675`). So the next question would be blocked again, and the person who lifted it would see nothing wrong.
- **Cause**: the plan was written before the code it builds on, from M1's plan.
- **Fix**: in the plan (D-086): after a lift, what the session did before it no longer counts. The test lifts a block of every kind and asks again.
- **Found while building it** (issue 54): how long a device is strict was one time in Redis for all its sessions, so a lift could not take back its own part; a new session on the device was still asked for a code. And `/v1` keeps an answer for 5 minutes, so the same question heard BLOCK
  after the lift. Now each session's part is kept apart, and no answer from before a lift is given again (D-099).
- **How we know it's fixed**: with only the database function added to the engine of `f0978d9`, 31 of 40 tests fail. With the change all 40 pass: each of the three reasons, the device, a proof, a batch under way, five lifts at once, Redis or Postgres failing at any call.
- **Lesson**: a plan on top of unfinished work is traced again when that work is done.
