# The ready-made code

For an app that asks Sentinel: `browser/` for its page, `server/` for its server. TypeScript, without other packages at run time. It isn't published: apps use it from this repo (D-090).
Start with the [quickstart](../docs/quickstart.md). It speaks [the contract `/v1`](../docs/api/README.md), which other languages use directly.

```mermaid
flowchart LR
    P["Page<br/>sdk/browser"] -- "times, kinds of keys, mouse" --> S["Your server<br/>sdk/server"]
    S -- "app key: session, behaviour, question, reports" --> E[Sentinel]
    E -- "allow, challenge, block" --> S
```
The page never talks to Sentinel, and never says who the user is (D-080).

## On the server
```ts
import { Sentinel } from "sentinel-sdk/server";
const sentinel = new Sentinel({ url, key, settings });
```
| Option | |
|---|---|
| `url`, `key`, `settings` | Needed. `settings` is the same file that Sentinel has. A mistake in it is an error at the start |
| `address` | Gives the visitor's own address. Needed behind a proxy, else all visitors seem to be in one place |
| `store` | Where visits are kept. Needed when your app runs in several processes: `get`, `set` (with the seconds to keep it) and `delete`. Without it they are in memory, and a restart asks some users for a proof again |
| `secureCookies` | `false` only on your own computer |
| `onProblem` | Gets each problem as a text, without keys or users. Without it, `console.warn` |

| Call | When |
|---|---|
| `await sentinel.route(req, res)` | First, for every request. It answers three addresses: `GET /sentinel/browser.js`, `POST /sentinel/behaviour` and `POST /sentinel/sentence`. With Express: `app.use(sentinel.route)` |
| `await sentinel.ask(req, res, { action, user, role, details, proof })` | Before an action happens. `proof` only when they passed your own second proof just now for it |
| `await sentinel.loggedIn(req, res, user)` | The login worked. Before that, ask about `login`: with `user: null` for a name you don't know |
| `await sentinel.forget(req, res)` | They logged out, or you ended their login after a `stop` |
| `loginFailed(req, res, user)`, `proofFailed(req, res, user, proof)`, `fraud(user, reference)` | Reports. They change no decision yet; M3 measures with them |

Call them before you send your own answer: a new browser gets two cookies with it.

### A login
```ts
const user = await findUser(form.name);                       // null when there is none
const right = await checkPassword(user, form.password);
const proof = right && form.code && (await checkCode(user, form.code)) ? "code" : undefined;
const answer = await sentinel.ask(req, res, { action: "login", user: user?.id ?? null, role: "customer", proof });
if (!right) { await sentinel.loginFailed(req, res, user?.id ?? null); return sayWrongNameOrPassword(); }
if (answer.do === "ask_for_proof") return askForCode(answer.proofs);
if (answer.do !== "go_on") return sayNotNow();
await sentinel.loggedIn(req, res, user.id);
```
Ask also when the password was wrong. Else the time your answer takes tells which passwords are right.

### What it does by itself
- **It answers within a second** (SC-003): half a second for one request, 0.9 seconds for all of it. A question without an answer is asked once more with the same number, so it counts once.
- **No answer is never an allow**, unless that action's `without_answer` is `go_on`. When Sentinel *refuses* a question, also `go_on` becomes `hold`: a refusal can be caused from outside, an outage hardly.
- **`ask_for_proof` without Sentinel**: when they pass your proof, that is enough. `hold` stays a hold.
- **After a block** it stays in the blocked session and goes on asking, so it notices when a person lifts the block. Only `forget` starts anew, or Sentinel saying that the session is over.
- **One session per visit**, with its numbers and its user. A new user, a new login or an ended session gets a new one. Without an answer it tells Sentinel later what your app did, as long as your app isn't restarted.
- **Two cookies that scripts can't read**: a random number for the browser, which Sentinel knows as the device, and one for the visit. Sentinel's session stays on your server.

## In the page
```js
import { start } from "/sentinel/browser.js";
const sentinel = start();
await sentinel.flush(); // before you send an action. Half a second at most, and it never fails
```
**What leaves the page**: for each key press a number, its kind (letter, digit, space, punctuation, delete, enter, other) and when it went down and up; for the mouse where and when, at most 60 times a second. **Never which key.**
Not even the kind is sent from passwords (also when the page shows them), one-time codes, card fields, and fields inside of closed components. Mark others yourself: `<input data-sentinel-secret>`. For codes and cards it goes by their `autocomplete`.

### A sentence instead of a code
```js
import { typeSentence } from "/sentinel/browser.js";
const passed = await typeSentence(place, answer.sentence); // `sentence` of what ask() returned, given to the page by your server
```
Only for [an action that harms nobody](../docs/api/settings.md#a-typed-sentence); otherwise `answer.sentence` is `null`. It shows a box in the element `place`. `true`: send the action again, and the next `ask` with the same `details` can say `go_on`. `false`: they can't type it, or no try is left, so ask for your own proof.
- **What leaves the page**: a character only where it is the one that the sentence has there. Any other goes as "wrong". Your server passes it on and keeps nothing; Sentinel compares it and forgets it.
- Text that comes in several characters at once (pasted, dropped, a whole suggested word) or from a script doesn't count. So a phone's keyboard that swipes words doesn't work here; the other button does.
- What they type in the box isn't sent as behaviour, so Sentinel learns nothing from it.
- **Limit**: a program that reads the page can type the sentence too. It is no proof of a person, and never one of *which* person.

Not seen: what happens inside an iframe. A phone's keyboard often doesn't say which kind a key is; then it is `other`.

## Work on it
```bash
npm ci
npm run check          # types
npm test               # a stand-in for Sentinel; the page in a real Firefox and Chromium
npm run test:engine    # the real engine, in a stack of its own: tests/engine/stack.ts
npm run example        # needs SENTINEL_KEY
```
