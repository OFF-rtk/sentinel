# Quickstart: protect your first action

You build a page with one action, "Withdraw", and Sentinel says **allow**, **challenge** or **block** before it happens. Three small files, no other package.

You need: Docker, Node.js 22 and this repo. Everything runs on your own computer. All commands use Bash.

## 1. Start Sentinel, and add your app
From the top of this repo. When Sentinel runs already, skip the first two lines.
```bash
bash scripts/create-env.sh
docker compose up --build --wait
docker compose run --rm migrate python /db/apps.py add my-shop         # shows your app's real key, once. It starts with sentinel_
docker compose run --rm migrate python /db/apps.py key my-shop --test  # shows a test key, which starts with sentinel_test_
```
Keep both keys for steps 4 and 5. They belong on your server, never in a page or in git.

## 2. Build the ready-made code
Once, from the top of this repo:
```bash
(cd sdk && npm ci && npm run build)
```

## 3. Your app
Make an empty folder anywhere, and take the code into it. Put the path of this repo in the last line:
```bash
mkdir my-shop && cd my-shop
npm init -y
npm install /path/to/sentinel/sdk
```
Now three files.

**`settings.json`**: which actions you ask about. This page only uses `withdraw`; `login` is there for later, and `change language` for step 7. For each action:
- `strictness`: how soon Sentinel asks for a proof, `strict`, `normal` or `relaxed`;
- `without_answer`: what *your* server does when Sentinel is away: `hold`, `ask_for_proof` or `go_on`. With `go_on` whoever can overload Sentinel gets through, so never where money moves;
- `proofs`: which second proofs of yours count: `code`, `passkey`, `email`. [More about settings](api/settings.md)
```json
{
  "actions": {
    "login": { "strictness": "normal", "without_answer": "ask_for_proof", "proofs": ["code", "passkey"] },
    "withdraw": { "strictness": "strict", "without_answer": "hold", "proofs": ["code", "passkey"] },
    "change language": { "strictness": "relaxed", "without_answer": "go_on", "proofs": ["code", "passkey"], "sentence": true }
  }
}
```

**`server.mjs`**: your server. It passes on what the page collects, and asks before the money moves.
```js
import { createServer } from "node:http";
import { readFileSync } from "node:fs";
import { Sentinel } from "sentinel-sdk/server";

const settings = JSON.parse(readFileSync(new URL("settings.json", import.meta.url)));
const page = readFileSync(new URL("page.html", import.meta.url));

const sentinel = new Sentinel({
  url: process.env.SENTINEL_URL ?? "http://127.0.0.1:8100",
  key: process.env.SENTINEL_KEY,
  settings,
  secureCookies: false, // only because this page has no https. Leave this line out in a real app
});

createServer(async (req, res) => {
  if (await sentinel.route(req, res)) return; // the page's script, and what it sends

  if (req.method === "POST" && req.url === "/withdraw") {
    const form = await bodyOf(req);
    const amount = typeof form?.amount === "string" ? Number(form.amount) : NaN; // whatever the page sends, only a number goes on
    if (!(amount > 0)) return res.writeHead(400).end();
    const user = "u-1001"; // a real app takes it from its own login, never from the page
    const proof = form.code === "123456" ? "code" : undefined; // a real app checks its own one-time code here

    const answer = await sentinel.ask(req, res, {
      action: "withdraw", user, role: "customer", details: { amount }, proof,
      testAnswer: sentinel.test ? form.wanted : undefined, // only a test key gives the answer you want
    });

    const says = {
      go_on: `Done: ${amount} euros are on their way.`, // only here the money moves
      ask_for_proof: "Please type the code from your app, then withdraw again.",
      hold: "This isn't possible right now. Please try again later.",
      stop: "For your security we stopped this. Please contact support.", // a real app also ends the login
    };
    return res.writeHead(200, { "content-type": "application/json" }).end(JSON.stringify({ do: answer.do, says: says[answer.do] }));
  }

  if (req.method === "GET" && req.url === "/") return res.writeHead(200, { "content-type": "text/html; charset=utf-8" }).end(page);
  res.writeHead(404).end();
}).listen(process.env.PORT ?? 3200, "127.0.0.1", function () {
  console.log(`Open http://127.0.0.1:${this.address().port}`);
});

