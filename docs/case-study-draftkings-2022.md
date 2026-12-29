# Case Study: The 2022 DraftKings Account Takeover

> **Status:** Draft. The incident is documented; Sentinel's results against it are **not measured yet**.
> Every "Result" cell below stays `TBD` until the evaluation harness produces a real number.
> This is the project's flagship evidence: a real attack, rebuilt step by step, and Sentinel measured against it.

---

## 1. Why this incident

Most account takeover defences check *what* the user knows (a password, a code).
In this attack every login used the **correct password**. Nothing the victims knew was wrong.
What was wrong was *who* was typing and *how*: first automated scripts, then strangers emptying other people's accounts.
That is exactly the gap Sentinel is built for: continuous checks on behaviour, not credentials.

---

## 2. What happened

| | |
|---|---|
| **When** | November 2022 |
| **Target** | DraftKings, a sports betting platform with user balances and withdrawals |
| **Accounts accessed** | About 60,000–68,000 |
| **Accounts drained** | About 1,600 |
| **Money stolen** | About $600,000 (DraftKings returned the funds to users) |
| **Outcome** | Several people charged by the US Department of Justice and jailed; one ordered to pay about $1.8M in restitution and forfeiture |

### The attack chain

1. **Credential stuffing.** The attackers took username and password pairs leaked in *other* companies' breaches and tried them automatically against DraftKings' login. People who reused passwords were let in.
2. **Selling access.** Working accounts were sold, together with a method for draining them.
3. **Cash-out.** Buyers logged in, **added a new payment method**, made a **small deposit to verify it**, then **withdrew the whole balance** to an account they controlled.

> Note: the DOJ complaint did not name DraftKings. Media identified the company and DraftKings later confirmed it.
> One report gives a 2026 date for a later sentencing. Check the DOJ press release before quoting that date.

---

## 3. Where Sentinel can and cannot help

| Attack step | What the victim's company saw | Sentinel signal | Expected Sentinel action |
|---|---|---|---|
| Automated logins at scale | Correct passwords | Bot detection: uniform keystroke timing, cursor teleportation, unusual user agent | CHALLENGE or BLOCK at login |
| A human buyer logs into someone else's account | Correct password, real human | Identity check: keystroke rhythm does not match the account owner's history | CHALLENGE on sensitive actions |
| Add payment method → small deposit → full withdrawal | Normal-looking requests | `/evaluate` gates on each step; low trust plus a sensitive sequence | CHALLENGE before adding the payout method; BLOCK before withdrawal |

### Honest limits

- **Sentinel does not stop the password leak.** The credentials were stolen elsewhere. Sentinel can only make stolen credentials much harder to *use*.
- **The identity check needs history.** A brand-new account, or one with little typing history, gives the identity model little to compare against: typing is judged only from 100 learned windows on, about 550 keystrokes. For those accounts, defence relies on bot detection and the sensitive-action gates.
- **A stranger who is logged in as the owner** could take over 10 of 10 test accounts on `026b149`. Since issue 23 it is 0 of 10: a device is known only after the app's own second proof. Their typing was made up; the accounts were taught from one real recording. The [attack study](../attacks/security/RESULT.md) has the steps. This rests on the app's second proof, so an app without one, or a thief who also gets the code, is not covered.
- **The identity check exists now, but its effect is not proven.** Until issue 23 its model was never created (PRIV-4). At the owner's own computer, someone who types like people in general is allowed.
- **A skilled human attacker is the hardest case.** Expect the weakest numbers at the "different real human" step. They will be reported as measured, not hidden.

---

## 4. How we reproduce it

The reproduction runs against **our own demo app**: a fictional marketplace payouts dashboard that replaces `vault-treasury`.
It must never use DraftKings' name, branding or look. The *attack pattern* is what we reproduce, not the company.

### Demo app actions that must exist (each one gated by `/evaluate`)

- Log in
- Add or change a payout method (bank account)
- Verify the payout method with a small deposit
- Withdraw the balance
- Change the account email (common follow-up step in takeovers)

### Attack scenario: `dk-2022`

Run as part of the attack ladder in the evaluation harness:

| Phase | Attacker | Ladder level | What it does |
|---|---|---|---|
| A | Credential-stuffing bot, simple | L0–L2 | Scripted logins: constant timing and cursor jumps (L0), random timing (L1), timing tuned to human averages (L2) |
| B | Credential-stuffing bot, evasive | L3 | Human-like mouse curves (`ghost-cursor`, `puppeteer-extra-stealth`) |
| C | Replay of a real user's recorded timings | L4 | Reuses a victim's own behaviour |
| D | Different real human cashing out | L5 | Logs in with valid credentials, adds payout method, deposits, withdraws |

Victims: accounts with built-up behaviour history from real recorded sessions (volunteers plus public datasets: CMU Keystroke Benchmark, Balabit Mouse Dynamics).

### Success criteria

The headline claim is only made if the numbers support it:

- Phases A–B: share of bot logins challenged or blocked, with at most 5% of genuine users challenged and 0.5% blocked (D-027).
- Phases C–D: share of cash-outs stopped **before the withdrawal completes**. What the app's own rules stopped (waiting
  period, staff review) is counted apart, so it is not credited to Sentinel.
