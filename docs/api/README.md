# Connect an app: the contract `/v1`

An app asks Sentinel before it lets somebody do something that matters: log in, withdraw money, change the payout account. Sentinel answers **allow**, **challenge** (ask for
your own second proof) or **block**. This page is the whole contract. Every example on it is run by a test.

- **New here? Start with the [quickstart](../quickstart.md).** An app in JavaScript or TypeScript has [ready-made code](../../sdk/README.md) for all of this.
- **Your server calls Sentinel, never the page.** Who has the key is the app.
- **Your server says who is asking**: the user from your own login, the device from your own cookie, the action from your own code. Take none of them from what the page sends.
- **The version** is in the address. `/v1` may still change until an app that isn't ours uses it (D-084). [openapi.v1.json](openapi.v1.json) is its exact form, and a check fails when the engine differs from it.
- [Errors and what to do](errors.md) · [Settings of an app](settings.md) · The older addresses: [engine/docs/api.md](../../engine/docs/api.md)

## Before you start
Whoever runs Sentinel, the admin, does this once on its server, from the top of the repo with the stack running:
```bash
docker compose run --rm migrate python /db/apps.py add shop                          # your app, and its real key. It is shown once
docker compose run --rm migrate python /db/apps.py key shop --test                   # a key to try things out
docker compose run --rm -T migrate python /db/apps.py settings shop < settings.json  # which actions you ask about
```
Or in the dashboard, under **APPS**.
- **The address** is `http://127.0.0.1:8100` on that server itself, and nowhere else: Sentinel opens no port to the network. For an app on another computer the admin has to put a connection with TLS
  in front of it, because the key travels in every request.
- **The key** belongs in your server's secrets, never in the page or the code. A new one works within a second or two, a revoked one stops within 60 seconds.
- **How long to wait for an answer**: the [ready-made code](../../sdk/README.md) gives one request half a second and all of it 0.9 seconds; then the action's rule counts. That is chosen, not measured with real apps. On our laptop the middle one of 640 questions took 11.0 ms (`f508bc4`, asked at the old address `/evaluate`: [how it was measured](../../engine/docs/storage.md)); when a part of
  Sentinel hangs, each step gives up after 1 to 2.5 seconds, and some answers need several steps. An answer that comes after you stopped waiting is kept: ask again with the same `question`.

