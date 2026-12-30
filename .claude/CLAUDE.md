# Sentinel: agent guide

Read these before any work, in order:
1. [knowledge-base.md](knowledge-base.md): what Sentinel is, the goal of the remaster, the repos, the rules every change must keep.
2. [sdlc.md](sdlc.md): how work is done: milestone → spec → plan → issues → one PR per issue, reviewed by the developer, and the records every step must leave.
3. [decisions.md](decisions.md): every decision, what was rejected and why. Never reverse an Accepted decision without the developer; add a new entry that supersedes it.

## The records (keep them current, every session)
| Record | File | Write to it when |
|---|---|---|
| Decisions | `.claude/decisions.md` | Anything is chosen, rejected, or changed |
| Problems and fixes | `docs/journal/problems.md` | Anything goes wrong, is found broken, or is fixed |
| How the developer works | `docs/journal/how-i-work.md` (kept in the local workspace, not in this public repo, until the developer confirms it: D-026) | The developer shows or states a way of working, a preference, or a correction |
| Build in public | `docs/journal/posts/` | A milestone closes, or a problem worth telling is found or fixed |
| Flagship case study | `docs/case-study-draftkings-2022.md` | Anything changes what Sentinel can show against the 2022 attack |
| Architecture docs | Listed in `docs/architecture-docs.md` (system, engine, auditor, attacks) | A change makes any of them wrong: update it in the same PR |

A session is not finished until these are updated. Facts only: never record an agent's guess as the developer's view.

## Hard rules
- **Never merge, never push to the default branch, never force-push, never rewrite pushed history, never change branch protection, secrets or repository settings.**
- **GitHub accounts:** the repos belong to **OFF-rtk**. Before any `gh` command or `git push`, check `gh auth status` shows OFF-rtk as active. If any other account is active, stop and ask. Never use a work account here. Agents write to GitHub as the GitHub App sentinel-agents-rtk (D-160).
- **Creating a repository, archiving one, making anything public, or posting anything to LinkedIn or X** needs the developer's yes in chat first. Agents only draft posts.
- **No claim without a number.** Nothing in a README, case study or post says Sentinel "stops", "detects" or "is fast" unless a measured result in the repo backs it, with the commit it was measured on.
- **Never guess.** An unknown that matters is a question for the developer. A reasonable default is written down as an assumption with its reason.
- **The developer learns from every change.** PR descriptions explain what was chosen, what was rejected, and what fails without it.
- **Secrets:** never commit `.env` files, keys or tokens; never print their values. Posts never contain keys, URLs of private services, or user data.
- **Machine:** Fedora Linux, 16 GB RAM. Give commands as Bash; for `sudo`, give the command for the developer to run in another Konsole tab. Keep memory use low.
- **Public repo:** unfixed holes may be named (D-053). Secrets, passwords that may still work, and personal data never.
- **Use this repo's `sentinel-sdlc` skills** (`sdlc.md`, Tooling), not SDLC plugins that belong to other projects. Take ideas from OpsAgent's `opsagent-sdlc`, but don't run its skills or guard here; their GitHub settings point at OpsAgent.

Code is the truth once it exists: when it disagrees with these files, fix the files in the same PR.
