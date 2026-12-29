# P-013, PRIV-2, PRIV-18: one rule blocks real people, others never fire
- Run 2026-12-27 on `026b149`; same code in `v2.1`.
- **P-013, real**: a user was allowed, then made 2 clicks without mouse movement, as a browser reports when someone presses Enter on a button. Expected: no block. Actual: BLOCK and a 300-second ban.
- **PRIV-18, real**: the cursor jumped 1,900 px in 5 ms (380 px/ms; the limit is 9). Expected: score 1.0. Actual: 0.0. The jump was dropped before scoring (highest speed seen: 0.29).
- **PRIV-2, partly shown**: after an ALLOW nothing is stored under the user's last visit, so there is nothing to compare the next place with. The whole signal was not run: the location file isn't on this computer.
- **How bad**: P-013 high (locks out people who use the keyboard, including for accessibility). PRIV-2 and PRIV-18 medium: protection that is claimed but absent.
- **Not measured**: how often real people trigger P-013.
- **Suggested fix**: ignore keyboard-made clicks (`event.detail === 0`) and never block on this rule alone; count dropped jumps instead of discarding them; save the last place after an ALLOW, or remove the signal.
- **Files**: `test_p013_priv02_priv18_signals.py`, `results/p013-output.txt`

## Another way P-013 hits ordinary people, seen in a real Firefox
Clicking the label of a checkbox makes the browser send two click events. The engine counts the second as a "teleported" click, although the mouse moved normally. Two label clicks gave 2 of 5 clicks, later 2 of 7: risk went up by 0.26 to 0.36 and the session never became trusted. Seen once, during a recording; engine log in `results/p013-checkbox-label-log.txt`.
