# P-011, PRIV-11, PRIV-19: the AI's answer alone lifts and sets bans
- **Result**: the enforcement part is real. Whether log text can talk the real model into an answer: not tested (needs a language model key). Run 2026-12-27 on `026b149`; the enforcement and judge logic is the same in `v2.1` (read).
- **What was done**: ran the auditor's own review function in its container, with the AI's answer fixed by the test.

| Engine said | AI's answer | Expected | Actual |
|---|---|---|---|
| BLOCK | ALLOW | ban stays for a person to decide | ban deleted |
| ALLOW | BLOCK | no ban | banned for 1 hour |
| CHALLENGE | second model's text unreadable | no ban | banned for 1 hour |
| ALLOW (control) | ALLOW | no ban | no ban |

- **How bad**: high. A wrong, manipulated or garbled answer changes real access with no person involved.
- **Not run**: PRIV-9 (what is sent to the hosted model), the dropped case on an error.
- **Suggested fix**: the AI only recommends; fixed rules act, and only a person lifts a ban; an unreadable answer goes to a person.
- **Files**: `test_p011_priv11_priv19_auditor.py`, `auditor_inside.py`, `results/p011-output.txt`. Set `SECTEST_STACK` to the test clone's folder.
