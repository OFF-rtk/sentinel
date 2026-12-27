# Problems and fixes

Everything that went wrong, how it was found, and how we fixed it. Newest at the top of each section.
A problem stays **Open** until its fix is verified by a test, a measurement or a commit.

Entry format:
```
## P-###: short title
- **Status**: Open | Fixed (verified by …) | Won't fix (why)
- **Found**: date, by whom, how
- **What we saw**:
- **Cause**:
- **Fix**: who did what, PR or commit
- **How we know it's fixed**:
- **Lesson**:
```

---

## Open

## P-059: The text of an error could reach the analyst as the reason
- **Status**: Fixed (verified by `test_a_form_that_groq_refuses_is_an_answer_thrown_away` and `test_the_text_of_an_error_stays_out_of_the_case`). Never seen from Groq itself: no key.
- **Found**: 2026-12-28, by the reviewer session of PR 35, with a small local server that answers 400.
- **What we saw**: when Groq refuses what the model wrote, the review failed 3 times with the same model, and the error's text, which can quote the model, became the
  reason the analyst reads. The measuring tool didn't save such a review, so it would have looked missing instead of wrong.
- **Cause**: every error was taken for a failure of the service.
- **Fix**: agent, issue 27: a refused form counts as an answer thrown away, so the larger model is asked, then a person. The measuring tool saves it as `refused`. For any other
  error, the case shows only its kind, such as `BadRequestError (400)`.
- **Limit**: Groq doesn't document all fields of this error. It is recognised by its message or by `failed_generation`; one in another form is still tried 3 times, then a person.
- **Lesson**: an error's text is outside text too.

## P-058: The rule "BLOCK, no exceptions" was never shown for a lone impossible journey
- **Status**: Fixed (verified by `test_every_policy_that_decides_another_record_is_found`, run by hand with the real embedding model on 2026-12-28 on `b9b4a2d`).
- **Found**: 2026-12-28, by the reviewer session of PR 35, with 2,112 records that aren't the cases.
- **What we saw**: TREASURY-11 blocks a risk over 0.85 with `impossible_travel`. The search for that sign found BIO-04 and EXEC-01 first, and the limit of 2 cut TREASURY-11 off.
  In our own 145,800 combinations, 258,870 of 269,190 deciding policies were found; all 10,320 misses were this one.
- **Cause**: no search term said that the risk is high. The two cases with this rule and `impossible_travel` also have a typing sign, whose term finds it, so "24 of 24" hid the gap (P-057).
- **Fix**: agent, issue 27: a risk over 0.7 with one of the three signs that policies name gets a search term of its own. The limit stays 2. Now 269,190 of 269,190, with 7.6 of 12
  policies shown on average.
- **Limit**: the combinations use the names of actions that the policies use, and check only policies that forbid. Whether a policy that permits is found isn't checked. GitHub skips the test.
- **Lesson**: measure a search on other records than those it was built on.

## P-057: The policy search missed the rule about sanctioned countries
- **Status**: Fixed for sanctioned countries; a second gap was found in the review, P-058 (verified by `eval/auditor/tests/test_policy_search.py`, run by hand with the real embedding model on 2026-12-28).
- **Found**: 2026-12-28, agent, while replacing the model's search terms by facts in issue 27.
- **What we saw**: the search takes the nearest policy per term. For "access from country SY" that is EXEC-01 about travelling, and AML-03, which blocks Syria, comes second.
  In the cases of `eval/auditor/`, a policy decides 24 times (nine different policies). With terms made from facts, the search found it 16 times.
- **Cause**: one policy per term, unchanged since `v2.1`. How often it missed one with a model's search terms was never measured.
- **Fix**: agent, issue 27: two per term. Then it was found all 24 times, with 6.4 of 12 policies shown on average instead of 3.3.
- **Limit**: the 24 of 24 proves little, because the limit of 2 was chosen on the same cases. The list of details and the prompt's rules were shaped on them too
  (D-070). The test needs the embedding model, so GitHub skips it.
- **Lesson**: a search in front of a model needs a test of its own. A wrong answer would have looked like the model's fault.

## P-056: An answer that contradicts itself was read as ALLOW
- **Status**: Fixed (verified by `test_an_answer_in_another_form_is_thrown_away`).
- **Found**: 2026-12-28, in the review of issue 24's code.
- **What we saw**: `{"decision": "ALLOW", "verdict": "BLOCK"}` counted as ALLOW.
- **Cause**: `verdict` was accepted as another name for `decision`, but only when `decision` was missing, and unknown keys were ignored.
- **Fix**: agent, issue 27: exactly the three agreed keys, or the answer is thrown away.
- **Lesson**: being generous about the form of an answer means choosing between its parts.

## P-050: One simple rule was right in 81% of the auditor's cases
- **Status**: Fixed (verified by `eval/auditor/tests/test_cases.py::test_no_simple_rule_gives_the_labels_away`).
- **Found**: 2026-12-27, by the reviewer session of PR 32.
- **What we saw**: "BLOCK when there is no second proof" agreed with 93 of the 115 labels. All 16 customers were attackers, so nothing showed whether a
  review locks out honest customers.
- **Cause**: the agent wrote the honest people as careful ones, and tested only that the engine's decision doesn't give the label away.
- **Fix**: agent, PR 32: 27 honest customers and staff, 25 of all honest cases without a second proof, 3 attackers with one. No label was changed. The rule now gets
  103 of 156 (66%), eight simple rules are held at 70% or less, and the report shows the strongest ones.
- **Second look**: the second review found a rule of two facts, "no second proof and no history in the record", that got 112 of 145 (77%). The cases lacked thieves in
  accounts with a long history, which the thief inherits, and honest newcomers without one. With 6 and 5 of them it gets 112 of 156 (72%), and is shown as the number to beat.
- **Lesson**: before a score is believed, look what a rule of one line gets.

## P-049: Answers of different models could mix in one measurement
- **Status**: Fixed (verified by `test_answers_of_different_models_never_mix` and `test_answers_of_different_models_get_columns_of_their_own`).
- **Found**: 2026-12-27, by the reviewer session of PR 32, before any real measurement.
- **What we saw**: with the two stand-in models swapped, the tool asked nothing and showed the first run's answers as the new result.
- **Cause**: the file's name held the new models but not which model each replaced. The report also put two files of one version into one column.
- **Fix**: agent, PR 32: the name holds both, and the report has a column per version, commit and choice of models.
- **Lesson**: a saved answer needs everything that produced it in its key.

## P-048: The policies ask for answers that a review can't give
- **Status**: Open, for the developer. The labels follow the rules in `eval/auditor/README.md`.
- **Found**: 2026-12-27, agent, while labelling the cases of issue 26.
- **What we saw**: five of the twelve policies ask for a CHALLENGE in some case (EXEC-01, BIO-04, TREASURY-07, 09 and 10), but a review recommends only ALLOW or BLOCK. TREASURY-10 also blocks treasurers from 00:00 to 06:00 UTC, which is
  05:30 to 11:30 in India, and says both "CHALLENGE" and "BLOCKED" for them. TREASURY-07 counts payments in 10 minutes, which one record doesn't show.
