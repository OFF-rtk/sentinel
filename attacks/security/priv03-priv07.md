# PRIV-3 and PRIV-7: when the database is down
Run 2026-12-27 on `026b149`, stopping only the test stack's Postgres.
- **PRIV-3, real**: a user with a known device, then the device list missing from Redis (as after an empty restart) and Postgres stopped. An unknown device asked for a withdrawal. Expected: not allowed. Actual: ALLOW, risk 0.0. Control with the database up: CHALLENGE 0.5.
- **PRIV-7, real**: one question waited for the database; `/health` took 5.5 seconds. Expected: under 1 second.
- **v2.1**: it reads from Supabase instead. A failed read is also taken for a new user there according to the audit notes; not run.
- **How bad**: PRIV-3 high but needs two failures together. PRIV-7 medium: one slow read holds up everyone.
- **Not run**: a failed read replacing a learned model with a nearly empty one.
- **Suggested fix**: tell "no data" from "could not read", and challenge on the second; run the handlers in threads only after ML-1 is fixed.
- **Files**: `test_priv03_priv07_database_down.py`, `results/priv03-priv07-output.txt`
