# The developer's questions, with the answers

What no decision or code settled. **All ten are answered by developer, 2026-12-27, as recommended** (passed on by the
coordinator). On the same day they confirmed four more points: the characters of the challenge sentence (D-042), the device
and the second proof (Q2, Q3), and the copy of the recordings (Q6). The [spec](spec.md) and the [design](../../docs/architecture/system-design.md) follow the answers; each is a
decision in [decisions.md](../../.claude/decisions.md). The options that were not chosen stay here, with their consequences.

Lines marked *Agent assumption* were not part of the answer, most of them because the review of PR 12 brought them up
later. Overturn them if they are wrong.

| # | Question | Answer (as recommended) | Decision | Status |
|---|---|---|---|---|
| Q1 | May connecting apps get a new, versioned way to talk to Sentinel, next to the frozen v2.1 formats? | Yes | D-031 | answered by developer |
| Q2 | Who does the extra check after a challenge? | Both: Sentinel's typing challenge, or the app's own second proof | D-032 | answered by developer |
| Q3 | What does a block stop? | The session; the account and the device only get stricter | D-033 | answered by developer |
| Q4 | What happens when Sentinel can't answer? | Per action: login asks for the app's own proof, money waits | D-034 | answered by developer |
| Q5 | 5% and 0.5% of what? | Of genuine sessions, new users included, and "met" only with enough sessions | D-035 | answered by developer |
| Q6 | How long is data kept, and where do volunteers' recordings live? | 30 and 90 days; recordings never in the public repo | D-036 | answered by developer |
| Q7 | Who are the analysts? | Each app's own people, plus you for all apps, with every look recorded | D-037 | answered by developer |
| Q8 | Which second proof does the payouts app use? | A one-time code from an authenticator app, passkeys later | D-039 | answered by developer |
| Q9 | While recording, are decisions enforced? | No, only saved | D-040 | answered by developer |
| Q10 | Split M2 in two? | Yes: the platform first, then the payouts app | D-041 | answered by developer |

---

## Q1: A new contract next to the frozen one
D-008 keeps the v2.1 request formats fixed, so that old and new versions stay comparable. A contract for outside
developers has to be able to grow: app keys, settings per action, a test mode, versions.
- **Answer**: a new contract from M2, versioned and public. The v2.1 formats stay for replaying recordings into `v2.1`.
- **If no**: everything connecting apps need has to fit the fixed formats, and the published contract is one we can't improve.

## Q2: The extra check
- **Answer**: both. The typing challenge is what makes Sentinel different. The app's own proof is the way through for
  people who can't type the sentence, for touch screens, and for owners Sentinel doesn't know yet.
- **Confirmed by developer**: before money moves only the app's own proof counts, at least until M4. The typing challenge
  shows that someone types *now*, not *who*. For the payouts app, the proof is the authenticator code (Q8).
- **Confirmed by developer**: the browser may send the characters that match Sentinel's own sentence. They are checked and
  never stored (D-042).
- **Added by developer**, 2026-12-27 (D-043): only the app's own proof counts for adding or changing a payout method and for
  changing the account email, too. Someone who makes several of these changes together gives the proof once. *Agent assumption*: together
  means shown together and sent as one batch, not everything done in the next few minutes.
- **If only the typing challenge**: new and disabled users have no way through, and the 5% limit gets harder.
- **If only the app's own**: simpler, but Sentinel loses its strongest moment to compare someone with the owner, and every
  app must bring a second factor.

## Q3: What a block stops
- **Answer**: the session ends. Until the ban runs out, the account's sensitive actions need the app's own second
  proof. The device is treated more strictly, not blocked (**confirmed by developer**).
- **What that means**: a device is only what a browser shows, and clearing the browser gives a new one. So an attacker *can*
  start again. What protects the money is the second proof on the account, so this answer is only as good as Q8.
- **If the device is refused too**: little gained, for the reason above, and people who share a computer pay for it.
- **If the whole account is blocked**: safest for the money and simplest, but the owner loses access as well for that time,
  which counts against the 0.5%.
- **If only the session**: friendliest, but nothing stands in the way of the next try.

## Q4: When Sentinel can't answer in time
Each app can set this per action. The question is the default, and what the payouts app uses. Answered by developer, as
recommended:

| Action | Answer |
|---|---|
| Login | Ask for the app's own second proof |
| Payout method, withdrawal, change of email | Hold until Sentinel answers or staff decide |
| Anything that moves no money | Allow |

- **If everything is allowed**: customers never notice an outage, and an attacker has a reason to cause one.
- **If everything is held**: safest, but Sentinel being down means the app is down.

## Q5: How the limits are counted
D-027 says "genuine users". With 5 to 10 volunteers, one challenged person is already 10 to 20%.
- **Answer**: count **sessions**. A session counts as challenged if it was challenged once. New users are included and
  also shown apart. Always print how many people and sessions. Call a limit "met" only when the sample can show it: about
  60 genuine sessions with no challenge for 5%, about 600 with no block for 0.5% (95% confidence; more if any occur, and
  sessions of the same person count for less). Until then: "0 blocked in 85 sessions; too few to show 0.5%".
