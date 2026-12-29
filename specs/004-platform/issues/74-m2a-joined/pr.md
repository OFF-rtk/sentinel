> **Merge with "Create a merge commit". Never squash.** This branch holds the commits of twelve other PRs. A squash would lose which change came from where.
> **Base: `main`. Merge it last**, after the three batches: 29, 30, 33, 34, 38 (brings 31), then 40, 41, 48, 50, 46 (brings 32, 35, 39), then 49, 51, 53, 64, 66. Tried locally in that order: no conflict, and `main` is then exactly this branch.
> **Before you pull it: a backup, then one script.** The commands are under "After the merge".
> The numbers of issues and PRs are the old ones.

Part of #74

# All of M2a works together

## What changed
Sentinel is now something other apps can use. An admin adds an app on a screen, the app follows a quickstart, and from then on Sentinel answers its questions, keeps its data apart, lets its own analysts judge cases and lift blocks, and deletes a user when the app asks.

After the three batches these twelve PRs are new here, each reviewed on its own:

| PR | What it brings |
|---|---|
| 63 | Protect an action with a few lines: the ready-made code for page and server, and the quickstart |
| 65 | Type a sentence instead of a code, for actions that harm nobody |
| 69 | Admin screens for apps, keys and settings |
| 71 | Each app's own analysts, with invitations |
| 72 | Data has an end, and a user can be deleted |
| 73 | The dashboard loads nothing from other websites |
| 75, 82 | Sessions before a login can't fill the memory, blocked ones neither |
| 77 | A proof that is sent again clears only older strikes |
| 79 | "How to connect" in the dashboard, with a console to try test keys |
| 80 | A flood can't delay the review of a withdrawal |
| 81 | The landing page |

