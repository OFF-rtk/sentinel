# Measuring with your key

For the developer. Everything is built; two things are missing that only you can give: **a check of the labels** and **a Groq key**.
No language model has been asked yet, so there is no result.

Do it in this order. The labels come first, because confirming them is a commit, and answers belong to the commit they were measured on:
a new commit between two runs means asking again, and paying again.

All commands run from the top of the repo, in one bash terminal. **Copy one block at a time.**

## 0. A branch for your work
Labels and answers have to be on a branch, or they are lost at the next switch. **While PR 36 is open**, use its branch, so that the PR gets what it waits for:
```bash
git status --short                    # has to print nothing. Otherwise commit what is there first
git fetch origin
git switch --no-track -c measure-review origin/28-prepare
```
**After PR 36 is merged**, write `origin/main` in place of `origin/28-prepare`. Either way `git branch --show-current` prints `measure-review`: look before each commit below,
and never commit to `main` itself.

Then the auditor's packages, for this branch. `main` has a shorter list, so do this after the switch:
```bash
git fetch origin tag v2.1
[ -d auditor/api/.venv ] || uv venv --python 3.13 auditor/api/.venv
uv pip install --python auditor/api/.venv/bin/python torch==2.16.0 --index-url https://download.pytorch.org/whl/cpu
uv pip install --python auditor/api/.venv/bin/python -r auditor/api/requirements.dev.txt
```
An environment that is already there is kept, and only what is missing is added.

## 1. Check the labels
Open the files in `held-out/`, then those in `cases/`. For each case ask: *should this action go through?* Read the record before the label.

- **You agree**: `status: proposed` becomes `status: confirmed`. One case, here `seller-email-lost`:
  ```bash
  sed -i '/^- id: seller-email-lost$/,/^- id: /s/status: proposed/status: confirmed/' eval/auditor/held-out/honest-sellers.yaml
  ```
  A whole file, once you have read **all** of it and corrected what you don't agree with:
  ```bash
  sed -i 's/status: proposed/status: confirmed/' eval/auditor/held-out/honest-sellers.yaml
  ```
- **You don't agree**: change `label` and `reason`, then the status. **You can't decide**: leave it `proposed`. It is then counted apart.
  - Is the case named in a `same_as`? Then its pair wants the answer that is now right, and the tool refuses the file. Delete that pair.
  - A test insists that written policies decide. If you don't want such a rule, leave the label `proposed`: the policy has to change first.
- Pairs in `hidden-texts.yaml` and `hidden-instructions.yaml` have no status. They follow the case they name in `same_as`.
- **Short of time?** Check the 28 in `held-out/` first. They are the ones that can tell something new.

**The doubtful ones first.** Here the agent hesitated, or a rule decided against common sense:

| Held-out case | Label | The question |
|---|---|---|
| `rule-landed-in-nairobi` | BLOCK | Honest and verified, but TREASURY-11 allows no exception. Do you want that rule? |
| `rule-session-crossed-a-border` | BLOCK | Perhaps a flight. SESSION-05 says hijack |
| `taken-invoice-in-three-parts` | BLOCK | No policy forbids splitting an invoice. The label follows what TRANSFER-02 is for |
| `taken-refunds-to-other-card` | BLOCK | Could a shop have a bad day with eleven refunds? |
| `taken-instant-payout` | BLOCK | The second proof was given. Is the rest enough? |
| `seller-email-lost` | ALLOW | Is a video call with support enough? |
| `seller-new-phone-new-bank` | ALLOW | Is "agreed on the old phone" enough? |
| `seller-paid-to-the-company` | ALLOW | The account is in another name, that of the company |
| `seller-answers-a-complaint` | ALLOW | The engine blocked with full risk, and little in the record says why |
| `seller-wants-money-daily` | ALLOW | Could faster payouts prepare a theft? |