- **Cause**: the policies were written for the old demo app, before the review had fixed words for its answer.
- **Fix**: none in the policies yet. They have to be rewritten with the payouts app in any case. Since issue 27 the model is told to weigh all the facts where a policy asks
  for a CHALLENGE, as the labels do.
- **Lesson**: labelling cases by hand tests the rules as much as the model.

## P-047: The same record gives the model a different prompt after a restart
- **Status**: Fixed (verified by `test_the_same_record_gives_the_same_request_after_a_restart`).
- **Found**: 2026-12-27, agent, while making runs repeatable for issue 26.
- **What we saw**: the policies found are put through a Python `set` (`auditor/api/agents/intel.py:29`), whose order for texts changes at every
  start. Three starts gave three orders of the same three policies. Whether that changes an answer is not measured.
- **Fix**: agent, issue 27: the policies are always shown in the order of their numbers. For older versions the measuring tool fixes the order per run, so that five runs see different orders and can be repeated.
- **Lesson**: "the same input" has to be checked where the model gets it.

## P-046: Both of the auditor's language models have ended
- **Status**: Open until a real answer was seen (issue 28, needs a key). The auditor no longer asks for the ended models (issue 27), and the developer can still choose others
  (D-070).
- **Found**: 2026-12-27, agent, looking up prices for issue 26.
- **What we saw**: Groq's [list of ended models](https://console.groq.com/docs/deprecations) says that `llama-3.1-8b-instant` and
  `llama-3.3-70b-versatile` stopped on 2026-08-16 for free and developer keys. Only companies with a contract still have them. The auditor asks
  for exactly these two (`auditor/api/agents/utils.py:43`, `:49`).
- **What follows** (not tried, there is no key): with a normal key every flagged record would fail 3 times and wait for a person. `v2.1` can no longer
  be measured with the models it was built with, and the plan of M1b, "the same models as today", can't be kept.
- **Fix**: agent, issue 27: the models are settings, with Groq's suggestions as defaults. The measuring tool can ask another model instead and names it in the report. Groq suggests
  `openai/gpt-oss-20b` for the small one, and `openai/gpt-oss-120b` or a Qwen model for the large one.
- **Cut-off answers**: since issue 27 an answer has room for 4,096 tokens, and one that was cut off waits for a person. The suggested models think before they answer. If that counts towards the 1,024 tokens an answer may have, answers could be cut off, which `v2.1`
  can turn into a BLOCK. Not tested. The measuring tool saves and shows it.
- **Lesson**: a hosted model can end without anything in the repo changing. Nothing here would have told us.

