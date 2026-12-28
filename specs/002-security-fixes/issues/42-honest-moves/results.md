# Results: Honest movements are not taken for a robot

Before is `752db15`. All events are made up, except the recordings in the fixed sessions: examples, no rates. How often real people do this is for M3.

## Every changed decision
The fixed sessions (`engine/tests/test_same_decisions.py`), one letter per question: Allow, Challenge, Block, - for refused while blocked. Three sessions were added for this issue.
No older session changes.

| Session | `v2.1` | Before | Now |
|---|---|---|---|
| `edge`: along the left edge, x always 0, known device | BBBB | BB-- | AAAA |
| `edge-stranger`: the same, on a device nobody proved | BBBB | BB-- | CCCC |
| `jump-and-clicks`: a jump, then clicks without movement, known device | CBBB | CBB- | CCCC |

One question on a known device, `engine/tests/replay/visits.py honest`:

| What the person does | Before | Now |
|---|---|---|
| 2 to 5 clicks without movement and one jump | BLOCK, 4 of 4 | CHALLENGE, 4 of 4 |
| the same number of clicks alone | CHALLENGE | CHALLENGE |
| one click and one jump | CHALLENGE | CHALLENGE |
| the edge, 350, 600 and 1,000 px | BLOCK, 15 of 15 | ALLOW, 15 of 15 |
| the edge, 250 px; or x moves by about a pixel | ALLOW, 25 of 25 | ALLOW, 25 of 25 |

## Other honest lines (P-091)
Counted as a robot, of 10 lines of 40 points each, `engine/tests/replay/honest_lines.py`.

| Line | Before | Now |
|---|---|---|
| x never changes; the same there and back | 10 | 0 |
| the edge, 1 or 2 points 1, 2 or 3 pixels off | 10 each | 0 |
| the edge, 4 points 1 pixel off | 10 | 0 |
| the edge, 4 points 2 or 3 pixels off, or 10 points 1 to 3 pixels off | 0 | 0 |
| **the edge, one point 4 or 6 pixels off** | 10 each | **10 each** |
| the edge, one point 8 pixels off, or 2, 4 or 10 points 4 to 8 pixels off | 0 | 0 |
| **exactly 45 degrees** | 10 | **10** |
| straight at 1, 5, 10, 20, 30, 40 or 44 degrees, in whole pixels | 0 | 0 |
| **a shaky circle that ends on its first pixel** | 10 | **10** |
| the number pad as a mouse, along the screen, browser clock 0.1 or 1 ms | robot | no robot |
| the same with a clock of 0.005 ms | robot | robot |
| the same, diagonal, any clock | robot | robot |

In our recording of a person (`human_mouse_recording.csv`), 224 strokes are over 300 px. None is within 5 pixels of level or upright, and none ends within 10 pixels of its start.

## The attack study
The 8 files about the mouse, the signals and the takeover on an isolated copy of `6e9d7d0`: all pass (`attacks/security/results/after-issue-42/`). The takeover: stranger allowed 0 of 10, owner
10 of 10. The two new tests failed on `ed50afc`, without this change. The other 13 files weren't run again; they don't touch these rules, except that some use the diagonal robot line, which still blocks.

## What it costs
- A bot that jumps and clicks without movement gets CHALLENGE for ever instead of a BLOCK, and its device isn't strict afterwards.
- A bot that moves only level or upright (within 3 pixels) with uneven steps isn't noticed by its mouse. On an unknown device it never gets an ALLOW; on a known one it does, as did one with a slightly
  shaky line before.
