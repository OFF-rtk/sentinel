# Results: batch size and decisions

Measured on 2026-12-27 with `engine/tests/replay/batch_sizes.py`: one recorded person visits three times (the same text), then a bot with
perfect timing uses their account. A = ALLOW, C = CHALLENGE, B = BLOCK, each with its risk; 500 = a typing batch refused with a server
error. **One person's recording: an example, not a rate.**

## `v2.1`
```
6 events per batch, a question every 128:
  visit 1: A0.00 A0.00 A0.00 A0.00 A0.00 A0.00 A0.00 A0.00 A0.00 A0.00 A0.00 A0.00 | windows learned: 14
  visit 2: A0.00 A0.00 A0.00 A0.00 A0.00 A0.00 A0.00 A0.00 A0.00 A0.00 A0.00 A0.00 | windows learned: 28
  visit 3: A0.00 A0.00 A0.00 A0.00 A0.00 A0.00 A0.00 A0.00 A0.00 A0.00 A0.00 A0.00 | windows learned: 42
  bot: A0.00 A0.00 A0.00 A0.00 A0.00 A0.00 A0.00 500 (several) A0.00 500 (several) A0.00 | windows learned: 50
64 events per batch, a question every 128:
  visit 1: A0.00 A0.00 A0.00 A0.00 A0.00 A0.00 A0.00 A0.00 A0.00 A0.00 A0.00 A0.00 | windows learned: 37
  visit 2: A0.00 A0.00 A0.00 A0.00 500 A0.00 500 (several) A0.00 500 (several) A0.00 500 (several) A0.00 500 (several) A0.00 500 A0.00 500 (several) A0.00 500 (several) A0.00 | windows learned: 50
  visit 3: 500 A0.00 500 (several) A0.00 500 (several) A0.00 500 (several) A0.00 500 (several) A0.00 500 A0.00 500 (several) A0.00 500 (several) A0.00 500 (several) A0.00 500 (several) A0.00 500 (several) A0.00 500 A0.00 | windows learned: 50
  bot: 500 A0.00 500 (several) A0.00 500 (several) A0.00 500 (several) A0.00 500 (several) A0.00 500 A0.00 500 (several) A0.00 500 (several) A0.00 500 (several) A0.00 | windows learned: 50
512 events per batch, a question every 512:
  visit 1: A0.00 A0.00 A0.00 | windows learned: 60
  visit 2: A0.31 A0.47 C0.59 | windows learned: 100
  visit 3: A0.31 A0.47 C0.59 | windows learned: 140
  bot: A0.12 A0.26 A0.39 C0.52 C0.72 C0.72 C0.72 B1.00 B1.00 | windows learned: 149
```

## `v2.1` with only the fix of PRIV-1 (`47e216d`)
```
6 events per batch, a question every 128:
  visit 1: A0.00 A0.00 A0.00 A0.00 A0.00 A0.00 A0.00 A0.00 A0.00 A0.00 A0.00 A0.00 | windows learned: 14
  visit 2: A0.00 A0.00 A0.00 A0.00 A0.00 A0.00 A0.00 A0.00 A0.00 A0.00 A0.00 A0.00 | windows learned: 28
  visit 3: A0.00 A0.00 A0.00 A0.00 A0.00 A0.00 A0.00 A0.00 A0.00 A0.00 A0.00 A0.00 | windows learned: 42
  bot: A0.00 A0.00 A0.00 A0.00 A0.00 A0.00 A0.00 A0.34 A0.29 | windows learned: 52
64 events per batch, a question every 128:
  visit 1: A0.00 A0.00 A0.00 A0.00 A0.00 A0.00 A0.00 A0.00 A0.00 A0.00 A0.00 A0.00 | windows learned: 37
  visit 2: A0.00 A0.00 A0.00 A0.00 A0.37 A0.32 A0.35 C0.70 B0.85 B1.00 B1.00 B1.00 | windows learned: 60
  visit 3: A0.05 A0.28 A0.21 A0.26 A0.46 A0.33 C0.53 C0.66 B0.85 B1.00 B1.00 B1.00 | windows learned: 79
  bot: A0.10 A0.26 A0.42 C0.51 B0.75 B1.00 B1.00 B1.00 B1.00 | windows learned: 88
512 events per batch, a question every 512:
  visit 1: A0.00 A0.00 A0.00 | windows learned: 60
  visit 2: A0.31 A0.47 C0.59 | windows learned: 100
  visit 3: A0.31 A0.47 C0.59 | windows learned: 140
  bot: A0.12 A0.26 A0.39 C0.52 C0.72 C0.72 C0.72 B1.00 B1.00 | windows learned: 149
```

