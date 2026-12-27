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

> P-006 to P-014 come from the developer's audit on 2026-12-16 (D-013). Their text, and the audit itself, are not in
> this public repo until they are fixed (D-026). The numbers are kept so that references stay valid.

## P-020: The limits for genuine users could not be checked as planned
- **Status**: Open until the developer answers Q5 (`specs/000-system/open-questions.md`). Numbers after P-015 that are
  missing here are in PR 10.
- **Found**: 2026-12-27, agent, writing the system spec (issue 7).
- **What we saw**: D-027 limits blocks to 0.5% of genuine users, and the plan measures it with at least 5 volunteers. One
  person out of 10 is already 10%. Showing 0.5% needs about 600 genuine sessions without a single block.
- **Cause**: the limit was set without saying what is counted or how many are needed.
- **Fix**: proposed (D-035): count sessions, always print the sample size, and say "too few to show it" when it is.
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

## P-005: A licensed GeoIP database is committed to the repo
- **Status**: Partly fixed: removed from every commit of the new repo (D-022, 2026-12-27). Still open: the engine has
  to download it at build time, or the location lookup fails.
- **Found**: 2026-12-27, agent, during the repo review.
- **What we saw**: `sentinel-core/assets/GeoLite2-City.mmdb` (63 MB) is in git.
- **Cause**: committed so the app could look up locations without a download step.
- **Risk**: makes every clone 63 MB heavier, and MaxMind's GeoLite2 licence limits redistributing the file.
- **Fix**: planned: download it at build time with the developer's own MaxMind key.

## P-004: Details held back until fixed (D-026)
- **Status**: Open.

## P-003: The bug list is out of date, and the fixes were never measured
- **Status**: Open.
- **Found**: 2026-12-16 by the audit (doc drift D-3), re-checked 2026-12-27 by the agent.
- **What we saw**: `sentinel-core/bugs.md` lists BUG-002 and BUG-003 as Open, but both fixes are in the code:
  the identity cold-start guard was removed (`core/orchestrator.py` `_should_learn_identity`, comment at `:822`), and
  the typing model now learns from all windows (`:874`, "Learn ALL windows (BUG-003 fix)"). Identity learning is
  still capped at the last 5 windows (`IDENTITY_MAX_WINDOWS = 5`, `:89`, used at `:918`).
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
| X-1 | Low | Two composes use the same container name and port | not yet | M0 (one repo, one compose) |
| D-1 to D-8 | Doc drift | Docs disagree with the code | P-003 (D-3) | M0 docs pass |