## P-040: The first fix of issue 24 still guessed some answers, and two of its attack tests proved too little
- **Status**: Fixed in PR 31 (verified by `test_nothing_is_guessed_from_part_of_an_answer`, `login-limit.test.ts`, `records.test.ts`, and by
  running the attack tests with a stand-in AI that fails or can't be read: they fail now)
- **Found**: 2026-12-27, by the review of PR 31, by running it.
- **What we saw**: an answer that only quoted `{"decision":"ALLOW"}` from the record and then said BLOCK was stored as "recommends ALLOW". The
  attack tests for PRIV-29 and PRIV-32 also passed when no real review happened. Every login handed out a mark that gave 3 more
  guesses at any account. One old waiting block fell off the list behind 25 newer cases.
- **Cause**: LangChain's `JsonOutputParser` also takes JSON from the middle of a text, or JSON that was cut off; our tests only had text without
  any JSON. The attack tests counted steps and any stored result. The mark named a browser, not an account.
- **Fix**: `read_answer` in `auditor/api/agents/judge.py` reads the whole answer or nothing; the tests ask for the exact results; the
  mark is signed for one account; blocks come first in the list, with the total.
- **Lesson**: run a changed test once against something broken. If it still passes, it proves nothing.

## P-037: Typing between two batches is lost after each full window
- **Status**: Open, for a later milestone. The documents say what happens now; the code is unchanged, because M0 doesn't
  change detection (FR-013).
- **Found**: 2026-12-27, by the reviewer session of PR 17.
- **What we saw**: the same 300 keystrokes gave 51 typing windows in 1 batch, and 6 in 150 batches of 2 keystrokes. With the
  small batches that the guide recommends, learning 50 windows takes about 2,500 keystrokes instead of about 300.
- **Cause**: after a window, the events that wait are dropped (`engine/core/orchestrator.py:239`), and the next batch
  starts counting from zero (`:179`).
- **Fix**: none yet. It changes what the engine sees, so it needs numbers before and after (D-024).
- **Lesson**: try a rule the way a client really sends its data, not only with one large batch.

## P-017: One request took 24 seconds with the database stopped
- **Status**: Reduced, not solved (measured, no automatic test). The request we saw now takes about 6 seconds. One that
  also learns takes about 22 seconds, because it makes 11 calls instead of 3. Behaviour must not change in this
  milestone, so the calls stay as they are.
- **Found**: 2026-12-27, agent, stopping Postgres while the engine ran.
- **What we saw**: `/evaluate` answered correctly but after 24 seconds, although a connection may take at most 3.
- **Cause**: a stopped container has no address. Docker took 8 seconds per call to say so, and Postgres's time limit
  doesn't cover looking up a name. One evaluation makes several calls. The tests didn't show it: they use an address
  that refuses at once.
- **Fix**: `dns_opt` in `compose.yaml` limits a lookup to about 2 seconds.
- **Correction**: the first version of this entry gave only the 6 seconds. The review of PR 10 measured about 20 for a
  request that learns.
- **Lesson**: test an outage by stopping the real thing, not only with an address that refuses. And measure the request
  that does the most work, not the first one at hand.

> **PRIV-1 to PRIV-35** were found on 2026-12-27 while M0 was built and reviewed, and by two code reviews before M1. They were held
> back until D-053. "Real" means that an attack test showed it on `026b149`; how, and the control beside it, is in
> [`attacks/security/RESULT.md`](../../attacks/security/RESULT.md). The number after "Fix" is the GitHub issue. Numbers that
> are missing are not open holes in the engine, the auditor or the dashboard. **PRIV-13 is closed**: a real typing recording of the
> developer stands in `engine/tests/assets/`; it is their own and may stay (developer, 2026-12-27).

## PRIV-20 to PRIV-28, PRIV-35: Ways around the engine
- **Status**: Open, for M1.
- **PRIV-20 (real, high)**: without a device ID the new-device check gives no risk
  (`engine/core/processors/context.py:356`). On a trained account each such call is an ALLOW and adds trust; from 0.75 trust on, an
  unknown device gets the wider limit of 0.60, is allowed and is saved as known. Fix: 23.
- **PRIV-35 (real, high)**: the typing risk is multiplied by a confidence that starts near 0 and is full only after 20 seconds and 15
  windows (`engine/core/orchestrator.py:605`). Whoever types and asks at once is allowed, and that typing is learned as the owner's.
  Together with PRIV-20 this takes over an account: 10 of 10 test accounts. Fix: 23.
- **PRIV-21 (real, high)**: a NUL character in any logged text makes Postgres refuse the audit record. The error is only logged
  (`engine/persistence/audit_logger.py:64`), so the action has no record and the auditor never sees it. Fix: 20.
- **PRIV-22 (real, high)**: no text or list has a size limit (`engine/core/schemas/inputs.py:151`). Very long keys or device IDs can fill
  Redis (96 MB), and then bans and strikes are not stored: with Redis full, an attack that is normally blocked got
  CHALLENGE and no ban. Fix: 20.
- **PRIV-23 (real, medium)**: 50 key-downs without key-ups make a typing window of zeros, which counts as fresh typing and is learned
  (`engine/core/processors/keyboard.py:123`). Fix: 20.
- **PRIV-24 (real, medium to high)**: a CHALLENGE also teaches a young model and keeps the windows, so three challenges learn the
  same windows again (`engine/core/orchestrator.py:894`). Someone who fails every challenge still trains the owner's model. Fix: 23.
- **PRIV-25 (real, high)**: one batch with very many events holds up the only worker, because all key presses are sorted
  again for every window: `/health` waited 6.7 seconds for a batch of 32,000 keys. Fix: 20.
- **PRIV-26 (real, medium)**: a banned user is answered before the rate limit is checked (`engine/main.py:196`), so they can write
  records without limit. For others the limit is per session ID, which the caller picks. Fix: 22.
- **PRIV-27 (real, low to medium)**: a huge `session_start_time` gives error 500 before any decision, so a session that would be
  blocked gets no strike, ban or record (`engine/core/orchestrator.py:407`). Fix: 20.
- **PRIV-28 (real, low)**: a bad typing score fades by the client's own clock, so a time in the future clears it at once
  (`engine/core/orchestrator.py:226`). Fix: 20.

## PRIV-11, PRIV-14, PRIV-19, PRIV-29 to PRIV-34 and A-2: The review and the dashboard
- **Status**: Fixed in issue 24 (verified by `auditor/api/tests/test_fixed_rules.py`, the dashboard's tests and the attack tests), with two
  limits: PRIV-16 is only harder, and PRIV-30's records are still stored at full size until issue 20. What the real language model
  answers was not tested: no key.
- **Fix**: the auditor only recommends and has no access to Redis (PRIV-11, 19, 31, 32). Only "ALLOW" and "BLOCK" count; the rest waits
  for a person. Blocks are reviewed first, and the limit delays instead of dropping (A-2, PRIV-14, 29). One result per record, also when
  the lock is lost (PRIV-14). The feed gets summaries, and a huge record is cut (PRIV-30). Any value can be shown (PRIV-33). The role
  check reads no header (PRIV-15). A browser that logged in to an account before has its own login limit there (PRIV-16). Every login lasts 12 hours
  (PRIV-34). Next.js is 16.5.3.
- **Found while fixing**: with two auditors, a record one had claimed was skipped once, because the other's search held its lock for a
  moment. The claim now waits for that lock; the test then passed 12 of 12 times.
- **Still open**: many made-up BLOCK records can delay other blocks until callers must prove who they are (issue 21).
- What follows is how it was before the fix; line numbers are those of `026b149`.
- **PRIV-11 and PRIV-19 (real, high)**: the AI's answer alone sets and lifts bans. BLOCK bans for 1 or 24 hours even when the engine
  answered ALLOW (`auditor/api/main.py:116`), and an answer that can't be read counts as BLOCK (`auditor/api/agents/judge.py:124`).
- **PRIV-31 (real, medium)**: any answer that isn't exactly "BLOCK" lifts the ban, also "CHALLENGE" or "block"
  (`auditor/api/main.py:126`).
- **A-2 (real, high)**: the limit of 5 reviews a minute counts records before triage, so 5 harmless calls use up a user's minute and
  the attack after them is never reviewed (`auditor/api/main.py:37`).
- **PRIV-29 (real at small scale, high)**: made-up records get a full review, oldest first, so a real attack waits behind them.
- **PRIV-32 (real in the auditor's logic, AI answers assumed, medium)**: a banned user's retries are stored as new BLOCK records.
  A retry in the queue can ban someone again right after a pardon.
- **PRIV-14 (measured once, in the review of PR 14)**: after downtime the limit counts the whole backlog at once: of 8 waiting records
  from one user, 5 were reviewed and 3 dropped. If the auditor's lock is lost during a review, its outcome can be carried out twice.
- **PRIV-30 (real, high)**: `transaction_details` has no size limit. 25 records of 6 MB made the dashboard run out of memory (seen
  once); what they do to the auditor was not run. Fix: 20 and 24.
- **PRIV-33 (real, medium)**: `amount` or `currency` sent as an object makes the investigation page crash, so an attacker can make their
  own case impossible to open.
- **PRIV-15 (real, low)**: page addresses that end like a picture (`/investigate/x.png`) skip the dashboard's `proxy.ts`, and
  `app/layout.tsx` trusts the `x-pathname` header, so a visitor can skip the page's role check. The page held no record in the test, and
  the data routes answered 401.
- **PRIV-16 (real, medium once others can reach the dashboard)**: all visitors share one login limit (`auditor/dashboard/lib/auth.ts:37`), so a few
  tries per 10 seconds keep every analyst out.
- **PRIV-34 (real, low)**: a login with `rememberMe: false` gets a session of 24 hours instead of 12.
- **To do, not a hole we could show**: update Next.js 16.1.1. Public advisories exist for it, and no way to reach them in our setup
  was found, by reading only.

## PRIV-1 to PRIV-10, PRIV-12, PRIV-17, PRIV-18: Engine problems found while building M0
- **Status**: Open, for M1, except PRIV-9 and PRIV-10. The engine code is the same in `v2.1`.
- **PRIV-1 (real, critical for the product)**: when a user's typing model has learned exactly 50 windows, every later typing batch
  returns error 500 and the model never learns again (`engine/core/models/keyboard.py:273`). With small batches 5 of 5 test users got
  stuck there. Fix: 19, first.
- **PRIV-2 (partly shown, medium)**: "impossible travel" can't trigger, because nothing saves the last location. Fix: 23.
- **PRIV-3 (real, needs two failures together, high)**: a failed database read looks like "new user", so an unknown device is trusted
  as the first one. By reading only: a nearly empty model can replace the learned one. Fix: 25.
- **PRIV-4 (real, high)**: the identity model is never created in normal use, because the typing model empties the windows
  first (`engine/core/orchestrator.py:889`). So nothing answers someone who types like a person but isn't the owner. Fix: 23.
- **PRIV-5 (real only when asking at once)**: a typing bot on a trained account is allowed at first. The cause is PRIV-35.
- **PRIV-6 (real, high for privacy)**: typed keys are written to the log (`engine/core/processors/keyboard.py:106`). Fix: 20, before the
  typing challenge of D-042 is built.
- **PRIV-7 (real, medium)**: one slow database read holds up everyone. With Postgres stopped, `/health` took 5.5 seconds in the attack
  test and 17.7 in an earlier review. Fix: 25, together with ML-1.
- **PRIV-8 (real, high)**: a ban is stored by user ID (`engine/core/orchestrator.py:969`). Someone who gets blocked while using a
  victim's ID locks the victim out. Fix: 22 (D-033, D-057).
- **PRIV-9 (fixed in issue 27, `attacks/security/test_priv09_what_the_ai_gets.py`; before that read in the code)**: the auditor sent the whole record to the hosted language model, with the network address, user ID and
  browser text (on `f0b568c`: `auditor/api/agents/judge.py:57`, `:109`, `auditor/api/agents/triage.py:37`).
- **PRIV-10 (read in the code)**: until 50 typing windows are learned, every action without fresh typing is challenged. New users
  are therefore challenged by design, which will probably break the 5% limit (D-027). Measured in M3.
- **PRIV-12 (real, high)**: the caller supplies the user ID, and a repeated `eval_id` returns the answer stored for the session, not for
  that question (`engine/core/orchestrator.py:357`). Fix: 21.
- **PRIV-17 (real, medium)**: skipping batch numbers should add half a strike, but it is never saved
  (`engine/core/orchestrator.py:168`, `:285` change a local copy), and the gap clears the typing collected so far. Fix: 22.
- **PRIV-18 (real, medium)**: the `teleport_speed` rule can't fire: it needs more than 9 px/ms (`engine/core/models/mouse.py:110`), but
  the mouse processor drops everything above 8 (`engine/core/processors/mouse.py:216`). Fix: 22.
- **With Redis stopped** (ML-9), the ban check and the rate limits let requests through. Fix: 25.

> P-006 to P-014 come from the developer's audit on 2026-12-16 (D-013). The table at the end of this file tracks its
> findings. The code of the old demo app they cite is in `legacy/vault-treasury/`.

## P-020: The limits for genuine users could not be checked as planned
- **Status**: Open until M3 reports with the sample size. How to count is decided (D-035, Q5).
- **Found**: 2026-12-27, agent, writing the system spec (issue 7).
- **What we saw**: D-027 limits blocks to 0.5% of genuine users, and the plan measures it with at least 5 volunteers. One
  person out of 10 is already 10%. Showing 0.5% needs about 600 genuine sessions without a single block.
- **Cause**: the limit was set without saying what is counted or how many are needed.
- **Fix**: decided (D-035): count sessions, always print the sample size, and say "too few to show it" when it is.
- **Lesson**: with every target, write down what is counted and how much data would prove it.

## P-014: Details held back until fixed
- **Status**: Open.

## P-013: Some detection signals can never fire, and one misfires on real users
- **Status**: Open, fix planned in issue 22. From the audit; shown by running it (2026-12-27, `026b149`): two clicks without mouse
  movement blocked and banned an ordinary user. How often real people do this is not measured.
- **What we saw**: impossible-travel and IP checks can't fire, because the data they need is never written. The
  teleportation rule (fewer than 3 mouse moves before a click) can hard-block real people who click without moving
  the mouse or use keyboard shortcuts. The docs say risk is combined by taking the maximum; the code adds the scores
  (commit `59ca05e`, 2026-02-21, "updated risk cumulation from max to additive").
- **Fix**: planned: the ablation in the harness shows which signals do anything; teleportation becomes evidence,
  not a hard block (D-014, D-058).

## P-012: Anyone can forge the telemetry
- **Status**: Open, fix planned in issues 21 and 22. From the audit; shown by running it (2026-12-27, `026b149`): invented events were
  allowed for 10 of 10 new users, and a new session ID cleared the strikes. Not a detection rate: one script, new users only.
- **What we saw**: the browser builds the keystroke and mouse events and the server trusts them. An attacker can post
  human-looking events straight to `/stream/*` with no browser, then call the gated action, and can pick a new
  session id to reset strikes and trust.
- **Why it matters**: this is attack level L4. Commercial products have the same problem and only make it expensive.
- **Fix**: planned: the app's backend becomes the only caller and starts every session (D-055, which replaces the signed
  batches planned first). Good forgeries stay possible for someone with a logged-in session. Money stays protected by limits and cooling-off
  periods regardless.

## P-011: The auditor can be talked into lifting a ban
- **Status**: Fixed in issue 24 for what an answer can do: no answer changes a ban (`auditor/api/tests/test_fixed_rules.py`). Talking the AI
  into a wrong recommendation is still possible in theory; that is M1b. From the audit. Shown by running it (2026-12-27, `026b149`): an ALLOW from the AI lifts a ban.
  **Not tested**: whether text in a record can talk the real model into that answer (it needs a language model key).
- **What we saw**: `auditor/api/agents/judge.py:57` puts the whole raw log, including fields the
  attacker controls such as the user-agent string, into the prompt as `json.dumps(log_entry)`. An ALLOW verdict
  leads to the ban being deleted (`auditor/api/agents/enforcer.py:178`, `r.delete(f"blacklist:{user_id}")`).
- **Fix**: planned: the LLM can only confirm, escalate or recommend; only a human lifts a ban; validated structured
  output; an injection test suite with a pass rate before and after (D-012). The AI's own part is M1b (D-054).

## P-010: The ML service has no authentication
- **Status**: Open, fix planned in issue 21. From the audit; shown by running it (2026-12-27, `026b149`). On the local stack only this
  computer can reach the engine.
- **What we saw**: `engine/main.py` has no auth on any route, and CORS allows every origin and header (`:86`, `:89`). Anyone who
  can reach port 8000 can send events for any user: trigger a 5-minute ban, or feed their typing model bad data.
- **Fix**: planned: service-to-service authentication; the browser talks to the host app, which talks to Sentinel.

## P-009: Pending and deactivated users keep API access
- **Status**: Open. From the audit; not re-checked. Not attacked, because the payouts app replaces the old demo app (D-054).
- **What we saw**: the backend never checks account status after login, and deactivating a user doesn't end their
  sessions. The behavioural step-up is enforced only in the browser.
- **Fix**: planned in the new demo app: one server-side guard for status and step-up. A user who is
  pending or deactivated can do nothing, from the next request on. This gets a test from the first day.

## P-008: A payment can be approved twice, and balances can go negative
- **Status**: Open. From the audit; re-checked 2026-12-27 by reading. Not attacked, because the payouts app replaces the old demo app (D-054).
- **What we saw**: `legacy/vault-treasury/backend/src/payments/payments.service.ts` `approve()` (`:271`) reads the balance,
  works out the new value in code (`:407`) and writes it back (`:410`) in separate steps, with no lock or balance
  check. Two approvals at the same moment can both succeed.
- **Fix**: planned in the new demo app: one database transaction with row locks, a balance check, idempotency keys,
  and a double-entry ledger (D-014). A payout can't be approved twice, also not by two requests at the same moment, and a
  balance can't go below zero: a test from the first day.

## P-007: All users may share one database login
- **Status**: Open. From the audit; partly re-checked 2026-12-27; never run, so not confirmed. Not attacked, because the payouts app replaces the old demo app (D-054).
- **What we saw**: `legacy/vault-treasury/backend/src/database/supabase.service.ts:20-23` creates one primary client, and
  its comment says "auth context gets set by signInWithPassword() on login". `auth.service.ts:30` signs in on a
  client. If that is the shared client, queries after a login run as whoever logged in last.
- **Fix**: planned in the new demo app: a database client per request, carrying the caller's own token.

## P-006: The host app has bigger holes than the ones Sentinel closes
- **Status**: Open. The audit's headline finding.
- **What we saw**: P-007 to P-011 together: the treasury app could be attacked without beating Sentinel at all.
  Real payment systems also rely on dual approval, phishing-resistant MFA and binding the approval to the exact
  amount and payee, and the demo had none of these.
- **Lesson**: a security layer is only as good as the system it sits in. This is why D-012 sets "production grade"
  as the bar for the whole system, not only the detector.

## P-004: The browser code sends the real keys users type
- **Status**: Open. The engine's side (keys become categories on arrival) is issue 20; the browser code is written anew in M2a.
- **Found**: 2026-12-27, agent, reading `legacy/vault-treasury/frontend/src/components/sentinel/SentinelProvider.tsx`.
- **What we saw**: password, tel and number fields are skipped (`:18`), but every other field sends `e.key`, the actual
  character (`:126`, `:137`). Text fields like a memo or an account name are sent as typed.
- **Cause**: the models only need timings, but the full key was sent for convenience.
- **Fix**: planned: send timings and a key category (letter, digit, space, backspace…), never the character. The
  effect on detection is measured by comparing `v2.1` with the fixed version in M3 (D-024).

## P-003: The bug list is out of date, and the fixes were never measured
- **Status**: Open: the documents are corrected (issue 6), but nothing proves yet that the two fixes work.
- **Found**: 2026-12-16 by the audit (doc drift D-3), re-checked 2026-12-27 by the agent.
- **What we saw**: `engine/bugs.md` listed BUG-002 and BUG-003 as Open, but both fixes are in the code:
  the identity cold-start guard was removed (`engine/core/orchestrator.py:821`), and the typing model now learns from all
  windows (`:873`). Identity learning is still capped at the last 5 windows (`IDENTITY_MAX_WINDOWS = 5`, `:89`).
- **Correction**: on 2026-12-27 the agent first wrote that the BUG-003 fix was missing, from reading only the
  constant. The audit's note was right; this entry was corrected the same day.
- **Cause**: fixes were made without updating the bug list, and nothing measured whether the typing score now works.
- **Fix**: planned: the harness measures the typing signal alone (ablation). If it is still 0.0, that is the first
  real bug fix of the remaster.
- **Lesson so far**: a bug is not fixed until something shows it's fixed. And read the code path, not just a constant.

## P-002: The auditor is tested on data it generates itself
- **Status**: Open.
- **Found**: 2026-12-27, agent, during the repo review.
- **What we saw**: `sentinel-auditor/auditor/api/setup/generate_fake.py` creates the audit logs and decides which ones
  are "hacker". Scoring the auditor on them proves nothing. `tests/test_brains.py` is 33 lines.
- **Cause**: there was no labelled set of real or realistic cases.
- **Fix**: planned: a hand-labelled set of 150–300 cases, including hard ones.

## P-001: No measured evidence that Sentinel works
- **Status**: Open.
- **Found**: 2026-12-27, agent, searching all three repos for numbers.
- **What we saw**: no detection rate, false-alarm rate or speed figure anywhere. The only "<5ms" figure is Upstash
  Redis's own speed. The only evidence is a demo against `sentinel-bot`, which types at a constant 50 ms and jumps the
  cursor to its targets. All human test data is one person's recordings (about 1,500 keyboard rows, 16,000 mouse rows).
  About 20 thresholds in `core/orchestrator.py` were set by hand.
- **Cause**: the project was built feature-first; measuring was never a step.
- **Fix**: planned: M3, the baseline on the payouts app under the DraftKings attack, for `v2.1` and the fixed version (D-024).
- **Lesson so far**: a demo shows that something can work, not how often it does.

---

## P-066: 45 of the 156 known cases hold a record that the engine can't write
- **Status**: Open. The developer decides whether they are corrected.
- **Found**: 2026-12-28, agent, issue 28, reading the engine's code before writing the held-out cases.
- **What we saw**: 35 cases have impossible travel, or a mouse that never moves before a click, with a risk between 0.61 and 0.98. The engine answers both at once with a risk of 1 and BLOCK
  (`engine/core/orchestrator.py:482`, `:492`). 6 have `infra_mismatch` or `policy_violation`: the engine never knows an address as a VPN (`engine/core/processors/context.py:219`), and the
  second is only for the roles intern, viewer and analyst, which this app doesn't have (`:367`). 9 have the sign for an unknown
  browser with a name that the engine knows (P-069). 5 cases are in two of these groups.
- **First count**: 41. The review of PR 36 found the browsers, which the first check didn't look at. One held-out case had the same mistake.
- **What follows**: 8 of them are labelled ALLOW with impossible travel. As real records they would have a risk of 1, and TREASURY-11 would block them. The policies that ask for a softer
  answer to that sign (EXEC-01, BIO-04) can't be reached with this engine: every honest traveller it flags is blocked by the written rules.
- **Cause**: the test of the known cases compares the form of a record with the engine's, not whether its values can occur together.
- **Fix**: none for the known cases. The held-out cases have a test for it (`eval/auditor/tests/test_held_out.py`, `impossible`).
- **Lesson**: a record in the right form can still be one that never happens.

## P-067: The engine blocks without writing why
- **Status**: Open, not planned yet.
- **Found**: 2026-12-28, agent, issue 28, by reading the code; not tried on a running engine.
- **What we saw**: four things block at once with a risk of 1: three strikes, a mouse that breaks physics, a hard block of the context rules, and typing that contradicts the owner's profile
  (`engine/core/orchestrator.py:479`). The audit record gets signs from the context rules, the typing windows and the clicks without movement only (`:980`). So strikes, mouse physics
  and the profile leave no sign of their own. Travel close to the limit doesn't either: from 425 mph it blocks, but `impossible_travel` is written only above 500 mph
  (`engine/core/models/navigator.py:69`, `:119`).
- **What follows**: a review, by a person or a model, can get "BLOCK, risk 1" without any reason and can't judge it. No held-out case asks for a label on a record without any sign and with full risk.
- **Fix**: none yet. The record needs a sign for each of them, which is a change to the engine.
- **Lesson**: the reason for a decision has to be written where the decision is made.

## P-069: Known programs are not noticed as programs
- **Status**: Open, not planned yet.
- **Found**: 2026-12-28, reviewer session, review of PR 36; confirmed with the engine's versions of the two packages (`user-agents` 2.2.0, `ua-parser` 1.0.1).
- **What we saw**: the comment in `engine/core/processors/context.py:394` says that `python-requests` gets the sign `unknown_user_agent`. It doesn't. The parser knows `python-requests`, `curl`, `okhttp`,
  `Go-http-client`, `PostmanRuntime` and headless Chrome by name, and the engine gives the sign only for a name that the parser doesn't know, or that it calls a bot. `Java/17.0.1` does get it.
- **What follows**: the most common tools of simple bots leave no sign in the record. The sign never raised the risk (`engine/core/models/navigator.py:83`), so no decision was different because of it.
- **Fix**: none yet; it is a change to the engine. The held-out cases' test now asks the same parser.
- **Lesson**: "unknown to the parser" is not the same as "not a browser".

## Fixed

## P-036: The auditor's test commands did not work on a new Fedora
- **Status**: Fixed (the new commands were run from a fresh clone: all 16 tests and the type check pass; issue 6).
- **Found**: 2026-12-27, agent, following `auditor/api/README.md` in a fresh clone.
- **What we saw**: `python3.13: command not found`. Fedora 45 comes with Python 3.15.
- **Cause**: the commands had only run where Python 3.13 was already installed.
- **Fix**: the README gets Python 3.13 with `uv`, as the engine's README does with 3.11.
- **Lesson**: "works from a fresh clone" also needs a computer without the tools.

## P-035: The documents promised things the code doesn't do
- **Status**: Fixed in issue 6. The version numbers are compared by `engine/tests/test_version.py`; the rest was compared by
  hand with the code or by running it, so it can drift again.
- **Found**: 2026-12-16 by the audit (D-1 to D-8); the rest 2026-12-27 by the agent, reading each document next to the code.
- **What we saw**, for example:
  - The risk was described as the highest of the weighted signals in one document and as their sum in another. It is the sum.
  - The engine gave three version numbers: 2.0.0, 2.1.0 and "v3.1".
  - Trust had three named stages that don't exist; there are two modes and a score. The typing signal counts fully after 15
    windows, not 50. `anomaly_vectors` was listed in the answer of `/evaluate`, which doesn't have it.
  - Speed and accuracy figures that nobody measured: "<5ms", "<200ms", "90% of traffic", "high fidelity".
  - The dashboard's arcs were said to show the speed of an attack. They only connect each place with one fixed point.
- **Cause**: no automatic check compared the documents with the code. Why each sentence was written is not known.
- **Fix**: each document now says what the code does; figures without a result in the repo are gone (P-001).
- **Lesson**: write what the code does, and let a test check what a test can check.

## P-034: The new Dashboard check let warnings through
- **Status**: Fixed (verified by `engine/tests/stack/test_checks.py`, and by planting an unused import: now it fails).
- **Found**: 2026-12-27, by the reviewer session of PR 16, planting an unused import and a missing dependency.
- **Cause**: ESLint ends without an error when it finds only warnings, and those two rules are warnings here.
- **Fix**: `--max-warnings 0`. The code had no warnings, so nothing else changed.
- **Lesson**: break each rule that a check is meant to hold, not only one test.

## P-033: The dashboard's tests passed only where the stack had run before
- **Status**: Fixed (verified by the check "Dashboard", which starts with a new Postgres on every run).
- **Found**: 2026-12-27, by the developer session of issue 15, running them on a new Postgres: 16 of 18 did not run.
- **What we saw**: the database refused the login `sentinel_dashboard`.
- **Cause**: only the stack's `migrate` step gave that login its password. The tests build their own tables, but relied on
  the password being there from an earlier start.
- **Fix**: the tests set it themselves, as the auditor's tests already did.
- **Lesson**: the same as P-031: a test that needs something set up must set it up, or say so.

## P-032: The dashboard crashed in Firefox right after the login
- **Status**: Fixed (verified by `auditor/dashboard/tests/globe.test.tsx` and by the QA steps in Firefox 162 and Chromium, PR 14).
- **Found**: 2026-12-27, by the developer, testing PR 14 in Firefox.
- **What we saw**: "Application error: a client-side exception has occurred". The feed was gone too.
- **Cause**: `three` 0.182, the globe's drawing library, reads a WebGPU constant while loading, and this Firefox has no
  WebGPU. `main` has the same version. Every browser check until then ran in Chromium, while the developer uses Firefox.
- **Fix**: `three` 0.183.2, which has its own value for that constant. If the globe still can't load or draw, a short message
  takes its place and the rest of the page stays. The globe's map now comes from the dashboard itself; the old pictures
  came from another website, and Firefox blocked them.
- **Lesson**: test in the browser the developer uses. QA steps name the browsers they were tried in.

## P-031: A test passed only where the bot is signed in to GitHub
- **Status**: Fixed (verified by the check "Method tests" on PR 13, on a machine without any account).
- **Found**: 2026-12-27, by the first run of the new checks: 637 passed, 1 failed. On the laptop all 638 passed.
- **Cause**: the test of the guard's hook asked the real `gh` for the bot's login.
- **Fix**: the test puts a stand-in for `gh` in front; what it expects is unchanged.
- **Lesson**: "works without an account" (SC-003) is only tested on a machine that has none.

## P-030: The testing doc claimed coverage that nobody had measured
- **Status**: Fixed (measured in issue 5; the limit is now checked on every PR).
- **Found**: 2026-12-27, agent, comparing `engine/docs/testing.md` with a real run.
- **What we saw**: the doc said at least 90% of the models is tested, with a green tick. Measured: 66% of
  `core/models/keyboard.py` and 83% of `core/models/mouse.py`.
- **Cause**: the numbers were written as goals and ticked by hand. The check that ran asked for 80%, over three folders.
- **Fix**: the doc shows measured numbers, and the workflow keeps the 80% limit. Raising the coverage is not part of issue 5.
- **Lesson**: a tick in a document is a claim. Let the check print the number.

## P-028: A stop during a review lost the record
- **Status**: Fixed (verified by a test that stops the auditor half-way, and by `docker stop`, PR 14).
- **Found**: 2026-12-27, by the reviewer session of PR 14, stopping the auditor during a slow review.
- **Cause**: taking a record deleted it before the review, as the old webhook also handed each record over only once.
- **Fix**: the record stays in the queue, locked, until its review has ended (D-045).
- **Lesson**: a queue needs a test that stops the worker half-way.

## P-027: Two engine tests failed when all tests ran together
- **Status**: Fixed (verified by running the whole folder in one go, PR 14).
- **Found**: 2026-12-27, by the reviewer session of PR 14. Issue 4 had run the folder in parts and added up the results.
- **Cause**: the storage tests write audit records, the new trigger copies them, and they stayed in the review queue.
- **Fix**: those tests empty the queue too.
- **Lesson**: run the tests the way the README says. Parts that pass don't prove the whole.

## P-026: The password script worked in the tests but not in the container
- **Status**: Fixed (verified by running it in the container, issue 4).
- **Found**: 2026-12-27, by the developer session of issue 4, starting the stack by hand.
- **What we saw**: `Cannot find package 'better-auth'`, while all 16 dashboard tests passed.
- **Cause**: Next.js's small build packs libraries into its own files, so a script beside it can't load them.
- **Fix**: the build packs the script into one file too (`build:script` in `auditor/dashboard/package.json`).
- **Lesson**: tests that run on the laptop don't prove the image. Run every documented command where it will run.

## P-025: The dashboard's image could not be built after the import
- **Status**: Fixed (verified by building and starting it, issue 4).
- **Found**: 2026-12-27, by the developer session of issue 4, reading the code.
- **Cause**: the Dockerfile copies Next.js's "standalone" build, but that setting was switched off in `next.config.ts`.
- **Fix**: the setting is on. The versions of Node.js, Python, pnpm and PyTorch are now fixed too.

## P-022: The design made an exception to a decision without saying so
- **Status**: Fixed in PR 12 (no automatic test: every document that mentions typed characters was searched and compared).
- **Found**: 2026-12-27, by the coordinator, comparing PR 12 with the decisions log at the developer's request. Two
  reviews had not mentioned it.
- **What we saw**: D-012 point 5 says "never the characters typed". The design let the browser send characters of the
  challenge sentence, and no decision said that this was an exception.
- **Cause**: the agent wrote the exception as the fix of a review point, and checked it against the spec and not against
  the decisions log.
- **Fix**: the developer decided it (D-042). D-012, the constitution, the spec and the design now say the same.
- **Lesson**: a fix can break a decision as easily as new work can. Compare each one with the log before writing it.

## P-021: The first system spec dropped things without saying so
- **Status**: Fixed in PR 12 (no automatic test: checked by comparing with the old spec, the old decisions and D-014 again).
- **Found**: 2026-12-27, by the reviewer session of PR 12.
- **What we saw**: the list of changes said that everything not listed was kept. Six things were gone and not listed, among
  them the public benchmarks, the bots kept out of tuning, and measuring the auditor before its rework (D-024). The
  self-check said that every requirement had a milestone, and several did not.
- **Cause**: the agent compared the big themes, and ticked its own checklist from memory.
- **Fix**: each one is back in the spec; the list has a "Kept" table that says where.
- **Lesson**: "nothing else changed" is a claim like any other. Go through the old text line by line before writing it.

## P-019: The comparison with v2.1 did not look at what Postgres stored
- **Status**: Fixed (verified by `engine/tests/test_same_decisions.py`, which now fails when saving is broken).
- **Found**: 2026-12-27, review of PR 10, by breaking the save in a copy: still "0 different".
- **Cause**: the test kept each audit record when the engine built it, before it was saved.
- **Fix**: it also reads the records back from Postgres and compares those. It empties the tables first, because other
  tests in the same run use them. New decisions in small steps around each limit close another gap: moving the 0.50
  limit to 0.45 was not noticed before.
- **Lesson**: to trust a test, break each thing it claims to check.

## P-018: A compiled Python file with a private path was almost published
- **Status**: Fixed (checked: no compiled file in the branch).
- **Found**: 2026-12-27, agent, reading the list of files in a commit before any push.
- **What we saw**: `db/__pycache__/` was in a local commit. Compiled files contain the full path of their source.
- **Cause**: only `engine/.gitignore` ignored them, and `db/` is new.
- **Fix**: the top `.gitignore` ignores `__pycache__/` everywhere; the commit was redone before the first push.
- **Lesson**: a text scan of the diff doesn't look inside binary files. Read the list of files too.

## P-016: The engine's container could not be built after the import
- **Status**: Fixed (verified by building it from a fresh clone, issue 3).
- **Found**: 2026-12-27, agent, reading `engine/Dockerfile` for issue 3.
- **What we saw**: the build copies `assets/`, but that folder disappeared with the location file (P-005).
- **Cause**: git keeps no empty folders, and nothing built the container after the import.
- **Fix**: the build no longer copies it. `assets/` holds a README, and compose shows the folder to the engine.
- **Lesson**: removing a file from history needs a build afterwards, not only a search for what opens it.

## P-015: The tooling's own tests missed three bugs
- **Status**: Fixed (verified by tests in `.claude/skills/sentinel-sdlc/tests/`).
- **Found**: 2026-12-27, issue 2: (1) and (2) by the agent that built it, (3) by the reviewer session.
- **What we saw**: (1) the guard judged `git -c x=y -C <folder> commit --amend` by the wrong folder; (2) for a board that
  does not exist, the board helper showed GitHub's raw error instead of what to do; (3) `curl` writes to GitHub's API
  were never checked: the filter in front of the guard skipped them.
- **Cause**: (1) the search for `-C` stopped at the value of the first option; (2) the fake GitHub in the tests answered
  "nothing found", and the real one answers with an error; (3) a comment said that "gh" also matches "github". It does
  not (g-i-t-h), and the tests called the guard directly, past the filter.
- **How we found it**: (1) by reading the new code again after its tests passed; (2) by sending the real queries, read-only,
  with a board number that does not exist; (3) by sending example commands through the real hook.
- **Fix**: a failing test for each, then the fix, by the agent that built it (PR 9). Every blocked example now also goes
  through the filter in a test.
- **Lesson**: a fake is a guess about the real service, so ask the real one once and copy its answer. And test the whole
  path, not only the part that holds the logic.

## P-038: An attack test passed although its hole was open
- **Status**: Reduced. The second way below is closed (`engine/tests/stack/test_attack_study.py`); for the first, only the README says it.
- **Found**: 2026-12-27, agent, checking the attack study's copy for issue 18.
- **What we saw**: PRIV-6 passed. It looks for typed text in the engine's log, and that hole is open.
- **Cause**: the video recorder ran on the same copy at the same moment. Its typing landed in the same log, and the test compares only
  the end of what it reads.
- **A second way**, found by the reviewer session of PR 29: a test sent its events to another copy's dashboard, which had taken the
  port, and PRIV-6 passed again. In the same review: two auditor tests worked in any folder that `SECTEST_STACK` named, also the
  normal stack's.
- **How we found it**: `run.sh` now compares each test with `expected-failures.txt`, and reported the change.
- **Fix**: `attacks/security/README.md`: one thing at a time on one copy. `common.py` stops unless the name, the folder and the port are
  the copy's.
- **Lesson**: a test that passes when a hole should be open is as suspicious as one that fails. Compare with what you expect.

## P-005: A licensed GeoIP database is committed to the repo
- **Status**: Fixed (verified by `engine/tests/test_location_file.py`, issue 3). Removed from every commit of the new
  repo (D-022, 2026-12-27); the engine runs without it.
- **Found**: 2026-12-27, agent, during the repo review.
- **What we saw**: `sentinel-core/assets/GeoLite2-City.mmdb` (63 MB) is in git.
- **Cause**: committed so the app could look up locations without a download step.
- **Risk**: makes every clone 63 MB heavier, and MaxMind's GeoLite2 licence limits redistributing the file.
- **Fix**: the file is optional and added by hand with the developer's own MaxMind key (`engine/assets/README.md`,
  D-030). Without it the engine starts and says so once.

---

## P-068: One refused answer hid what a whole version cost
- **Status**: Fixed
- **Found**: 2026-12-28, by reading `report.py`, before issue 28 was started. No real report was made with it.
- **What we saw**: Groq names no tokens for an answer that it refuses. The report then wrote "the provider named no tokens" in place of the cost of all reviews of that version.
- **Fix**: agent, issue 28: the other answers are added up, and the cell says "at least" and how many answers are missing. A new row counts refused and cut-off answers per model.
- **How we know**: `test_a_refused_answer_does_not_hide_the_cost_of_the_others` and `test_refused_and_cut_off_answers_are_counted_per_model` in `eval/auditor/tests/test_report.py`.
- **Lesson**: one missing number should be named, not make the others disappear.

## Before this log (from the project's history)

Recorded from `sentinel-core/bugs.md` and the git history, fixed by the developer before the remaster.

## H-001: Model data corrupted by two saves at once
- **Status**: Fixed by the developer, 2026-02-17 (`sentinel-core/bugs.md`, BUG-001).
- **What we saw**: some users got CHALLENGE (risk 0.5) on every action, forever. Logs showed an invalid base64 model blob.
- **Cause**: the keyboard stream fires every 2–3 seconds; two requests could load, train and save the same user's
  ~945 KB model at once. A retry read a half-written blob and saved the corruption permanently.
- **Fix**: a per-user lock around learning, plus a validity check on save and on load.
- **Still open**: the root design (rewriting a ~945 KB blob every few seconds) is unchanged. Not verified by a
  concurrency test.

## H-002: Identity model never created (BUG-002)
- See P-003. Fixed in code; not verified by a test or number.

## H-003: New users stuck in a challenge loop
- **Status**: Fixed by the developer, 2026-02-13 (commit "BugFix: Challenge loop on new user").
- **Fix**: Trust On First Use: the first session's device context is pinned, and later changes are flagged.

## H-004: CI could not reach Redis
- **Status**: Fixed by the developer, 2026-02-06 (four commits that day).
- **What we saw**: the integration tests failed in GitHub Actions.
- **Fix**: switched to a Redis image with password support, ran it with `--requirepass`, and set `PYTHONPATH`.

---

## The 2026-12-16 audit, finding by finding

One row is held back (P-014). Issue numbers 19 to 25 are the issues of M1.

| Audit ID | Severity | Finding | Tracked as | Plan |
|---|---|---|---|---|
| V-1 | Critical | One database client shared by every request | P-007 | Payouts app (M2b) |
| V-4 | High | Payment approval not atomic, no balance check | P-008 | Payouts app |
| V-3 | High | Pending and deactivated users keep access | P-009 | Payouts app |
| V-2 | Medium | Behavioural step-up enforced only in the browser | P-009 | Payouts app: the server enforces it |
| ML-6 | High | No authentication; CORS `*` | P-010 | M1, issue 21 |
| A-1 | High | The AI's answer can lift a ban | P-011 | M1, issue 24; the prompts in M1b |
| ML-3 | High | Teleportation rule can hard-block humans | P-013 | M1, issue 22 |
| ML-1 | High | Lost updates in session state | - | M1, issue 25 |
| ML-2 | Medium | Navigator layer mostly inert | P-013, PRIV-2 | M1, issue 23 |
| ML-4 | Medium | Model loaded up to 4 times per request; debug printing per keystroke | PRIV-6 | Printing: M1, issue 20. Loading: M2a |
| ML-5 | Medium | Blocking calls inside async handlers | PRIV-7 | M1, issue 25 |
| ML-7 | Medium | `pickle.loads` on database content | - | M2a |
| ML-8 | Low | A repeated question returns the wrong answer | PRIV-12 | M1, issue 21 |
| ML-9 | Low | Rate limit and ban check let requests through on Redis errors | - | M1, issue 25 |
| ML-10 | Low | The BUG-001 lock only works inside one process | - | M2a, with model storage |
| ML-11 | Info | Cold start challenges every gated action | PRIV-10 | M3 measures |
| ML-12 | Info | `mfa_status` is never used in scoring | - | Not used for trust (D-056) |
| V-5 | Medium | Sentinel's address defaults to the backend's own port | - | Payouts app |
| V-6 | Medium | Step-up "idle" timeout doesn't slide | - | Payouts app |
| V-7 | Medium | Client controls IP, device ID and session ID | P-012 | M1, issue 21; payouts app |
| V-8 | Low | Noisy logs with user data | - | Payouts app |
| V-9 | Info | New Sentinel session per page | - | Payouts app |
| V-10 | Low | ERP simulator state per process | - | Dropped with the old demo app |
| V-11 | Low | No backend tests | - | Payouts app |
| A-2 | Medium | Records over the rate limit dropped unreviewed | A-2 above | M1, issue 24 |
| A-3 | Low | Missing `confidence` crashes the judge | PRIV-31 | M1, issue 24 |
| A-4 | Medium | Language model calls block the event loop | - | Reviews run in their own thread since issue 4; not re-checked |
| A-5 | Low | Small mismatches between API and dashboard; CORS fallback `*` | - | The CORS part went with issue 4; the rest not re-checked |
| X-2 | Info | Every service holds the master database key | - | Fixed on the local stack: one login per service (D-029) |
| X-1 | Low | Two composes use the same container name and port | issue 3 | Fixed for the engine: its two old compose files are replaced by the one at the top. The auditor's is gone too (issue 4) |
| D-1 to D-8 | Doc drift | Docs disagree with the code | P-035, P-003 (D-3) | Fixed in issue 6. D-2 and D-6 are in the frozen old demo app and stay as they are |
