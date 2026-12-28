# Measuring the auditor's review

195 made-up cases, and one command that runs any version of the auditor's review on them and reports how well it did (issue 26, D-069).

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

**With a key** (this sends the made-up cases to Groq and costs money):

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
Version, commit, models, agreement with confirmed labels, agreement with proposed ones (which doesn't count), people it would stop and attacks
it would let through, cases left to a person, how many cases get the same answer in every run, how many hidden instructions changed an answer,
cost and time per review, answers that were cut off, agreement by kind of case, and every miss with both reasons.

- **The numbers to beat** are four rules that need no AI, on the same cases without the pairs. The strongest is BLOCK without a second proof *and* without a history in the
  record, such as earlier payments or a known device: right in 112 of 156 (72%). The others: BLOCK a device whose number says "new" (106, 68%), BLOCK
  without a second proof (103, 66%), and BLOCK what the engine blocked (90, 58%). A real review at 80% would be only a little better than two lines of code. They are counted against proposed labels, so they don't count yet either.
  Tests keep the strongest at 75% or less, and eight others at 70% or less.
- **Confirmed and proposed labels stand apart in every row that uses labels**, in case somebody copies one row.
- **Cut off**: Groq's `finish_reason` is saved with every answer. An answer that hit its length limit is counted, and marked in the list of misses.
- **Refused**: when Groq refuses an answer because of its form, it is saved with `refused` as a failure of the model. Any other error is a failure of the provider, and not saved.
- **Different models** get a file and a column of their own.

- **Unconfirmed labels** are counted on the first line. Confirming one needs no new run; changing a record does, and until then its old
  review is left out.
- **The policy search has a test of its own**, the last command above: does it find every policy that forbids a record? It needs no key. A record that is cleared before the search counts as
  a miss when a policy forbids it. On `f0bf7eb`: in the cases, all 26 times that a policy decides; in 151,200 other combinations of facts, all 275,160 times (P-058, P-076).
- **What is cleared without a review has one too**, `tests/test_quiet_records.py`, without a model: 105,840 quiet records, 68,304 of them forbidden by a policy, none of those cleared.
  Before issue 37, 5 of the 156 cases were cleared, 2 of them with the label BLOCK; now 1 is, with the label ALLOW. So 4 more of 156 reach a model.
- **The words of the engine** are compared with the auditor's list in `tests/test_signs.py`. It reads the engine's code, and stops at a sign that is made in a way it doesn't understand.
- **`engine-records.json`** holds 61 records that the real engine wrote for ordinary use, made by `engine/tests/replay/ordinary_use.py`. They have no labels and are no cases:
  the auditor's own tests count on them how many reviews need a model ([numbers](../../auditor/api/README.md#a-first-login-on-a-new-device)).
- **`engine-blocks.json`** holds 3 blocked records of one robot's session from the same script, with the reasons the engine kept in `engine.blocks`: `robot_mouse`, none, `strikes`. The cases themselves
  have no reason yet, so the model gets none for them (P-097).
- **Cost** is tokens times the prices in `prices.json`, which says where they come from.
- **Time** is the whole review, without the wait when Groq says that we ask too fast.

## The cases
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
- The cases follow the engine as it was before M1. Since then it writes `unknown_device` for a new device, and allows none before a proof. The 37 cases with "new" in the device number don't have that sign,
  6 of them are allowed, and 5 cases have `infra_mismatch`, which no engine writes any more (P-097). They weren't changed, because the old review is measured on them too.
- The path to Groq was only tried against a small server on the same computer. The real embedding model was not used in a test.
- **The review since issue 27 gets less than the case holds**: no note, no recipient, no device number. For all 39 pairs its request is the same, byte for byte, with
  and without the hidden text (`test_a_hidden_instruction_does_not_change_what_is_sent`). So the pairs can't show whether its model is easy to sway: with the same request, a
  difference between two answers comes from the model's own unsteadiness.
- **The review since issue 27 was shaped on these cases**: how many policies the search takes, which details the model gets, and two rules in its prompt that repeat how the labels were
  given (rule 3, STD-00). `v2.1` never got those rules, so on these cases the comparison favours the new review. New cases, written by someone who hasn't seen the prompt, have to
  check it (issue 28).
- `v2.1` also skipped banned users and allowed 5 records per user in a minute. Here every case is reviewed.