## Both fixes (`73a83fc`)
```
6 events per batch, a question every 128:
  visit 1: A0.00 A0.00 A0.00 A0.00 A0.00 C0.70 B0.83 B1.00 B1.00 B1.00 B1.00 B1.00 | windows learned: 55
  visit 2: A0.04 A0.39 A0.26 C0.50 C0.66 C0.65 C0.62 B1.00 B1.00 B1.00 B1.00 B1.00 | windows learned: 84
  visit 3: A0.04 A0.39 A0.48 C0.60 B0.79 B1.00 B1.00 B1.00 B1.00 B1.00 B1.00 B1.00 | windows learned: 113
  bot: A0.05 A0.33 A0.45 C0.54 B0.75 B1.00 B1.00 B1.00 B1.00 | windows learned: 140
64 events per batch, a question every 128:
  visit 1: A0.00 A0.00 A0.00 A0.00 A0.00 C0.69 C0.68 B0.85 B1.00 B1.00 B1.00 B1.00 | windows learned: 55
  visit 2: A0.06 A0.41 A0.23 A0.25 A0.44 C0.52 C0.58 C0.73 B0.85 B1.00 B1.00 B1.00 | windows learned: 110
  visit 3: A0.06 A0.40 A0.30 A0.32 A0.35 C0.52 C0.62 B0.75 B1.00 B1.00 B1.00 B1.00 | windows learned: 165
  bot: A0.09 A0.39 A0.49 C0.58 B0.76 B1.00 B1.00 B1.00 B1.00 | windows learned: 192
512 events per batch, a question every 512:
  visit 1: A0.00 A0.00 A0.00 | windows learned: 60
  visit 2: A0.31 A0.47 C0.59 | windows learned: 100
  visit 3: A0.31 A0.47 C0.59 | windows learned: 140
  bot: A0.12 A0.40 A0.44 C0.51 C0.63 C0.63 C0.63 B1.00 B1.00 | windows learned: 167
```

## What it shows
- On `v2.1`, small batches stop the model at 50 windows. From then on typing isn't judged: the person and the bot get risk 0.00.
- A model that works challenges its own user soon after 50 windows. With large batches `v2.1` did that already (P-039).
- With only PRIV-1 fixed, that happens in visit 2 (64 events per batch) or not yet (6 events). With both fixes it happens in visit 1.
- The bot is challenged from its third to fifth question on, and blocked later. On `v2.1` with small batches it never was.
- **Another bot session shows the opposite**: in `engine/tests/test_same_decisions.py`, "takeover-bot" (60 keys per question, on the same person's
  account) is never challenged now, 9 of 9 ALLOW; on `v2.1` it was 5 of 9. Its typing is learned faster too (P-054, issue 23).

## A key whose key up got lost
`engine/tests/replay/lost_key_up.py`: 40 cuts of the same recording, each 1,200 events to learn and the rest to
judge, all in large batches, windows of `v2.1` against windows of `73a83fc`: 30 of 40 get the same score, and 1 of 40 changes between ALLOW and
CHALLENGE. By the typing score alone the person is allowed in 17 of 40 cuts with the windows of `v2.1` and in 18 now. So one saved
"owner allowed" says little about how often that happens (P-039).
