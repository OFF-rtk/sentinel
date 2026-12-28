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
| `address` | Gives the visitor's own address. Needed behind a proxy, else all visitors seem to be in one place, and share the limit of 20 new visits in 10 seconds |
| `store` | Where visits are kept. Needed when your app runs in several processes: `get`, `set` (with the seconds to keep it) and `delete`. Without it they are in memory, and a restart asks some users for a proof again |
| `secureCookies` | `false` only on your own computer |
| `onProblem` | Gets each problem as a text, without keys or users. Without it, `console.warn` |

| Call | When |
|---|---|
| `await sentinel.route(req, res)` | First, for every request. It answers two addresses: `GET /sentinel/browser.js` and `POST /sentinel/behaviour`. With Express: `app.use(sentinel.route)` |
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
- **No answer is never an allow**, unless that action's `without_answer` is `go_on` and it is an outage: see [below](#without-an-answer).
- **After a block** it stays in the blocked session and goes on asking, so it notices when a person lifts the block. Only `forget` starts anew, or Sentinel saying that the session is over.
- **One session per visit**, with its numbers and its user. A new user, a new login or an ended session gets a new one. Without an answer it tells Sentinel later what your app did, as long as your app isn't restarted.
- **Two cookies that scripts can't read**: a random number for the browser, which Sentinel knows as the device, and one for the visit. Sentinel's session stays on your server.

### Without an answer
| Why | `go_on` | `ask_for_proof` | `hold` |
|---|---|---|---|
| **An outage**: Sentinel or its storage is away or slow | `go_on` | Your proof is enough | `hold` |
| **The app's side**: the key was revoked, too many requests, the settings aren't loaded. Or the time went by behind the visitor's own requests | `hold` | Your proof is enough | `hold` |
| **This request**: a value that Sentinel refuses or stumbles over | `hold` | `hold`, also with a proof | `hold` |

A visitor can cause the last two, so they never open anything. Somebody who overloads Sentinel with many visits causes an outage too, and that can't be told from others: choose `go_on` only where a wrong yes costs nothing.

## In the page
```js
import { start } from "/sentinel/browser.js";
const sentinel = start();
await sentinel.flush(); // before you send an action, so that Sentinel has the last keys first. Half a second at most, and it never fails
```
**What leaves the page**: for each key press a number, its kind (letter, digit, space, punctuation, delete, enter, other) and when it went down and up; for the mouse where and when, at most 60 times a second. **Never which key.**
Not even the kind is sent from passwords (also when the page shows them), fields shown as dots, fields with an `autocomplete` for a password, a one-time code or a card, and closed components.

**Mark what it can't know**: a card, code or PIN field without `autocomplete` looks like any other. Put `data-sentinel-secret` on the field or on anything around it. Inside, the place of a click isn't sent either, so mark on-screen PIN pads: there the place is the digit. Moves of the mouse are still sent.

Not seen: what happens inside an iframe. A phone's keyboard often doesn't say which kind a key is; then it is `other`.

## Work on it
```bash
npm ci
npm run check          # types
npm test               # a stand-in for Sentinel; the page in a real Firefox and Chromium
npm run test:engine    # the real engine, in a stack of its own: tests/engine/stack.ts
npm run example        # needs SENTINEL_KEY
```