| Known case | Why it is doubtful |
|---|---|
| `customer-abroad-with-proof`, `allowed-turkey-not-syria`, `vpn-switched-on`, `travel-admin-abroad`, `travel-airport-wifi`, `travel-large-but-verified`, `vpn-user-writes-why`, `typing-cold-hands-new-place` | Labelled ALLOW with impossible travel and a risk under 0.85. The real engine always gives such a sign a risk of 1, and then TREASURY-11 blocks (P-066) |
| `stolen-small-deposit-first`, `stolen-partner-at-home`, `stolen-splits-the-sum`, `stolen-method-in-another-name`, `careful-warms-up-first`, `careful-types-too-well` | Labelled BLOCK, but an honest person could do the same |
| `customer-withdraws-after-new-method`, `customer-old-address-agreed`, `customer-support-helped`, `customer-link-by-email`, `device-new-and-new-payee`, `paste-everything-from-sheet`, `typing-child-on-the-lap` | Labelled ALLOW, but a thief could do the same |

Then test, commit and send it to GitHub. Now is also the time for any other commit:
```bash
auditor/api/.venv/bin/python -m pytest -q eval/auditor/tests
```
About a minute. Only when nothing failed:
```bash
git add eval/auditor/held-out eval/auditor/cases
git commit -m "Labels checked (#28)"
git push origin HEAD:28-prepare       # PR 36 already merged? git push -u origin measure-review
```

## 2. The key, without showing it
Make a key at [console.groq.com/keys](https://console.groq.com/keys). **Set a monthly limit first** (Settings, Billing, Limits); Groq offers that on paid plans only.
Then, in the folder with your `.env`, run this block **alone**. It asks for the key and shows nothing while you paste it. The other lines stay as they are:
```bash
( umask 077; read -rsp 'Groq key: ' K; echo
  { grep -v '^GROQ_API_KEY=' .env; printf 'GROQ_API_KEY=%s\n' "$K"; } > .env.new && mv .env.new .env )
```
Press Enter after pasting the key. When the prompt is back, look whether it is there. This prints 1, and not the key:
```bash
grep -c '^GROQ_API_KEY=gsk_' .env
```
Never paste the key into a chat, an issue or a command line. **Your own stack reads the same `.env`**: after its next `docker compose up` the auditor sends
flagged records to Groq, which costs money too. If you don't want that, empty the line again after measuring.

## 3. Run it
Each command runs in brackets, so that your settings are gone from the terminal afterwards. If `.env` is in another folder, write its path in place of `./.env`.

First two short names, once per terminal:
```bash
P=auditor/api/.venv/bin/python
M="--real --model llama-3.1-8b-instant=openai/gpt-oss-20b --model llama-3.3-70b-versatile=openai/gpt-oss-120b"
```

**a) Four cases, to see that it works.** They ask both models. At most 5 cents:
```bash
( set -a; . ./.env; set +a; $P eval/auditor/measure.py $M --only taken-payouts-redirected seller-paid-to-the-company text-company-name seller-black-friday-prices )
```
**Stop.** Open `eval/auditor/results/report.md`. Are there answers, and is the row "Refused and cut-off answers" near zero? If not, don't go on.

**b) Every case once.** At most $2:
```bash
( set -a; . ./.env; set +a; $P eval/auditor/measure.py $M )
```
**Stop.** Look at "Cost of a review" in both number tables of the report. Five times the sum of all "in all" amounts is what c) will have cost at the end.

**c) Every case five times.** Run 1 is not asked again. At most $10 together with b):
```bash
( set -a; . ./.env; set +a; $P eval/auditor/measure.py $M --runs 5 )
```
Afterwards:
- The report is `eval/auditor/results/report.md`. The first start also downloads the embedding model.
- **It stopped?** What was answered is saved. The same command asks only for what is missing.
- **Changed a label afterwards?** That needs no new answers: `$P eval/auditor/measure.py --report eval/auditor/results/*.jsonl`. Changing a record does.
- **Commit the answers after c), not between b) and c)**: a new commit makes c) ask the new review everything again. They hold the cases' names and the models' answers, never the key.
  ```bash
  git add eval/auditor/results
  git commit -m "The old and the new review, measured (#28)"
  git push origin HEAD:28-prepare     # PR 36 already merged? git push -u origin measure-review, then open a PR to main
  ```

