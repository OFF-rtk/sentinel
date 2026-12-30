# Knowledge base: Sentinel

Last updated: 2026-12-28. The remaster has started; the engine (issue 3), the auditor and the dashboard (issue 4) run on the local stack, with checks on every PR (issues 5 and 15). Detection differs from `v2.1` where M1 changed it: `engine/tests/test_same_decisions.py` lists every decision that changed. A BLOCK stops one session for an hour, never the user (issue 22). A device is known only after the app's own second proof, and only proven sessions teach the models (issue 23, D-066). The auditor only recommends and changes no block (issue 24); its AI gets listed facts instead of the whole record, and answers in one checked form (issue 27). How good its reviews are is not measured yet (issue 28).
The bar is production grade (D-012): Sentinel must do what it claims, and the app around it must be secure. The
2026-12-16 audit is the bug list (D-013, `docs/journal/problems.md`).
If code and this file disagree, the code wins: fix this file in the same PR.

## What it is
A real-time behavioural security engine. It checks *how* a person types and moves the mouse during a session, not only
which password they gave, and decides ALLOW, CHALLENGE or BLOCK at sensitive actions. An LLM auditor reviews flagged
sessions.

## Why the remaster (the developer's goal, 2026-12-27)
1. **Portfolio-worthy evidence.** Version 2.1 works but has no measured numbers: no detection rate, false-alarm rate or
   speed. The remaster adds an evaluation harness and reports real numbers, including where Sentinel fails.
2. **A real attack as the proof point.** The 2022 DraftKings account takeover is rebuilt step by step and Sentinel is
   measured against it (`docs/case-study-draftkings-2022.md`, D-002).
3. **A demo app startups recognise.** `vault-treasury` (a corporate treasury portal) is replaced by a fictional
   marketplace payouts dashboard (D-003).
4. **Build in public.** Each milestone and each problem worth telling becomes a LinkedIn and X post (D-006).
5. **A record of how the developer works**, for a "how I work" page in the portfolio (D-005).

## Where the code is
One monorepo, `OFF-rtk/sentinel` (D-009). The earlier repos were imported into it (D-022); tag `v2.1` is the code as imported.

| Folder | Came from | What | State |
|---|---|---|---|
| `engine/` | sentinel-core | Detection engine: FastAPI, River online models, mouse physics, Redis + Postgres | ~5,200 lines, and ~4,800 of tests; version 2.1.0 (D-052) |
| `auditor/` | sentinel-auditor | LLM auditor (Groq, `gpt-oss-20b`, and `gpt-oss-120b` for hard cases) in `auditor/api/`, SOC dashboard (Next.js) in `auditor/dashboard/` | ~800 lines of API code; storage, reviews and login are tested, the language models' verdicts are not |
| `sdk/` | new | Ready-made code for an app that asks Sentinel: `browser/`, `server/`, `example/` (issue 56) | Used from this repo, not published (D-090). Tested against the real engine, in Firefox and Chromium |
| `attacks/` | sentinel-bot | Playwright bot used in the demo video | Constant 50 ms typing; becomes level L0 of the attack ladder |
| `legacy/vault-treasury/` | vault-treasury | Demo app being replaced (NestJS + Next.js) | Keep until the payouts dashboard replaces it |

Older records cite paths in the earlier repos: `sentinel-core/x` is `engine/x` here.

The code is reworked behind frozen contracts; the baseline is measured on the payouts app under the DraftKings attack,
with `v2.1` kept for comparison (D-008, D-024). Order: `docs/remaster-plan.md`.

## Where the whole system is described
`specs/000-system/spec.md` (what and why) and `docs/architecture/system-design.md` (parts, contracts, failure, and which
milestone brings what). They describe the goal; the engine and auditor docs describe what runs now.

## Known facts about the code (checked 2026-12-27, engine line numbers as on `026b149`)
- The weights, limits and times in `engine/core/orchestrator.py` (lines 51–99) are set by hand, none backed by data.
- Integration tests need only the local stack (`compose.yaml`). Every PR runs them, lint and type checks, for the engine, the auditor and the dashboard (`.github/workflows/checks.yml`, D-050, D-051).
- The fixes for BUG-002 and BUG-003 (`engine/bugs.md`) are in the code (`engine/core/orchestrator.py:821`, `:873`). Neither is proven to work by a test or number (P-003).
- The old demo app's browser code skips password, tel and number fields but sends the real keys typed everywhere else
  (`legacy/vault-treasury/frontend/src/components/sentinel/SentinelProvider.tsx:18`, `:126`, P-004). The new code in `sdk/browser` sends only the kind of a key, and from secret fields not even that.
- The open security holes are in `docs/journal/problems.md`; those that were attacked have a test, in `attacks/security/RESULT.md`. M1 closes them
  (`specs/002-security-fixes/plan.md`).
- The 63 MB GeoLite2 location database is not in this repo: MaxMind's licence limits redistributing it (P-005). The engine runs without it (`engine/assets/README.md`).

## Rules every change must keep
- No claim without a measured number and the commit it was measured on.
- Evaluation-affecting changes (thresholds, models, features, prompts) report before → after numbers in the PR.
- The demo app never uses a real company's name, branding or look.
- Honest limits are part of every result: what Sentinel did not catch is reported, not hidden.

## Accounts and git
- GitHub: OFF-rtk (personal). Never a work account.
- Agents write to GitHub as the GitHub App sentinel-agents-rtk (D-160).
