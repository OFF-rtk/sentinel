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

## P-037: Typing between two batches is lost after each full window
- **Status**: Open, for a later milestone. The documents say what happens now; the code is unchanged, because M0 doesn't
  change detection (FR-013).
- **Found**: 2026-12-27, by the reviewer session of PR 17.
- **What we saw**: the same 300 keystrokes gave 51 typing windows in 1 batch, and 6 in 150 batches of 2 keystrokes. With the
  small batches that the guide recommends, learning 50 windows takes about 2,500 keystrokes instead of about 300.
- **Cause**: after a window, the events that wait are dropped (`engine/core/orchestrator.py:239`), and the next batch
  starts counting from zero (`:179`).
- **Fix**: none yet. It changes what the engine sees, so it needs numbers before and after (D-024).
- **Lesson**: try a rule the way a client really sends its data, not only with one large batch.

## P-017: One request took 24 seconds with the database stopped
- **Status**: Reduced, not solved (measured, no automatic test). The request we saw now takes about 6 seconds. One that
  also learns takes about 22 seconds, because it makes 11 calls instead of 3. Behaviour must not change in this
  milestone, so the calls stay as they are.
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

> P-006 to P-014 come from the developer's audit on 2026-12-16 (D-013). Their text, and the audit itself, are not in
> this public repo until they are fixed (D-026). The numbers are kept so that references stay valid.

## P-020: The limits for genuine users could not be checked as planned
- **Status**: Open until M3 reports with the sample size. How to count is decided (D-035, Q5).
- **Found**: 2026-12-27, agent, writing the system spec (issue 7).
- **What we saw**: D-027 limits blocks to 0.5% of genuine users, and the plan measures it with at least 5 volunteers. One
  person out of 10 is already 10%. Showing 0.5% needs about 600 genuine sessions without a single block.
- **Cause**: the limit was set without saying what is counted or how many are needed.
- **Fix**: decided (D-035): count sessions, always print the sample size, and say "too few to show it" when it is.
- **Lesson**: with every target, write down what is counted and how much data would prove it.

## P-014: Details held back until fixed (D-026)
- **Status**: Open.

## P-013: Details held back until fixed (D-026)
- **Status**: Open.

## P-012: Details held back until fixed (D-026)
- **Status**: Open.

## P-011: Details held back until fixed (D-026)
- **Status**: Open.

## P-010: Details held back until fixed (D-026)
- **Status**: Open.

## P-009: Details held back until fixed (D-026)
- **Status**: Open.

## P-008: Details held back until fixed (D-026)
- **Status**: Open.

## P-007: Details held back until fixed (D-026)
- **Status**: Open.

## P-006: Details held back until fixed (D-026)
- **Status**: Open.

## P-004: Details held back until fixed (D-026)
- **Status**: Open.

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

Some rows are held back for now.

| Audit ID | Severity | Finding | Tracked as | Plan |
|---|---|---|---|---|
| X-1 | Low | Two composes use the same container name and port | issue 3 | Fixed for the engine: its two old compose files are replaced by the one at the top. The auditor's is gone too (issue 4) |
| D-1 to D-8 | Doc drift | Docs disagree with the code | P-035, P-003 (D-3) | Fixed in issue 6. D-2 and D-6 are in the frozen old demo app and stay as they are |