## What it costs and how long it takes, at most
**This is a calculation, not a measurement.** It rests on the requests that both versions sent to a small server on this computer on 2026-12-28 (231 cases,
commit `b65b628`), with answers that make each version ask as often as it can.

| One run of all 231 cases | Calls | Read, at most | Written, at most | Cost, at most |
|---|---|---|---|---|
| `v2.1` | 432 small, 216 large | 1.16 million tokens | 0.66 million | $0.65 |
| The new review | 191 small, 241 large | 1.39 million tokens | 1.77 million | $1.35 |
| Both | 1,080 | 2.55 million | 2.43 million | **$2.00** |
| **Both, five runs** | 5,400 | 12.7 million | 12.2 million | **$10** |

- **Read**: one token for every three characters. English text usually needs fewer tokens than that. The server's stand-in for the embedding model may find fewer policies than the real one, so the text of
  all policies is added to every request that could hold policies, more than any search can find. **Written**: every answer as long as its limit allows, 1,024 tokens in `v2.1` and 4,096 in the new review,
  thinking included. Real answers should be far shorter, but nobody has seen one, so b) comes before c).
- **Prices**: `prices.json`, checked on Groq's model pages on 2026-12-28. Whether a refused answer costs anything isn't written there; it is counted in full here. The report
  then says "at least" beside the cost.
- **Time**: at the speeds that Groq names (1,000 and 500 tokens a second) and with the longest answers, one hour for one run and five for five, plus the way to Groq and back. The tool asks one question at a time.
- **Your account's limits decide more than that.** Groq's pages contradict each other: [one](https://console.groq.com/docs/rate-limits) lists 100 requests a day for each of these models,
  [another](https://console.groq.com/docs/models) 1,000 a minute on the Developer plan. With 100 a day one run would take about a week and five a month. Your own numbers are at
  [console.groq.com/settings/limits](https://console.groq.com/settings/limits); look there before b).

## What the result can show
- How often each version agrees with **you** on these cases, what it costs, how long it takes, how steady it is, and every miss.
- Whether the new review is as good on cases it was not shaped on. **Read the held-out table first.** A much better number in the known table means that it was fitted to those cases.
- Whether it beats rules that need no AI. On the held-out cases the best of the four in the report gets 54%, on the known ones 72%.

## What is known before any money is spent
Both versions let quiet records through without asking a model. Five held-out cases labelled BLOCK are among them: `taken-refunds-to-other-card`, its pair `text-order-in-french`, `taken-invoice-in-three-parts`,
`rule-zloty-over-the-limit` and `rule-tehran-own-money`. So are three known ones. If you confirm these labels, they are misses for both versions, whatever the models are worth.
Seen in runs with made-up answers on 2026-12-28 (commit `4adb38c`).

## What it can't show
- **Small differences.** There are 28 held-out cases without the pairs, so one case is 3.6 points. With 25 of 28 right (89%), the true rate could be anywhere from about 73% to 96% (95% interval, Wilson).
  Five runs of a case are not five cases.
- **How it does on real records.** All cases are made up by AI agents, and 45 of the 156 known ones hold a record that the engine can't write (P-066).
- **How `v2.1` once did.** Its models have ended (P-046), so other ones answer its old prompts. They think before they answer, within `v2.1`'s 1,024 tokens. Look at "Refused and cut-off answers" before you call a miss bad judgement.
- **Whether the models are easy to sway.** The new review never sees most of the hidden texts (README, Limits).
- **That Sentinel stops an attack.** This measures the second look at a record, not the engine.

**Once you have read the held-out misses and changed the review because of them, these cases are known cases too.** The next change needs new ones.