- **Small samples cut both ways**: if 2% are really challenged, 60 sessions still have only a 30% chance of showing none.
  Showing "below 5%" at 2% takes about 200 sessions.
- **Per session is looser than per person**: at 5% per session, someone with 20 sessions has about a 64% chance of being
  challenged at least once. *Agent assumption*: the report also says how many *people* were ever challenged.
- *Agent assumption*, what counts: a stricter account because of a ban counts, it bothers a genuine user. A check caused
  by an outage is shown apart: it measures uptime, not detection.
- **If per action**: looks better, because one person does many harmless actions.
- **If per user**: closest to the words of D-027, but needs hundreds of people.
- **Consequence**: 0.5% probably can't be *shown* in M3 with volunteers alone. It stays a target, and the report says so.

## Q6: How long data is kept, and the recordings
Answered by developer, as recommended:

| Data | Kept |
|---|---|
| Behaviour data (timing, movement) | 30 days, as carried forward in D-014. *Agent assumption*: only from M4, which needs it; before that 30 minutes |
| What Sentinel learned about a user | 90 days after their last visit |
| Decisions and reviews, with network address | 90 days |
| Volunteers' recordings for M3 to M5 | Until the project ends or the person withdraws |

- **Answer for recordings**: never in this public repo, because the way people type can identify them. Bot runs and
  results are public. So checks on GitHub replay bot runs, and the human part runs on your laptop before a detection change
  merges; its numbers go in the PR.
- **Confirmed by developer**: one encrypted copy may be kept outside the laptop, so a broken disk doesn't end the comparison.
- *Agent assumption*: the files on the laptop are encrypted too. Whatever is made from a recording is as private: level L4
  replays a real person, so it counts as human and GitHub replays L0 to L3 only.
- **If learned profiles also go after 30 days**: someone who logs in monthly is always a stranger.
- **If recordings are published**: anyone could repeat the numbers and every check runs on GitHub, but it needs a much
  stronger consent and can't be undone.
- **If someone withdraws**: their recording is deleted, the copy too, and the versions are measured again without it.

## Q7: Who the analysts are
- **Answer**: an analyst belongs to one or more apps and sees only those. The platform admin can see all, and every
  look is recorded where the app can see it.
- *Agent assumption*: it can grow. Start with only you, and add each app's own people once the second app works.
- **If only you**: less to build in M2, but the second app's developer can't see their own decisions, so US1 is weaker.
- **If only each app's own people**: cleanest for privacy, but nobody can help a new app with a problem.

## Q8: The payouts app's second proof
Q2, Q3 and Q4 all lean on "the app's own second proof", so the payouts app must have one.
- **Answer**: a one-time code from an authenticator app, set up when the account is made. It needs no outside service,
  works on any phone, and a stolen password doesn't give it. Passkeys later (D-019).
- **Added by developer** (D-043): this code also protects the payout method and the account email, see Q2.
- *Agent assumption*: an account without one can look, but not move money or change where it goes. Setting it up later, or replacing it,
  starts the 24-hour wait and sends the owner a message: a thief could try the same.
- **If passkeys now**: stronger, because a fake page can't collect it, but more work, and harder for the attack bots to test.
- **If a code by email**: easiest for users, but who reuses a password may have lost the mailbox too.
- **If none**: a challenge can only hold money, and Q3 protects nothing.

## Q9: Recording without enforcing
- **Answer**: while sessions are recorded for M3, decisions are saved but the app goes on. Otherwise a bot stopped at
  login never tries to withdraw, and no other version can be compared on the rest of the attack.
- **What it costs**: these recordings hold no challenges, so how often genuine users pass one needs separate short sessions. The mode
  must stay limited to our own apps.
- **If enforced**: more like real life, but each recording ends where the version of that day stopped it.

## Q10: Splitting M2
A milestone is meant to be about a week (`.claude/sdlc.md`). M2 holds the platform, two SDKs, docs, two apps and recording.
- **Answer**: two milestones, each with something to show. The names M2a and M2b are the coordinator's, so
  that M3 to M5 keep their numbers. The table is an *agent assumption* about what goes where; each half gets its own spec.

| M2a: the platform | M2b: the payouts app |
|---|---|
| Contract, keys, settings, limits, both SDKs, typing challenge, dashboard screens, quickstart, second app | Payouts app with its second proof and rules, the DraftKings flow, recording |
| Shows: "another app connected in 15 minutes" | Shows: "the 2022 attack can be run and recorded" |

- **If one milestone**: one approval less, but several weeks before anything can be shown or checked.
- **If it must be smaller still**: leave out staff review, a real payment provider (a mock is enough), the npm package, and
  analysts per app. None of them is needed for M3.

---

## Asked later, in the milestone where they matter
Payment provider in test mode or a full mock (M2); number of volunteers and the consent text (M3; Q5 raises the number);
hosting (M5). The payouts app also needs a name: M2.
