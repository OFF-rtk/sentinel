# PRIV-8: someone else's block locks the owner out
- **Result**: real. Run 2026-12-27 on `026b149`, isolated local stack. The ban code is the same in `v2.1`.
- **What was done**: the owner used their account normally and was allowed. A second session on another device sent 3 clicks without mouse movement under the owner's user ID and was blocked. The owner then tried again.
- **Expected**: only the second session is stopped.
- **Actual**: the owner got BLOCK, mode BANNED, for 300 seconds. The ban is stored as `blacklist:<user id>`.
- **Control (passes)**: the same steps with mouse movement before the second session's clicks: it gets CHALLENGE, and the owner keeps access.
- **How bad**: high together with P-010: knowing a user ID is enough, and it can be repeated. With authentication, a thief who logs in and gets blocked still locks the owner out.
- **Not run**: the auditor extending the ban to 1 or 24 hours (PRIV-19).
- **Suggested fix**: ban the session or device, not the user ID; restrict the account only through step-up.
- **Files**: `test_priv08_ban_locks_out_victim.py`, `results/priv08-output.txt`