async function bodyOf(req) {
  try {
    let text = "";
    for await (const part of req) text += part;
    return JSON.parse(text);
  } catch { return null; } // not JSON, or they left: that must not end the server
}
```

**`page.html`**: the page.
```html
<!doctype html>
<html lang="en">
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width">
  <title>Withdraw</title>
  <h1>Withdraw</h1>
  <form>
    <p><label>Amount in euros <input name="amount" inputmode="decimal" value="250" required></label></p>
    <p><label>Note <input name="note"></label></p>
    <p><label>Code from your app (here it is 123456) <input name="code" autocomplete="one-time-code"></label></p>
    <p><label>With a test key, Sentinel answers
      <select name="wanted"><option>challenge</option><option>allow</option><option>block</option></select></label></p>
    <button>Withdraw</button>
  </form>
  <p role="status"></p>
  <script type="module">
    import { start } from "/sentinel/browser.js";
    const sentinel = start(); // collects how somebody types and moves the mouse, never what they type

    document.querySelector("form").addEventListener("submit", async (event) => {
      event.preventDefault();
      const form = Object.fromEntries(new FormData(event.target));
      await sentinel.flush(); // the last keys first, then the action
      const reply = await fetch("/withdraw", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(form) });
      const answer = await reply.json();
      const status = document.querySelector("[role=status]");
      status.dataset.do = answer.do;
      status.textContent = answer.says;
      if (answer.do === "go_on") event.target.elements.code.value = ""; // a code is for one time
    });
  </script>