- Money "saved" in the simulation: the balance that never left, out of the balance at risk.

---

## 5. Results

| Measure | Result |
|---|---|
| Phase A: simple bot logins (L0–L2) stopped | TBD |
| Phase B: evasive bot logins (L3) stopped | TBD |
| Phase C: replay attacks stopped | TBD |
| Phase D: human cash-outs stopped before withdrawal | TBD |
| Legitimate users wrongly challenged | TBD |
| Median time or steps until the attacker is stopped | TBD |
| Simulated balance protected | TBD |
| Versions compared (same recordings) | `v2.1` · `v2.1` + security fixes · improved (D-024) |
| Commits tested | TBD |

---

## 6. Log

| Date | Change |
|---|---|
| 2026-12-27 | Case study started: incident documented, reproduction plan and success criteria defined. |
| 2026-12-27 | Records set up around it (decisions D-001 to D-011, problems log, build-in-public drafts). Results still TBD: no harness yet. |
| 2026-12-27 | Measurement order set (D-024): the scenario runs against the payouts app (M2), the baseline is measured in M3 for `v2.1` and `v2.1` with the security fixes, and again after the M4 improvements, all on the same recordings. |
| 2026-12-27 | Phases aligned with the plan: phase A is L0 to L2, phase B is L3. |
| 2026-12-27 | Limits for genuine users set: at most 5% challenged and 0.5% blocked (D-027). |
| 2026-12-27 | Cash-outs stopped by the app's own rules are counted apart from those stopped by Sentinel (system spec, US5). |
| 2026-12-27 | The attack study on `026b149` is in the repo (`attacks/security/`): a logged-in stranger is accepted as the owner on 10 of 10 test accounts. Not a rate for real people. M1 fixes it, and the same test is run again. |
| 2026-12-28 | Issue 21: only the app's backend may ask, in sessions it starts for one user and device. The thief of the case is logged in to the app, so this alone doesn't stop them: the takeover test still fails until issue 23. |
| 2026-12-28 | Issue 22: a thief who gets blocked no longer locks the owner out of the account (`attacks/security/results/after-issue-22/`, run on `ea6c8c0`). The block stops the thief's session for an hour; a new session on the same device is asked for more proof. |
| 2026-12-28 | Issue 23: the takeover is closed for a stranger on their own device: 0 of 10 test accounts instead of 10 (`attacks/security/results/after-issue-23/`). The stranger is asked for the app's second proof, and their typing is no longer learned. |
| 2026-12-28 | Issue 25, the last of M1: the whole attack study again, on `e2ae2f3` (`attacks/security/RESULT.md`, "After the fixes"). The logged-in stranger is accepted on 0 of 10 test accounts, before 10 of 10; the owner on 10 of 10. Stopping, freezing or filling Redis or Postgres gives nobody an ALLOW. Not a rate for real people. |
| 2026-12-29 | Issue 74, all of M2a together: the whole attack study again, on `4e204f0`. The logged-in stranger is still accepted on 0 of 10 test accounts and the owner on 10 of 10. New for this case: failed logins in many names no longer hide the withdrawal after them; it is the 2nd review by the AI (`attacks/security/results/after-issue-74/`). Not a rate for real people. |

---

## Supporting incidents

The same pattern hit other companies. These are for context, not the main reproduction:

- **Payroll diversion (FBI IC3 warning, 2018).** Phished employees' payroll logins were used to switch their direct deposit to accounts the attackers controlled, and change alerts were hidden. This is the same "change the bank account" step, in a different kind of company.
- **Coinbase (March–May 2021).** Stolen passwords plus a flaw in SMS account recovery got attackers past two-factor authentication. Funds were moved out of at least 6,000 accounts. This shows why behaviour checks matter even after a correct password *and* code.

---

## Sources

- [BleepingComputer: 18-year-old charged with hacking 60,000 DraftKings accounts](https://www.bleepingcomputer.com/news/security/18-year-old-charged-with-hacking-60-000-draftkings-betting-accounts/)
- [BleepingComputer: US charges two more suspects with DraftKings account hacks](https://www.bleepingcomputer.com/news/security/us-charges-two-more-suspects-with-draftking-account-hacks/)
- [CNBC: Teen charged with hacking DraftKings](https://www.cnbc.com/amp/2023/05/18/teen-charged-with-hacking-sports-betting-site-bragged-fraud-is-fun-feds-say.html)
- [The Register: $600k stolen from DraftKings gamblers](https://www.theregister.com/security/2023/05/20/teen-in-court-after-600k-stolen-from-draftkings-gamblers/404815)
- [SecurityWeek: Two more individuals charged for DraftKings hacking](https://www.securityweek.com/two-more-individuals-charged-for-draftkings-hacking/)
- [Security Affairs: DraftKings hacker sentenced](https://securityaffairs.com/?p=190943)
- [FBI IC3 PSA: Payroll diversion (2018)](https://www.ic3.gov/media/2018/180918.aspx)
- [Coinbase customer notification, California AG (2021)](https://oag.ca.gov/system/files/09-24-2021%20Customer%20Notification.pdf)
- [The Record: Hackers bypass Coinbase 2FA](https://therecord.media/hackers-bypass-coinbase-2fa-to-steal-customer-funds/)
