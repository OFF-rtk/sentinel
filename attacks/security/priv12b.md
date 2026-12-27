# PRIV-12, second part: a repeated question ID returns an old answer
- **Result**: real. Run 2026-12-27 on `026b149`, isolated local stack. This code is the same in `v2.1` (diff read).
- **What was done**: got ALLOW for viewing a balance, then sent 3 clicks without mouse movement, then asked about a withdrawal with the same `eval_id`.
- **Expected**: judged again, or refused. **Actual**: ALLOW.
- **Control (passes)**: the same steps with a new `eval_id` give BLOCK.
- **How bad**: high if the caller can choose `eval_id`; low if the app's backend always makes a new one.
- **Suggested fix**: store each answer under its `eval_id` with a fingerprint of the question; refuse a mismatch.
- **Files**: `test_priv12_repeated_question.py`, `results/priv12b-output.txt`