**New from this issue itself**, because it only shows when the parts meet:
- An unused invitation is deleted 90 days after its link has ended (D-137).
- The overview says how many allowed actions of the last 7 days nobody reviewed (D-137).
- Every hole that is still open has an issue and a target date, and what no code can remove is called a limit (D-156). [The list](https://github.com/OFF-rtk/sentinel/blob/main/engine/docs/threat-model.md#what-stays-with-a-date).

## Why this way
Every part was tested alone. This branch joins them once, solves the conflicts once, and tests the whole. For each conflict both sides were kept, after reading the PR of each. `specs/004-platform/issues/74-m2a-joined/tasks.md` lists every one. These were in code:

| File | The two sides | Solved |
|---|---|---|
| `engine/core/orchestrator.py` | The typed sentence (65); models read only once (72) | Both |
| `engine/v1/routes.py`, `engine/v1/trial.py` | `/sentence` (65); deleting a user (72) | Both, also for test keys |

*Rejected*: merging the twelve one by one into `main`. Each would have met the same conflicts again, and nobody would have tested the result.

## Where to look
1. `db/migrations/0023_invitations_end.sql` and `auditor/dashboard/app/api/unreviewed/route.ts`: the only new product code.
2. The conflict tables in `tasks.md`.
3. `attacks/security/RESULT.md`, "The newest whole run" and the row PRIV-29.

## Checks run
Agents ran all of this on the laptop. You don't have to repeat it. No AI model was called.

| Check | Commit | Result |
|---|---|---|
| Engine, the whole suite in one run, alone | `2279957` | 1,615 passed, coverage 89% |
| Engine, `tests/stack` again after the records | `b036c62` | 196 passed |
| Auditor | `16b03c7` | 448 passed |
| The auditor's measuring tool, without the held-out cases and without a model | `16b03c7` | 278 passed, 2 skipped; the policy search with its real search model 2 passed |
| Dashboard | `b036c62` | 334 passed |
| The built dashboard in Firefox and Chromium | `b036c62` | 77 passed |
| SDK, with its page in Firefox and Chromium | `16b03c7` | 314 passed |
| SDK against a real engine | `16b03c7` | 27 passed |
| The working method, types, lint | `b036c62`; the types of engine, auditor and SDK on `16b03c7` | 642 passed; clean |
| **The whole attack study**, from an empty database | `4e204f0` | **120 of 121.** PRIV-16 fails as before: an open hole, #85 |
| The user story, in Firefox and Chromium | `16b03c7`, `4e204f0` | Every step, on an updated and on an empty database |
| An update of a database that a real `main` of today made | `16b03c7` | Every row kept, one command |
| The same from the state after the third batch | `4e204f0` | The same |
| 800,000 waiting records | `b079c0b` | A choice: half under 3 ms, once 188 ms |

After `4e204f0` only texts, stored results and numbers on the landing page changed. No service code did.

**Not run**: the checks on GitHub for this branch (they start with the push), a real AI model, Safari, a phone, a screen reader.

The first whole study had 119 of 121. A new test of this issue had used up the reviews that the next test needed. It now gives them back, and everything ran again (P-149).

## Evaluation results
What the engine decides changes only as each PR says. Recordings before and after come with M3 (D-024).

The attack study: 28 of 33 holes closed (before: 27), 5 harder. New is **PRIV-29**: a real attack's review can no longer be put off for ever. **What is left is a wait**: about 7 minutes behind 30 blocked sessions of the same user. The block itself holds meanwhile.

## Architecture docs
Joined and corrected: `docs/architecture/system-design.md`, `engine/docs/storage.md`, `engine/docs/threat-model.md`, `auditor/README.md`, `auditor/api/README.md`, `auditor/dashboard/README.md`, `docs/api/`.

## Records
Decisions D-137 and D-156. Problems P-146 to P-149. The case study has a line for this run. No post draft yet: M2a ends when you have merged and looked.

## Decisions to confirm
Merging accepts them. Say no to any that you want different. The first four change what people notice.

1. **A block can be lifted for 24 hours, by an admin or an analyst of that app** (D-099 to D-101, D-124 to D-127).
2. **A deleted user's records stay 90 days without the person** (D-119 to D-123, D-128). Else a thief could delete the account and wipe the trace.
3. **At most 20 records of an app go to the AI in a minute** (D-146), so at most 28,800 a day, with up to two calls each. That is the upper end of your AI bill. One line in `.env` changes it.
4. **The landing page is at `/welcome`**, not at `/` (D-150 to D-152).
5. **The ready-made code**: the visit stays on the app's server, and the app hears one of four words within 0.9 seconds. Only what a visitor can't cause counts as an outage (D-102 to D-105).
6. **The typed sentence** only for actions the app marks, never the login. It is no proof (D-107 to D-109).
7. **Admin screens** go through functions of the database that check the login (D-115 to D-117).
8. **The dashboard loads only its own files** (D-129 to D-131).
9. **Memory before a login**: a fixed part for each app. Blocked sessions end first (D-133, D-155). *Its price*: during a flood, an honest visitor with a few strikes who waits for a code may need one new session. All 43 of 43 got in.
10. **A repeated proof** clears only older strikes (D-136).
11. **Unused invitations and unreviewed actions** (D-137): 90 days, 7 days.
12. **"How to connect" is open to everybody**, and its console takes only test keys (D-140, D-141).
13. **Whose record is reviewed next**: apps, kinds and users take turns, and every second turn is for a block (D-145).
14. **The dates of the open holes** (D-156) are the coordinator's targets.

## Known limits
- **15 open holes**, #83 to #97, with dates from 2027-01-08 to 2027-03-12. #84 to #86, #91, #93, #95 and #97 come before Sentinel goes online.
- After the update, users whose typing was learned before give one proof and teach a new model. A ban that today's `main` kept in Redis ends with the update.
- The update of a very long queue stops new records for some seconds. Questions get "not possible right now" for that time.
- PR 36 (the held-out cases for the auditor) is not in here.

## How to QA it
By eye, after the merge and the update below. No scripts: the agents ran those.
1. Open <http://127.0.0.1:3100/welcome>. It says **120 of 121** and **28 of 33**. Is every sentence one you would say yourself?
2. Make the window as narrow as a phone. Nothing is cut off.
3. Open **Follow the quickstart**. Could you follow it?
4. Log in. The feed shows the example records. Open the blocked one: you can see why it was blocked.
5. **APPS**: add one called `my-shop`. The key is shown once. Reload: it is gone.
6. In `my-shop`, make a **key for tests**, then paste it into the console on **How to connect** and ask. You get the answer you chose.
7. Paste the real key there too. *It must refuse it.*
8. **PEOPLE**: invite somebody to `my-shop` and open the link in a private window. They see only `my-shop`, and no **APPS**.
9. Open **APPS**, then `my-shop`, and revoke both keys.

## After the merge
The backup comes first, while the old version is still there: the new one doesn't start before `create-env.sh` has run. If you made one before the first batch and nothing in there matters since, that one is enough.
```bash
# 1. In the repo's folder, BEFORE you pull. The file has password hashes in it: keep it out of the repo
docker compose up -d --wait postgres
(umask 077; docker compose exec -T postgres pg_dumpall -U postgres --clean --if-exists > ~/sentinel-before-m2a.sql)
ls -lh ~/sentinel-before-m2a.sql      # not empty

# 2. The new version
git switch main && git pull --ff-only
bash scripts/create-env.sh            # adds MODEL_SIGNING_KEY and AUDITOR_REVIEWS_PER_MINUTE, and keeps your passwords
docker compose up --build --wait

# 3. A password for the example analyst, if you have none
docker compose exec dashboard node scripts/set-password.mjs analyst@example.com
```
A pass: the last lines say `Healthy` for all services, and <http://127.0.0.1:3100/welcome> opens. Use `pg_dumpall` and not `pg_dump`: a dump of one database loses the logins (tried).

**If it goes wrong**, stop there and tell the coordinator. The backup brings everything back into an empty database; that was tried too.

## Questions you should be able to answer about this change
- *Why never squash?* Each decision and problem names commits. After a squash those commits are no longer in `main`, and nobody can find what changed what.
- *Why did the parts need a test together when each had passed?* Two of them had the same idea about different things. For example, one deleted old data and another brought invitations, so nobody had thought about the end of an invitation.
- *What does 120 of 121 say?* That the attacks we tried didn't work, or that somebody honest was still served. It doesn't say that no other attack exists, and nothing about real users.
- *Why does the study's one failure not stop the merge?* It is known, no stranger gets in by it, and it has a date (#85, before Sentinel goes online).

🤖 Generated with [Claude Code](https://claude.com/claude-code)
