# Errors of `/v1`

Every error has the same form. `word` never changes its meaning; `says` is one sentence for a person. Neither repeats what you sent.
```json
{ "error": { "word": "bad_value", "says": "A value is missing, unknown or not allowed.", "where": ["client.address"],
             "more": "https://github.com/OFF-rtk/sentinel/blob/main/docs/api/errors.md#bad_value" } }
```
**No error is an allow.** When you can't get an answer, follow the action's own [`without_answer`](settings.md).
"Again" means: the same request, unchanged. With `Retry-After`, wait that many seconds first.

| Word | Status | What happened | What to do |
|---|---|---|---|
| <a id="bad_value"></a>`bad_value` | 422 | A value is missing, unknown or not allowed. `where` names the fields of the contract; a field it doesn't have is shown as `?` | Correct the code |
| <a id="unreadable"></a>`unreadable` | 422 | The body is not JSON, or can't be read as it: broken characters, or some 1,000 lists in each other | Correct the code. Don't treat it as an outage: a visitor may have caused it |
| <a id="too_large"></a>`too_large` | 413 | The body is over 1 MB | Send smaller batches |
| <a id="too_slow"></a>`too_slow` | 408 | The body took longer than 10 seconds to arrive. The connection is closed | Again, over a new connection |
| <a id="unknown_action"></a>`unknown_action` | 422 | The action isn't in the app's settings | Correct the name, or [load the settings](settings.md) |
| <a id="proof_does_not_count"></a>`proof_does_not_count` | 422 | No action of the app takes this proof | Use another proof, or change the settings |
| <a id="test_only"></a>`test_only` | 422 | `test_answer` was sent with a real key | Take it out |
| <a id="key_needed"></a>`key_needed` | 401 | No key, or one that doesn't work (any more) | Check the key |
| <a id="keys_away"></a>`keys_away` | 503 | Sentinel can't check keys now | Again, a little later |
| <a id="no_session"></a>`no_session` | 404 | No such session, or it has ended. Before a login that can be sooner than after 30 minutes, when very many visitors come | Start a new one, and count its batches from 1. Were they waiting for a code? Report the same code for the new session, don't send another |
| <a id="no_sentence"></a>`no_sentence` | 404 | No sentence can be typed in this session: none was shown, it is older than 5 minutes, was typed wrong 5 times, or its action was asked again | Ask for your own proof, or ask about the action again |
| <a id="other_user"></a>`other_user` | 403 | The session belongs to another user | Never use a session for two people. Start a new one |
| <a id="other_device"></a>`other_device` | 403 | The session was started for another device | Treat it as a stolen session: log them out |
| <a id="login_first"></a>`login_first` | 409 | The session has no user yet, and this needs one | Report `login_worked` first, or leave `user` out of a batch |
| <a id="after_login"></a>`after_login` | 409 | The session has its user, so there is no login to ask about | Ask about the real action. For another login start a new session |
| <a id="blocked"></a>`blocked` | 409 | The session is blocked. A proof or a login doesn't change that | Stop. Don't start a new session for them by yourself |
| <a id="still_blocked"></a>`still_blocked` | 429 | The session is blocked, and heard so less than 10 seconds ago | As `block` |
| <a id="old_batch"></a>`old_batch` | 409 | A newer batch, or another one with this number, was kept already | Go on with the next number |
| <a id="question_used"></a>`question_used` | 409 | This `question` was asked before with something else in it | Use a new `question` |
| <a id="report_used"></a>`report_used` | 409 | This `report` was sent before with something else in it | Use a new `report` |
| <a id="too_many"></a>`too_many` | 429 | More than the app, the session or the user may send. Also: no room for one more session before a login | Again, after a second. Hold the action until then, also with a proof: anybody can cause this |
| <a id="not_kept"></a>`not_kept` | 503 | A part of Sentinel is away or busy, and nothing was kept or decided | Again. For a decision: the action's rule |
| <a id="no_such_address"></a>`no_such_address` | 404, 405 | `/v1` doesn't have this address, or not with this method. A slash at the end makes another address; one in a user's name is `%2F` | Correct the code |
| <a id="internal"></a>`internal` | 500 | A mistake in Sentinel | Hold the action, and tell the admin. Something in this request caused it, so it is no outage |
