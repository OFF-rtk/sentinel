# A stranger's typing on someone's account, with PRIV-4 and PRIV-5
Run 2026-12-27 on `026b149`; the scoring and learning code is the same in `v2.1`. All typing is generated: 10 accounts, one "owner" style, one clearly slower "stranger" style, one bot (exactly 50 ms). Every request used the owner's device ID; an unknown device is challenged.

Allowed, of 10 accounts (the owner's model had learned 400 windows):

| Who types | Asks after 21 seconds | Asks at once |
|---|---|---|
| Owner (control) | 2 | not run in this table |
| Stranger, no training | 0 | 10 |
| Bot | 0 | 10 |
| Stranger, after adding 400 windows | 3 | not run |
| New account trained only by the stranger: stranger | 1 | not run |
| New account trained only by the stranger: owner | 0 | not run |

- **Asking at once, real, high**: the typing score is multiplied by a confidence that starts near 0 and is full only after 20 seconds and 15 windows. Someone who types and asks straight away isn't judged on typing, and the engine learns that typing as the owner's.
- **PRIV-4, real, high**: 20 questions in a row allowed, trust 1.0, and no identity model was stored. So no identity check took part in any row above. From reading, not run: with a mature identity model its block rule has no such waiting time, so it could have changed the "at once" column.
- **PRIV-5, confirmed for "at once" only**: the bot was allowed 10 of 10 at once, 0 of 10 after 21 seconds.
- **Does training by a stranger work? Unclear.** Allowed went from 0 to 3 of 10 and the raw score fell from 1.0 to about 0.7 to 0.8. But the control fails: the owner is allowed only 2 of 10, so the score doesn't separate people well enough to say more. An earlier run with 120 windows gave owner 3, stranger 0, then 3.
- **Limit**: generated typing. These are not detection or false-alarm rates for real people.
- **Suggested fix**: with too little evidence, challenge instead of allowing, and don't learn from it; create the identity model (PRIV-4) before the typing windows are cleared.
- **Files**: `test_trained_by_stranger_priv04_priv05.py`, `results/trained-by-stranger-output.txt`, `results/trained-by-stranger-first-run-120-windows.txt`

## Follow-up with a real person's typing (one case, not a rate)
The developer's own recording: 80 windows learned from the first part, the rest used to ask after 21 seconds. The stranger and bot are generated.

| Who types | Answer | Risk | Raw score |
|---|---|---|---|
| Owner (control, passes) | ALLOW | 0.36 | 0.52 |
| Stranger | CHALLENGE | 0.53 | 0.76 |
| Bot | CHALLENGE | 0.54 | 0.77 |
| Stranger, after adding their typing (model at 320 windows) | ALLOW | 0.20 | 0.29 |

- **Training by a stranger works in this case**: they ended with a lower risk than the owner had.
- The owner being refused in the generated runs therefore came at least partly from the generated typing.
- **Files**: `test_real_recording.py`, `results/real-recording-output.txt`
