# Open questions for the developer

Only what no decision or code settles. The [spec](spec.md) and the [design](../../docs/architecture/system-design.md) are
written with the recommended answers. Each is also a Proposed decision in [decisions.md](../../.claude/decisions.md).

**How to answer**: "as recommended", or the numbers you want to change.

| # | Question | Recommended | Decision | Needed by |
|---|---|---|---|---|
| Q1 | May connecting apps get a new, versioned way to talk to Sentinel, next to the frozen v2.1 formats? | Yes | D-031 | M2 plan |
| Q2 | Who does the extra check after a challenge? | Both: Sentinel's typing challenge, or the app's own second proof | D-032 | M2 plan |
| Q3 | What does a block stop? | The session and its device; the account only gets stricter | D-033 | M2 plan |
| Q4 | What happens when Sentinel can't answer? | Per action: login asks for the app's own proof, money waits | D-034 | M2 plan |
| Q5 | 5% and 0.5% of what? | Of genuine sessions, new users included, and "met" only with enough sessions | D-035 | M3 plan |
| Q6 | How long is data kept, and where do volunteers' recordings live? | 30 and 90 days; recordings never in the public repo | D-036 | Before the first recording |
| Q7 | Who are the analysts? | Each app's own people, plus you for all apps, with every look recorded | D-037 | M2 plan |

---

## Q1: A new contract next to the frozen one
D-008 keeps the v2.1 request formats fixed, so that old and new versions stay comparable. A contract for outside
developers has to be able to grow: app keys, settings per action, a test mode, versions.
- **Recommended**: a new contract from M2, versioned and public. The v2.1 formats stay for replaying recordings into `v2.1`.
- **If no**: everything connecting apps need has to fit the fixed formats, and the published contract is one we can't improve.

## Q2: The extra check
- **Recommended**: both. The typing challenge is what makes Sentinel different. The app's own proof (a passkey, a code)
  is needed for people who can't type it, for touch screens, and for owners Sentinel doesn't know yet.
- **If only the typing challenge**: new and disabled users have no way through, and the 5% limit gets harder.
- **If only the app's own**: simpler, but Sentinel loses its strongest moment to compare someone with the owner, and every
  app must bring a second factor.

## Q3: What a block stops
- **Recommended**: the session ends and its device is refused until the ban ends. The *account* stays usable by its owner,
  but its sensitive actions need the app's own second proof for that time.
- **If the whole account**: simpler and safest for the money, but anyone who attacks an account also locks out its owner,
  which counts against the 0.5%.
- **If only the session**: friendliest, but the attacker simply starts again.

## Q4: When Sentinel can't answer in time
Each app can set this per action. The question is the default, and what the payouts app uses.

| Action | Recommended |
|---|---|
| Login | Ask for the app's own second proof |
| Payout method, withdrawal, change of email | Hold until Sentinel answers or staff decide |
| Anything that moves no money | Allow |

- **If everything is allowed**: customers never notice an outage, and an attacker has a reason to cause one.
- **If everything is held**: safest, but Sentinel being down means the app is down.

## Q5: How the limits are counted
D-027 says "genuine users". With 5 to 10 volunteers, one challenged person is already 10 to 20%.
- **Recommended**: count **sessions**. A session counts as challenged if it was challenged once. New users are included and
  also shown apart. Always print how many people and sessions. Call a limit "met" only when the sample can show it: about
  60 genuine sessions with no challenge for 5%, about 600 with no block for 0.5% (95% confidence; more if any occur, and
  sessions of the same person count for less). Until then: "0 blocked in 85 sessions; too few to show 0.5%".
- **If per action**: looks better, because one person does many harmless actions.
- **If per user**: closest to the words of D-027, but needs hundreds of people.
- **Consequence**: 0.5% probably can't be *shown* in M3 with volunteers alone. It stays a target, and the report says so.

## Q6: How long data is kept, and the recordings
| Data | Recommended |
|---|---|
| Behaviour data (timing, movement) | 30 days, as carried forward in D-014 |
| What Sentinel learned about a user | 90 days after their last visit |
| Decisions and reviews, with network address | 90 days |
| Volunteers' recordings for M3 to M5 | Until the project ends or the person withdraws |

- **Recommended for recordings**: never in this public repo, because the way people type can identify them. Bot runs and
  results are public. So checks on GitHub replay the bot runs only, and the human part runs on your laptop before a
  detection change merges; its numbers go in the PR.
- **If learned profiles also go after 30 days**: someone who logs in monthly is always a stranger.
- **If recordings are published**: anyone could repeat the numbers and every check runs on GitHub, but it needs a much
  stronger consent and can't be undone.
- **If someone withdraws**: their recording is deleted and the versions are measured again without it.

## Q7: Who the analysts are
- **Recommended**: an analyst belongs to one or more apps and sees only those. The platform admin can see all, and every
  look is recorded where the app can see it.
- **If only you**: less to build in M2, but the second app's developer can't see their own decisions, so US1 is weaker.
- **If only each app's own people**: cleanest for privacy, but nobody can help a new app with a problem.

---

## Asked later, in the milestone where they matter
Payment provider in test mode or a full mock (M2); number of volunteers and the consent text (M3; Q5 raises the number);
hosting (M5). The payouts app also needs a name: M2.
