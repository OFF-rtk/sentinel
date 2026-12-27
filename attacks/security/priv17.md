# PRIV-17: skipping batch numbers costs nothing
- **Result**: real. Run 2026-12-27 on `026b149`, isolated local stack. This code is the same in `v2.1` (diff read).
- **What was done**: sent batch 1 (20 keystrokes), then batch 15.
- **Expected**: half a strike, as the code intends. **Actual**: 0.0 strikes, and the 40 waiting events were wiped (6 new ones remain).
- **How bad**: medium. A client can clear its own collected typing whenever it likes.
- **Suggested fix**: add the strike inside `update_session`, on the freshly read session.
- **Files**: `test_priv17_skipped_batches.py`, `results/priv17-output.txt`
