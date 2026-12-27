# PRIV-1: the typing model breaks at exactly 50 windows
- **Result**: real. Run 2026-12-27 on `026b149`, isolated local stack. This code is the same in `v2.1` (diff read).
- **What was done**: taught a new user's model exactly 50 windows (20 + 20 + 10), then sent 3 more normal typing batches.
- **Expected**: 204 each time, and the model keeps learning.
- **Actual**: 500, 500, 500; still 50 windows. Engine log: `'<=' not supported between instances of 'float' and 'NoneType'`.
- **Control (passes)**: a model that jumped from 40 to 60 windows works and reached 120.
- **Follow-up, small batches**: 5 made-up users sent 3 keystrokes per batch with a question about every 51 keystrokes. All 5 learned one window at a time, stopped at exactly 50 and got their first 500 at keystroke 2,601. Of 1,020 batches each, 60 failed.
- **How bad**: critical for the product. With small batches every user in the test reached it, and it doesn't heal by itself.
- **Suggested fix**: treat an empty quantile as "no data yet" in `_compute_percentile_risk` (`engine/core/models/keyboard.py`).
- **Files**: `test_priv01_model_stops_at_50.py`, `results/priv01-output.txt`; `test_priv01_small_batches.py`, `results/priv01-small-batches-output.txt`