## Six addresses
| | When | Answer |
|---|---|---|
| `POST /v1/sessions` | Somebody opens your page, or has logged in | 201 with the session |
| `POST /v1/sessions/{session}/behaviour` | About once a second while they type or move the mouse | 204 |
| `POST /v1/decisions` | Before an action happens | 200 with the decision |
| `POST /v1/sessions/{session}/sentence` | They typed [a sentence](#a-sentence-instead-of-a-code) instead of a code | 200 with right or wrong |
| `POST /v1/outcomes` | You know more: the login worked, the code was right, it was fraud | 204 |
| `DELETE /v1/users/{user}` | You delete a user, or they ask you to | 204 |

Every request carries your key, `Authorization: Bearer <key>`, and JSON. A field that isn't in this contract is refused.

## A login, from start to end

**1. The page opens.** Nobody has logged in, so there is no user yet. Keep the session on your server or in a cookie that scripts can't read.
```json request POST /v1/sessions
{ "device": "d-7f3a" }
```
```json answer 201
{ "session": "ses_...", "test": false }
```
`device` is a random number that your server gave this browser, in a cookie that scripts can't read. Check that it is one of yours before you pass it on. Leave it out when there is none; then every session needs a proof of its own.
When your user is logged in already, add `"user"`: the session is theirs from the start.

**2. They type and move the mouse.** Your page collects, your server passes it on.
```json request POST /v1/sessions/{session}/behaviour
{ "number": 1,
  "keys": [ { "press": 1, "kind": "letter", "down": 1767000000100.5, "up": 1767000000181.0 },
            { "press": 2, "down": 1767000000290.0 } ],
  "pointer": [ { "kind": "move", "x": 210, "y": 300, "at": 1767000000400.0 },
               { "kind": "click", "x": 214, "y": 301, "at": 1767000000460.0 } ] }
```
204: it is kept. [More about behaviour](#behaviour).

**3. The password was right. Before you log them in, ask.**
```json request POST /v1/decisions
{ "session": "{session}", "question": "login-1", "action": "login", "user": "u-1001", "role": "customer",
  "client": { "device": "d-7f3a", "address": "203.0.113.45", "browser": "Mozilla/5.0 (X11; Linux x86_64; rv:140.0) Gecko/20100101 Firefox/140.0" },
  "last_batch": 1 }
```
```json answer 200
{ "decision": "challenge", "reasons": ["unknown_device"], "missing": [], "proofs": ["code", "passkey"], "sentence": null,
  "reference": "evt_...", "counts_until": "2026-12-28T10:05:00Z", "test": false }
```

**4. It is a challenge, so you send a code, and they type it.** Tell Sentinel at once, then ask again **with a new question**.
```json request POST /v1/outcomes
{ "report": "r-1", "outcome": "proof_passed", "session": "{session}", "user": "u-1001", "proof": "code" }
```

Asked again, it says allow. (Without asking again, the login stays an open case for the review.)

**5. Now it is an allow. Log them in, and say so.** From here on the session belongs to this user, and to nobody else.
```json request POST /v1/outcomes
{ "report": "r-2", "outcome": "login_worked", "session": "{session}", "user": "u-1001" }
```

**6. Later they withdraw money.** The same question as in step 3, with another action and its details.
```json request POST /v1/decisions
{ "session": "{session}", "question": "withdraw-1", "action": "withdraw", "user": "u-1001", "role": "customer",
  "client": { "device": "d-7f3a", "address": "203.0.113.45", "browser": "Mozilla/5.0 (X11; Linux x86_64; rv:140.0) Gecko/20100101 Firefox/140.0" },
  "details": { "amount": 250, "currency": "EUR" }, "last_batch": 1 }
```

**7. They log out.** Forget the session, and start a new one for whoever comes next.

**Something else before a login**, such as a new password: once you know who it is, for example by a link you sent, start a session with that `user` and ask in it.

## The decision
| | Do this |
|---|---|
| `allow` | Go on |
| `challenge` | Don't do it yet. Ask for one of `proofs`, report `proof_passed`, ask again with a new `question`. When there is a `sentence`, [typing it](#a-sentence-instead-of-a-code) is enough too |
| `block` | Don't do it. The session is blocked until `counts_until`; a proof doesn't change that. Other sessions of the user go on. A person can lift a block earlier, so a later question may get another answer |
| **An error, or no answer in time** | **Never an allow.** Follow the action's own rule, [`without_answer`](settings.md). But hold a `go_on` when the error isn't 502, 503 or 504: a visitor can cause others with a strange value ([the whole table](../../sdk/README.md#without-an-answer)) |

- **An answer is for one action with its details, once.** Do the action in the same step in which you mark the answer as used, and only before `counts_until`: 5 minutes for `allow` and
  `challenge`, the end of the block for `block`. Sentinel can't see whether you use it twice.
- **`question`** is your own number for this question, in this session. Asked again within 5 minutes it gets the same answer, so after an error or a time-out just send the
  same request again. The same number with anything else in it is refused.
- **`reasons`** say why it isn't an allow; **`missing`** says what Sentinel didn't have. Both are fixed words, listed below. They are for your server and your records. **Don't show them
  to the user**: they would tell an attacker what to change.
- **`reference`** names Sentinel's record of this answer. Keep it with your order.
- **`user`: `null`** is for a login with a name that you don't know. It is judged like a new device, and the name itself is not sent. So your answer needs as long as for a real account.
- **`last_batch`** is the number of the last behaviour you passed on. When Sentinel has less than that, or something in between never came, `missing` has `behaviour_incomplete`.
  **It is told once**: after an `allow` that counts for every action, the next answer doesn't have it any more. An app that holds a payout because of it has to remember it for the session.
- **After the login, go on sending behaviour.** What came before it counts for the login only, except that typing which could not be read stays `unreadable_typing` until typing comes that can, or a proof that every action takes. When nothing came since the login, `missing` has `no_behaviour` and the answer is a challenge, unless a proof of the last login covers it.
- **`role`**: `customer`, `staff` or `admin`. Ordinary actions of a `customer` are not looked at by a person or the AI when nothing was noticed. So never call your staff a customer.
- **`client`** is who sends this request now. When the device isn't the one of the session, there is no answer: somebody took the session along.
  `address` is the user's own. Behind a proxy, take it from where your proxy puts it; with the proxy's address Sentinel sees nobody travel.
- **`details`**: what you want in the record, at most 20,000 characters. A person can read them there. The AI gets only [those it knows](../../auditor/api/README.md).
- **Before `login_worked` only `login` can be asked**, and after it `login` can't. Otherwise a user could be exchanged after the login, or a withdrawal be called a login, which a code clears of any review.

| `reasons` | |
|---|---|
| `unknown_device` | Nobody has proven yet that this device is the user's. Normal for a first login |
| `blocked_before` | This session is blocked, or somebody was blocked on this device in the last 24 hours |
| `unusual_typing`, `unusual_mouse` | Not like this user, or not like a hand. Alone it never blocks |
| `fast_travel` | Far from the last place in little time. A VPN looks the same |
| `robot_mouse` | The mouse moved as no hand does. It blocks |
| `too_many_strikes` | Too much went wrong in this session before. It blocks |

| `missing` | |
|---|---|
| `no_behaviour` | Not one key or mouse event came, after a login: not one since then. The script was blocked, or there is no page |
| `unreadable_typing` | There was typing, but too little of it could be measured |
| `behaviour_incomplete` | Some of it never came, or not yet |
| `sentinel_fault` | A part of Sentinel is away or damaged. It says nothing about the user |

## Behaviour
- **`number`** starts at 1 and goes up by 1 for each batch of the session, also over several pages. The same batch sent again is fine and counts once. One that is older than the last is refused.
  Missing numbers are noticed: more than 10 in a row drop what was collected and count against the session.
- **After an error, send the same batch again.** A batch is kept whole or not at all.
- **`keys`: never which key, only its kind**: `letter`, `digit`, `space`, `punctuation`, `delete`, `enter`, `other`. For a password field leave the kind out. `press` is the number of the press; it only has to be another one for each press of the session.
  When a key goes up only in a later batch, send its `press` again with `up`, and the same kind. A key that is held down is one press.
- **`pointer`**: `move` or `click`, at most 60 a second.
- **Times** are milliseconds. Only their differences count, so the clock may be wrong, but it has to be one clock for the whole session.
- Once the session has a user, also send `"user"`.

## Outcomes
`report` is your own number for this report. Sent again it changes nothing and gets the same 204, so repeat it until it arrives.

| `outcome` | Needs | What it does |
|---|---|---|
| `login_worked` | `session`, `user` | The session belongs to this user from now on. What was typed before is not learned |
| `proof_passed` | `session`, `user`, `proof`: `code`, `email` or `passkey` | For 5 minutes it answers a challenge of each action that [takes this proof](settings.md). The device becomes known only by a proof that **every** action takes. In a session without a user it also makes the session theirs |
| `login_failed`, `proof_failed` | `session`, `user` (`null` for a name you don't know) | Kept |
| `fraud_confirmed` | `user`, `reference` | Kept. Also weeks later |
| `went_on_without_answer` | `user`, `action`, `did`: `asked_for_proof`, `held` or `went_on` | Kept. `session` when there is one |

- **`proof_passed` means your own second proof**, never the password: whoever stole it would be the owner to Sentinel. **Report it at once or not at all.** The 5 minutes start when Sentinel first hears of
  it. When the user is gone by then, don't send it later; they type a new code next time.
- For now, what is "kept" changes no decision. M3 uses it to measure how good the decisions are.

## A sentence instead of a code
For an action that harms nobody, [your settings can allow](settings.md#a-typed-sentence) a typed sentence. Then a challenge about it has a `sentence`; in every other answer it is `null`. Somebody who can't type it uses one of `proofs`.

**It shows that somebody types now, not who.** So it is no proof: it answers one question about this action with the same `details`, within 5 minutes after it was shown, and nothing else. No device becomes known, nothing is learned, and what counts for your other actions stays as it was. A program that reads your page can type it too.

Your page sends what was typed to your server, which passes it on. `character` only where it is the one that the sentence has there; for any other one send `null`, because somebody may type a secret into the wrong field. `at` is when it was typed.
```text
POST /v1/sessions/{session}/sentence
{ "attempt": "7c1f", "user": "u-1001", "typed": [ { "character": "t", "at": 1767000000100.5 }, { "character": null, "at": 1767000000290.0 } ] }

{ "passed": false, "tries_left": 4 }
```
- `attempt` is your own number of this try. After no answer, send the same again: it counts once.
- It shares its limit with behaviour: [too many](errors.md) at once get a 429.
- `passed`: ask again, with a new `question` and the same `details`. A time in the details would make it another question, so leave it out.
- It has to be the whole sentence, typed one character after the other: at least 0.04 seconds each, also by Sentinel's own clock. So pasted text isn't enough. That limit is chosen, not measured.
- Each challenge shows a new sentence, and only the last one of a session counts. After 5 wrong tries it is over.
- Sentinel compares the characters and forgets them. It keeps the number of the sentence and whether it was right. The sentences are in English.
- With a test key it is always the same sentence, and the next answer is still the one you ask for.

## Deleting a user
```
DELETE /v1/users/u-1001
```
Your own name for the user, written for an address: `a/b` is `a%2Fb`. No body. 204, also for somebody Sentinel never saw. After an error or no answer send it again, until the 204.

| | |
|---|---|
| Gone with the 204 | What was learned about their typing, their devices, their sessions |
| Soon after | Their name in every record, and with it address, place, device, browser, `details`, your own numbers of reports, and every text of a review of theirs |
| Stays, up to 90 days | The records themselves under a random name: which action, when, what Sentinel answered and why. So nobody can wipe the trace of a theft by deleting the account |
| A block | Runs to its end, at most an hour. Then it loses the name too |

- **They are logged in right now?** Their session has ended for Sentinel: the next request gets `no_session`. Log them out too.
- **Delete them on your side first.** Whoever still sends requests for them makes them known again. What arrives in the first minute after the deletion is removed as well; so the same name can be used again after a minute.
- **Not found: their name in what belongs to another user**, such as another user's `details`, or an analyst's verdict on somebody else. It goes with that record, after 90 days at most. So don't put names of other people into `details`.
- Your own copies, such as the `reference` beside an order, are yours to delete.

## Try it with a test key
A test key gives the answer you ask for, so that you can build all three screens. It works on `/v1` only, keeps nothing, and never touches real data.
```json request POST /v1/decisions
{ "session": "ses_test_...", "question": "q-1", "action": "login", "user": "anybody", "role": "customer", "test_answer": "block",
  "client": { "address": "203.0.113.45", "browser": "Mozilla/5.0" } }
```
- Without `test_answer` it is always `challenge`, so **a test key that is left in a real app lets nobody in by mistake**. Every answer to a test key says `"test": true`; your server
  can refuse to start when it sees that.
- **In the browser**: the dashboard has this text and a console at `/connect`, without a login. It takes test keys only.
- With a real key, `test_answer` is an error.
- Your requests are checked like real ones: values, actions and proofs of your settings. What a session did before is not: a test key keeps nothing, so a repeated or wrong order isn't noticed.

## Limits
| | |
|---|---|
| A batch | 1,000 keys, 5,000 pointer events, 1 MB |
| A session | 20 batches and 10 questions a second. It ends 30 minutes after its last use |
| A user | 60 batches and 30 questions a second, 20 sessions |
| All sessions before a login | A fixed part of Sentinel's memory for each app. When it is full, blocked sessions end first (they still answer `blocked`), then those with more than 3 strikes, which means that more than 10 batches in a row were missing seven times, then the one that was not used for the longest time: `no_session`, so start a new one. A code that you sent before that still counts: report it for the new session. Rarely `too_many`, when none may end ([why](../../engine/docs/storage.md#sessions-before-a-login)). **Limit new visits by address yourself**: Sentinel sees only your server |
| An app | 300 batches and tries at a sentence together, 50 questions, 50 reports (20 of them `proof_passed`) and 20 new sessions a second. The admin can [change them](../../engine/docs/storage.md#apps-keys-and-limits) |
| A typed sentence | 200 characters |
| Texts | 256 characters, `browser` 2,048, `question` and `report` 100. No control characters |
