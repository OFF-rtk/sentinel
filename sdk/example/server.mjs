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