</html>
```

**Tell Sentinel the settings too.** From the top of the Sentinel repo:
```bash
docker compose run --rm -T migrate python /db/apps.py settings my-shop < /path/to/my-shop/settings.json
```
They count within 60 seconds. Until then the page says "This isn't possible right now", and your server's window says `unknown_action`.

## 4. See all three answers
In your app's folder. The second line waits for you: paste the **test** key and press Enter. It shows nothing.
```bash
unset SENTINEL_KEY
read -rs SENTINEL_KEY && export SENTINEL_KEY
node server.mjs
```
Open the address it prints. Choose an answer and press Withdraw:

| You choose | The page says |
|---|---|
| allow | Done: 250 euros are on their way. |
| challenge | Please type the code from your app, then withdraw again. |
| block | For your security we stopped this. Please contact support. |

With a test key you always get the answer you chose, so typing the code changes nothing yet. That comes in step 5.

## 5. Real answers
Stop your server with Ctrl+C, and do step 4 again with the **real** key. The choice of an answer does nothing now.
1. Press Withdraw. It is a **challenge**: Sentinel doesn't know this browser yet.
2. Type the code 123456 and press Withdraw again: **allow**. This browser is known from now on.
3. Press Withdraw once more, without a code: **allow**.
4. Stop Sentinel: open a second terminal at the top of its repo and run `docker compose stop engine`. Press Withdraw. Within a second your page says "This isn't possible right now", because `without_answer` is `hold`.
5. Run `docker compose start engine` there, wait about ten seconds, and it is **allow** again.

## 6. Your own action
Say, "change payout account". In this order:
1. **`settings.json`**: add it beside `withdraw`. The name is yours: letters, digits, spaces, `_` and `-`, at most 60. Only `login` has a fixed meaning.
   ```text
   "change payout account": { "strictness": "strict", "without_answer": "hold", "proofs": ["code", "passkey"] }
   ```
2. **Load the settings** again, as at the end of step 3, and wait a minute.
3. **`server.mjs`**: ask before you do it, where your server handles that request, and act on `answer.do`.
   ```text
   const answer = await sentinel.ask(req, res, { action: "change payout account", user, role: "customer", details: { country: "DE" }, proof });
   ```
   - `role`: `customer`, `staff` or `admin`. Never call your staff a customer: ordinary actions of customers are not reviewed.
   - `details`: what you want to find in Sentinel's record later. It doesn't change the answer. No names, emails or account numbers. Check what comes from the page first, as the example does with the amount.
   - `proof`: only when they passed your second proof just now.
4. **The page**: `await sentinel.flush()` before it sends the action. One `start()` is enough for the whole page.
5. **Restart your server**: it reads the settings when it starts.

## 7. Something small: a sentence instead of a code
For an action that harms nobody, such as `change language`, you can set `"sentence": true`. Then somebody whom Sentinel doesn't know can type a short sentence instead of a code. It shows that somebody types now, **not who**; a program that reads
your page can type it too. It never makes a browser known.

**You are responsible for choosing only actions that harm nobody.** Sentinel can't know what your action does. It refuses the setting for names that sound like money, a payout method, email or a login, but that only catches mistakes ([when it is allowed](api/settings.md#a-typed-sentence)).

1. **Your server** gives `answer.sentence` to the page, beside `answer.do`. It is `null` when no sentence is enough.
2. **The page** shows the box, and sends the action again when it was right:
   ```text
   import { start, typeSentence } from "/sentinel/browser.js";
   if (await typeSentence(document.querySelector("#sentence"), answer.sentence)) sendAgain();
   else showYourOwnCodeField(); // and put the keyboard into it, unless they are typing somewhere else by now
   ```
Try it: in the folder `sdk` of this repo, with the real key of step 5, `npm run example:sentence`. In a browser that hasn't typed a code yet, press Change and type the sentence. Press Change again and paste it: that is not enough.

## The four words
| `answer.do` | Do this |
|---|---|
| `go_on` | Do the action, now and once |
| `ask_for_proof` | Not yet. Ask for one of `answer.proofs`, your own second proof. When it was right, ask again with `proof`. When there is an `answer.sentence`, typing that is enough too (step 7) |
| `hold` | Not now. Say that it isn't possible at the moment |
| `stop` | Don't do it. End their login with `sentinel.forget(req, res)` and your own logout |

`answer.record` has the reasons, for your own records. Never show them to the user: they would tell an attacker what to change.

## Before you use it in a real app
- Take the user from your own login, and check your own one-time code. The example has both written into it.
- Leave out `secureCookies: false`. Then the cookies need https.
- Behind a proxy, say where the visitor's own address is: `address: (req) => req.headers["x-real-ip"]`. Only when your proxy sets that itself.
- Mark fields for a PIN, a card or a code, and PIN pads: `data-sentinel-secret` on them or around them. Then not even the kind of a key, a click or a move leaves that area. A mark inside a closed component isn't seen: put it on the component.
- Limit login tries yourself, for each address and each user, before you ask Sentinel. It takes only so many questions a second from an app, and then every login has to wait: in our try one stranger with 60 tries a second held up 15 of 20 honest logins. They worked again at most half a second after it stopped ([D-103](../.claude/decisions.md)).
- Ask at the login too, and call `sentinel.loggedIn(req, res, user)` when it worked.

All of this is in [the ready-made code](../sdk/README.md). Another language than JavaScript? [The contract](api/README.md) is all you need.

## When something is wrong
Your server's window says it, starting with `Sentinel:`. The words are explained in [Errors](api/errors.md).

| It says | Do this |
|---|---|
| `the app's key is missing` | Step 4, the `read` line, in the same window |
| `key_needed` | The key is wrong or was revoked. Do step 4 again |
| `unknown_action` | Load the settings (end of step 3), and wait a minute. Did you change the file since? Load it again |
| `the action "..." is not in your settings` | The name in `server.mjs` isn't in `settings.json`, or the server wasn't restarted |
| `not reachable`, `too slow` | Sentinel isn't running, or has just started: step 1 |
| `the proof was not reported` | The same, while somebody typed a code. The next question asks for a new one |
| `Cannot find package 'sentinel-sdk'` | Step 3, the `npm install` line, in your app's folder |
| `Cannot find module` with `dist` in it | Step 2 |
