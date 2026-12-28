// A second small app: "Change language" asks for a typed sentence instead of a code (docs/quickstart.md, step 7).
import { createServer } from "node:http";
import { readFileSync } from "node:fs";
import { Sentinel } from "sentinel-sdk/server";

const settings = JSON.parse(readFileSync(new URL("settings.json", import.meta.url)));
const page = readFileSync(new URL("sentence.html", import.meta.url));

const sentinel = new Sentinel({
  url: process.env.SENTINEL_URL ?? "http://127.0.0.1:8100",
  key: process.env.SENTINEL_KEY,
  settings,
  secureCookies: false, // only because this page has no https. Leave this line out in a real app
});

createServer(async (req, res) => {
  if (await sentinel.route(req, res)) return; // the page's script, what it collects, and the sentence they typed

  if (req.method === "POST" && req.url === "/language") {
    let text = "";
    for await (const part of req) text += part;
    let form;
    try { form = Object(JSON.parse(text)); } catch { return res.writeHead(400).end(); }
    const proof = form.code === "123456" ? "code" : undefined; // a real app checks its own one-time code here
    const answer = await sentinel.ask(req, res, { action: "change language", user: "u-1001", role: "customer", details: { to: String(form.language).slice(0, 40) }, proof });
    // The page gets what to do and the sentence. Never answer.record: it would tell an attacker what to change
    return res.writeHead(200, { "content-type": "application/json" }).end(JSON.stringify({ do: answer.do, sentence: answer.sentence }));
  }

  if (req.method === "GET" && req.url === "/") return res.writeHead(200, { "content-type": "text/html; charset=utf-8" }).end(page);
  res.writeHead(404).end();
}).listen(process.env.PORT ?? 3201, "127.0.0.1", function () {
  console.log(`Open http://127.0.0.1:${this.address().port}`);
});
