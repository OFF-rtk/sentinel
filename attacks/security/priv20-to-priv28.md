# PRIV-20, 21, 23, 24, 26, 27, 28
Run 2026-12-27 on `026b149`. The engine code involved is the same in `v2.1`, except the audit storage (PRIV-21, PRIV-26 records), which used Supabase there and was not compared. All seven are real; every control passes.

| Hole | What was done | Expected | Actual | Control |
|---|---|---|---|---|
| PRIV-20 | 15 questions without a device ID on a trained account, then an unknown device | CHALLENGE | 15 ALLOW, trust 0.9, then ALLOW at risk 0.5; device saved as known | unknown device in a new session: CHALLENGE; known device: ALLOW |
| PRIV-21 | a NUL character in `resource_target` | refused, or recorded | HTTP 200, 0 audit records, 0 waiting for review | normal text: 1 and 1 |
| PRIV-23 | 50 keys pressed, none released, new user | CHALLENGE, nothing learned | ALLOW, 1 window learned | no typing: CHALLENGE; 50 pairs: ALLOW |
| PRIV-24 | unknown device, 3 challenges, one batch of 20 windows, model at 20 | nothing learned | 40 windows learned (stops once the model reaches 50) | one ALLOW learns 20 once |
| PRIV-26 | 60 quick calls as a banned user | some refused | 0 refused, 60 records in 0.1 s | not banned: 50 refused, 10 records |
| PRIV-27 | a session that would be blocked, `session_start_time` of 1e20 | refused, or blocked | HTTP 500, 0 strikes, no ban, no record | normal time: BLOCK, ban, 1 record |
| PRIV-28 | bad typing (score 1.0), then a good batch dated 1 hour ahead | score fades slowly | score 0.34, the new batch's own | normal time: 0.79 |

- **Files**: `test_priv20_to_priv28.py`, `results/priv20-28-output.txt`
