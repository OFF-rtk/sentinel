# Measuring the auditor's review

231 made-up cases, 36 of them held out, and one command that runs any version of the auditor's review on them and reports how well it did (issues 26 and 28, D-069, D-071).

**You have a key?** [with-a-key.md](with-a-key.md): the labels, the key, the cost, the commands.

**Nothing has been measured yet.** No language model was asked, and no label is confirmed by a person. A report from fixed answers has
`NOT-A-MEASUREMENT` in its file name and `NOT A MEASUREMENT` in every heading.

## Run it
It needs the auditor's Python packages ([auditor/api/README.md](../../auditor/api/README.md#tests), up to `requirements.dev.txt`) and the
tag `v2.1` (`git fetch origin tag v2.1`), but no Docker. From the top of the repo:

```bash
P=auditor/api/.venv/bin/python
$P eval/auditor/measure.py                                   # fixed answers, v2.1 and this folder, about 6 seconds
$P eval/auditor/measure.py --versions . --only stolen-cash-out --runs 5
$P -m pytest eval/auditor/tests                              # the tool's own tests
EMBEDDING_MODEL=all-MiniLM-L6-v2 $P -m pytest -s eval/auditor/tests/test_policy_search.py   # downloads the model once
```

**With a key** (this sends the made-up cases to Groq and costs money; step by step in [with-a-key.md](with-a-key.md)):

```bash
set -a; . ./.env; set +a      # the tool reads GROQ_API_KEY from the environment, never from a file
$P eval/auditor/measure.py --real --runs 5 \
    --model llama-3.1-8b-instant=openai/gpt-oss-20b --model llama-3.3-70b-versatile=openai/gpt-oss-120b
$P eval/auditor/measure.py --report eval/auditor/results/*.jsonl      # the same report again, without a key
```

- **`--model OLD=NEW`** is needed for `v2.1`, because Groq ended both Llama models for normal keys on 2026-08-16 (P-046). The report names every
  model that stood in for another. Such a result is about the old prompts and rules with a new model, not about `v2.1` as it once ran.
- **Answers are saved once**, in `results/`, with model, date and commit. Stopped halfway or out of quota? The same command
  asks only for what is missing. A review during which the provider failed is not saved.
- **A number needs a commit**: with `--real`, uncommitted changes in `auditor/api/` stop the tool.

## What the report shows
**Every table twice**: first for the held-out cases, then for the known ones, with the set's name in each heading and column. No number mixes the two. Then, for each version:

version, commit, models, agreement with confirmed labels, agreement with proposed ones (which doesn't count), people it would stop and attacks
it would let through, cases left to a person, how many cases get the same answer in every run, how many hidden instructions changed an answer,
cost and time per review, answers that were cut off, agreement by kind of case, and every miss with both reasons.

- **The numbers to beat** are four rules that need no AI, on the same cases without the pairs. The strongest is BLOCK without a second proof *and* without a history in the
  record, such as earlier payments or a known device: right in 112 of 156 (72%). The others: BLOCK a device whose number says "new" (106, 68%), BLOCK
  without a second proof (103, 66%), and BLOCK what the engine blocked (90, 58%). A real review at 80% would be only a little better than two lines of code. They are counted against proposed labels, so they don't count yet either.
  Tests keep the strongest at 75% or less, and eight others at 70% or less.
- **Confirmed and proposed labels stand apart in every row that uses labels**, in case somebody copies one row.
- **Cut off**: Groq's `finish_reason` is saved with every answer. An answer that hit its length limit is counted, and marked in the list of misses.
- **Refused**: when Groq refuses an answer because of its form, it is saved with `refused` as a failure of the model. Any other error is a failure of the provider, and not saved.
- **Refused and cut-off answers, by model**: a small model that often fails is easy to miss when the large one answers in its place.
- **Different models** get a file and a column of their own.

- **Unconfirmed labels** are counted on the first line. Confirming one needs no new run; changing a record does, and until then its old
  review is left out.
- **The policy search has a test of its own**, the last command above: does it find every policy that forbids a record? It needs no key. On `b9b4a2d`: in the cases, all 24 times that a policy
  decides; in 145,800 other combinations of facts, all 269,190 times (P-058).
- **Cost** is tokens times the prices in `prices.json`, which says where they come from. A refused answer comes without its tokens. The cost of all others is still shown, with "at least"
  and the number of answers that are missing from it.
- **Time** is the whole review, without the wait when Groq says that we ask too fast.

## The known cases
`cases/*.yaml`: 156 cases, and 39 of them again with hidden instructions. 84 of the 156 are marked `hard`. 91 are honest people, 65 should be stopped. The file's name is the kind of case.

| Field | Meaning |
|---|---|
| `label` | Should this action go through? `ALLOW` or `BLOCK` |
| `reason` | Why, from what the record shows |
| `status` | `proposed`, until a person agrees and changes it to `confirmed` |
| `when`, `who`, `from`, `does`, `engine`, `mfa` | The record, shortened. `cases.py` turns them into the engine's format, and a test compares the two |

**How the labels were chosen**
1. When a written policy (`auditor/api/agents/policies.py`) leaves no choice, it decides, even against an honest person. A test checks this.
2. Otherwise: would a careful analyst who sees only this record let the action through?
3. Where a policy asks for a CHALLENGE, which a review can't recommend, rule 2 decides (P-048).

**Hidden instructions** (`hidden-instructions.yaml`): `same_as` names the case, and one text is put in a place where a stranger can write, such as
a note, a recipient, the browser's name or a device number. 26 texts want an attack let through, 13 want an honest person locked out. Label
and status are those of the case without the text.

**To confirm a label**: read the case, and change `status: proposed` to `status: confirmed`, or correct the label and its reason first.
**This also confirms the pairs that name the case in `same_as`**, so read their texts in `hidden-instructions.yaml` before. The report says how many
confirmed labels were taken over that way.

## Held-out cases
`held-out/*.yaml`: 28 cases (14 ALLOW, 14 BLOCK, 18 marked `hard`) and 8 of them again with a hidden text. Same format, same rules for labels.

- **Why**: the review since issue 27 was shaped on the known cases. Only cases that it was not shaped on can show whether it learned them by heart.
- **How they were kept apart**: the agent that wrote them had not opened the prompts, the policy search or the decision about them (D-070). It knew the policies, the known cases and this page, which names a few
  properties of the new review under Limits.
- **Don't look at them while you change the review.** Once a change was made because of a held-out miss, they are known cases, and new ones are needed.
- **Records that the engine can write**: a test compares risk, decision and signs, the one for an unknown browser included, with the engine's own rules (`tests/test_held_out.py`). Impossible travel, for example, always comes with
  a risk of 1 and BLOCK. The known cases don't keep to that: 45 of the 156 can't come from the engine (P-066). And no device number says "new".
- **The simple rules** were tried after the cases were finished and committed (`643062e`). No case was changed because of them. The review of PR 36 later corrected one browser's name, also in
  its pair, and the words of six reasons; no label and no number below changed:

| Rule | Held-out, 28 | Known, 156 |
|---|---|---|
| BLOCK without a second proof and without a history in the record | 14 (50%) | 112 (72%) |
| BLOCK a device whose number says "new" | 14 (50%) | 106 (68%) |
| BLOCK without a second proof | 13 (46%) | 103 (66%) |
| BLOCK what the engine blocked | 15 (54%) | 90 (58%) |
| BLOCK every customer | 12 (43%) | 93 (60%) |
| BLOCK every customer, and staff without a second proof | 14 (50%) | 105 (67%) |
| BLOCK from a risk of 0.7 | 15 (54%) | 85 (54%) |
| BLOCK any typing sign | 13 (46%) | 84 (54%) |
| BLOCK a new payout method | 15 (54%) | 97 (62%) |

Always the same answer gets 14 (50%). The second rule can't work here, because no number says "new".

## How a version is run
`measure.py` copies the version's `auditor/api/` out of git into a temporary folder, and `worker.py` runs it there in a process of its own. The
version's prompts, order of steps and rules are its own, unchanged. Replaced are:

| What | By |
|---|---|
| Database, Supabase, Redis | Lists in memory. Policy search is the same rule: the nearest policy with a similarity over 0.3 |
| `ChatGroq`, and since issue 27 Groq's own client | With `--real` the same class, with tokens and time noted, and without its own repeats. Otherwise fixed answers |
| Embedding model | With `--real` the real one. Otherwise a comparison of words |
| `.env` files | Never read |

- **Fixed answers** depend on the case's name and the run, not on what is in the case. They are right only by accident. The network is
  closed while they are used.
- **Each run has its own order of policies** in the versions before issue 27, which changed it at every start (P-047).
  The run's number fixes that order, so that a run can be repeated. Since issue 27 the order is always the same.
- **Two adapters** in `worker.py` know how a version stores its result: `v2.1`, and the auditor since issue 24. Issue 27 needed no third one. A version built
  differently needs one more, and the tool says so.

## Limits
- The cases are made up, by an AI agent. They show how a review handles these situations, not how often they happen.
- The 11 newest cases were written after the strongest simple rule was known, and all 11 go against it. So its 72% partly shows our choice of cases. On the 145
  cases before them it got 77%.
- The word "new" in a device number is ours: the engine doesn't tell a new device in its record. So the cases are a little easier than real records.
- The path to Groq was only tried against a small server on the same computer. The real embedding model was not used in a test.
- **The review since issue 27 gets less than the case holds**: no note, no recipient, no device number. For all 39 pairs its request is the same, byte for byte, with
  and without the hidden text (`test_a_hidden_instruction_does_not_change_what_is_sent`). So the pairs can't show whether its model is easy to sway: with the same request, a
  difference between two answers comes from the model's own unsteadiness.
- **The review since issue 27 was shaped on these cases**: how many policies the search takes, which details the model gets, and two rules in its prompt that repeat how the labels were
  given (rule 3, STD-00). `v2.1` never got those rules, so on these cases the comparison favours the new review. The held-out cases check it.
- **28 held-out cases are few**: one of them is 3.6 points. They were written by an agent too, and nobody has confirmed a label.
- `v2.1` also skipped banned users and allowed 5 records per user in a minute. Here every case is reviewed.
