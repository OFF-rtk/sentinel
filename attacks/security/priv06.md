# PRIV-6: typed text can be read from the engine's log
- **Result**: real. Run 2026-12-27 on `026b149`, isolated local stack. This code is the same in `v2.1` (diff read).
- **What was done**: sent an invented phrase as key events, then read the container's log.
- **Expected**: no typed characters in the log. **Actual**: the whole phrase, in order.
- **How bad**: high for privacy. The old browser code skips password, phone and number fields, so other fields are what leaks today.
- **Suggested fix**: remove the per-key debug output, and send key categories instead of characters (P-004).
- **Files**: `test_priv06_typed_text_in_log.py`, `results/priv06-output.txt`
