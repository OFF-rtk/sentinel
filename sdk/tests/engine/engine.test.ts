/** The ready-made code with the real engine: the example's three answers, a login from start to end, an outage, and what was kept (SC-003, SC-004). */
import { type ChildProcess, spawn } from "node:child_process";
import { fileURLToPath } from "node:url";
import type { Browser, Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { BROWSERS, open } from "../browsers.js";
import { PAGE } from "../fields.js";
import { SETTINGS, Shop, Visitor } from "../shop.js";
import { compose, engineUrl, everythingKept, newApp, sql } from "./stack.js";

let keys: ReturnType<typeof newApp>, shop: Shop;
beforeAll(async () => {
  keys = newApp(SETTINGS);
  shop = await new Shop(engineUrl(), { key: keys.key }).start();
}, 120_000);
afterAll(async () => { await shop?.stop(); });

const now = () => performance.timeOrigin + performance.now();
const typing = (from: number) => Array.from({ length: 12 }, (_, i) => ({ press: from + i, kind: "letter", down: now() + i * 130, up: now() + i * 130 + 70 + (i % 5) * 9 }));
const batch = (from = 1) => ({ keys: typing(from), pointer: [{ kind: "move", x: 100, y: 100, at: now() }] });

async function example(key: string, file = "server.mjs"): Promise<{ url: string; process: ChildProcess }> {
  const server = fileURLToPath(new URL(`../../example/${file}`, import.meta.url));
  const process_ = spawn(process.execPath, [server], { env: { PATH: process.env.PATH, SENTINEL_URL: engineUrl(), SENTINEL_KEY: key, PORT: "0" }, stdio: ["ignore", "pipe", "pipe"] });
  const url = await new Promise<string>((done, fail) => {
    process_.stdout.on("data", (text) => { const found = String(text).match(/http:\S+/); if (found) done(found[0]!); });
    process_.stderr.on("data", (text) => fail(new Error(String(text))));
  });
  return { url, process: process_ };
}

describe.each(BROWSERS)("the example in %s", (name) => {
  let browser: Browser;
  beforeAll(async () => { browser = await open(name); });
  afterAll(async () => { await browser.close(); });

  async function withdraw(page: Page, fields: { wanted?: string; code?: string }): Promise<string> {
    await page.evaluate(() => { delete document.querySelector<HTMLElement>("[role=status]")!.dataset.do; });
    await page.type("[name=note]", "for rent");
    if (fields.wanted) await page.select("[name=wanted]", fields.wanted);
    if (fields.code) await page.type("[name=code]", fields.code);
    await page.click("button");
    return (await page.waitForSelector("[data-do]"))!.evaluate((e) => (e as HTMLElement).dataset.do!);
  }

  it("shows all three answers with a test key", async () => {
    const app = await example(keys.testKey);
    try {
      const page = await browser.newPage();
      await page.goto(app.url);
      for (const [wanted, todo] of [["allow", "go_on"], ["challenge", "ask_for_proof"], ["block", "stop"]]) expect(await withdraw(page, { wanted: wanted! })).toBe(todo);
      await page.close();
    } finally { app.process.kill(); }
  });

  it("with a real key: a new browser proves itself once", async () => {
    const app = await example(keys.key);
    try {
      const page = await (await browser.createBrowserContext()).newPage();
      await page.goto(app.url);
      expect(await withdraw(page, {})).toBe("ask_for_proof");
      expect(await withdraw(page, { code: "123456" })).toBe("go_on");
    } finally { app.process.kill(); }
  });
});

it.each(BROWSERS)("the example with a sentence in %s: typed it is enough, pasted it isn't, and the code is the other way", async (name) => {
  const app = await example(keys.key, "sentence.mjs"), browser = await open(name);
  try {
    const page = await browser.newPage();
    await page.goto(app.url);
    const change = async (button = "form button") => {
      await page.evaluate(() => { delete document.querySelector<HTMLElement>("#says")!.dataset.do; });
      await page.click(button);
      return (await page.waitForSelector("[data-do]"))!.evaluate((e) => (e as HTMLElement).dataset.do!);
    };
    const shown = () => page.waitForSelector("#sentence input").then(() => page.$eval("#sentence strong", (e) => e.textContent!));
    expect(await change()).toBe("ask_for_proof");
    await page.type("#sentence input", await shown(), { delay: 60 });
    expect(await change("#sentence button")).toBe("go_on");
    expect(await change()).toBe("ask_for_proof");
    const text = await shown();
    await page.focus("#sentence input");
    await page.evaluate((t) => document.execCommand("insertText", false, t), text);
    await page.click("#sentence button");
    await page.waitForFunction("document.querySelector('#sentence [role=status]').textContent.includes('not the whole sentence')", { timeout: 5000 });
    await page.click("#sentence button:last-of-type");
    await page.waitForSelector("#code:not([hidden])");
    await page.type("[name=code]", "123456");
    expect(await change()).toBe("go_on");
    const broken = await fetch(`${app.url}/language`, { method: "POST", body: "no JSON" });
    expect([broken.status, (await fetch(app.url)).status]).toEqual([400, 200]);
  } finally { await browser.close(); app.process.kill(); }
}, 60_000);

it("a login from start to end, then the next visit on the same device", async () => {
  const visitor = new Visitor(shop), user = "u-owner";
  expect((await visitor.behave(batch())).status).toBe(204);
  const first = await visitor.ask({ action: "login", user });
  expect(first).toMatchObject({ do: "ask_for_proof", proofs: ["code", "passkey"], record: { reasons: ["unknown_device"], missing: [], problem: null } });
  expect((await visitor.ask({ action: "login", user, proof: "code" })).do).toBe("go_on");
  await visitor.login(user);
  expect((await visitor.behave(batch(100))).status).toBe(204);
  expect((await visitor.ask({ action: "withdraw", user, details: { amount: 5 } })).do).toBe("go_on");

  await visitor.does((s, req, res) => s.forget(req, res));
  expect((await visitor.behave(batch(200))).status).toBe(204);
  expect((await visitor.ask({ action: "login", user })).do).toBe("go_on"); // the device is known
  await visitor.login(user);
  expect((await visitor.ask({ action: "withdraw", user })).record.missing).toEqual(["no_behaviour"]); // nothing came since the login
  expect(shop.problems).toEqual([]);
});

describe.each(BROWSERS)("a sentence instead of a code, in %s", (name) => {
  it("typed it is enough once, pasted it isn't, and it proves nothing for a withdrawal", async () => {
    const browser = await open(name), user = `u-types-${name}`;
    const sentences: string[] = [];
    shop.handler = async (s, req, res) => {
      if (req.url === "/ask") return s.ask(req, res, { action: "change language", user, role: "customer" });
      if (req.url === "/withdraw") return s.ask(req, res, { action: "withdraw", user, role: "customer" });
      res.setHeader("content-type", "text/html");
      res.end('<!doctype html><title>Language</title><div id="place"></div><script type="module">import { start, typeSentence } from "/sentinel/browser.js"; start(); window.show = (t) => typeSentence(document.querySelector("#place"), t).then((r) => { window.result = r; }); window.ready = true;</script>');
      return null;
    };
    try {
      const page = await (await browser.createBrowserContext()).newPage();
      await page.goto(shop.url + "/page");
      await page.waitForFunction("window.ready", { timeout: 5000 });
      const ask = (path = "/ask") => page.evaluate(async (p) => (await fetch(p)).json(), path) as Promise<any>;
      const show = async () => {
        const answer = await ask();
        expect(answer).toMatchObject({ do: "ask_for_proof", proofs: ["code", "email", "passkey"] });
        sentences.push(answer.sentence);
        await page.evaluate((t) => { void (window as any).show(t); }, answer.sentence); // it ends when they are done
        return answer.sentence as string;
      };
      const pasted = await show();
      await page.focus("#place input");
      await page.evaluate((t) => document.execCommand("insertText", false, t), pasted);
      await page.click("#place button");
      await page.waitForFunction("document.querySelector('#place [role=status]').textContent.includes('not the whole sentence')", { timeout: 5000 });
      await page.type("#place input", await show(), { delay: 60 });
      await page.click("#place button");
      await page.waitForFunction("window.result === true", { timeout: 5000 });
      expect((await ask()).do).toBe("go_on");
      expect((await ask()).do).toBe("ask_for_proof"); // a later challenge
      expect((await ask("/withdraw")).do).toBe("ask_for_proof");
    } finally { await browser.close(); }
    const kept = everythingKept();
    expect(kept.postgres).toContain(user);
    for (const [place, text] of Object.entries(kept)) for (const sentence of sentences) expect(text.includes(sentence), place).toBe(false);
  }, 60_000);
});

it("a name that the app doesn't know is asked about like any other", async () => {
  const visitor = new Visitor(shop);
  await visitor.behave(batch());
  expect((await visitor.ask({ action: "login", user: null })).do).toBe("ask_for_proof");
});

it("a robot's mouse is stopped, and the app goes on asking in that session", async () => {
  const visitor = new Visitor(shop), user = "u-robot", from = now();
  // As in engine/tests/test_blocks.py: perfectly straight, twice
  const lines = [from - 10_000, from - 5_000].flatMap((at) => [...Array.from({ length: 60 }, (_, i) => ({ kind: "move", x: 100 + i * 10, y: 100 + i * 10, at: at + i * 10 })),
    { kind: "click", x: 690, y: 690, at: at + 1000 }]);
  await visitor.ask({ action: "change language", user });
  expect((await visitor.behave({ keys: [], pointer: lines })).status).toBe(204);
  expect(await visitor.ask({ user })).toMatchObject({ do: "stop", record: { decision: "block", reasons: ["robot_mouse"] } });
  expect((await visitor.ask({ user, proof: "code" })).do).toBe("stop");
  expect((await visitor.behave(batch())).status).toBe(204);
  expect(sql(`SELECT count(DISTINCT session_id) FROM engine.blocks WHERE app = '${keys.app}'`)).toBe("1");
});

it("0 characters of any field are in anything that Sentinel stored or logged", async () => {
  const words: Record<string, string> = {};
  shop.handler = async (_, req, res) => { if (req.url === "/fields") { res.setHeader("content-type", "text/html"); res.end(PAGE); } return null; };
  for (const name of BROWSERS) {
    const browser = await open(name);
    try {
      const page = await browser.newPage();
      await page.goto(shop.url + "/fields").catch(() => {});
      await page.waitForFunction("window.ready", { timeout: 5000 });
      for (const id of ["text", "search", "email", "tel", "url", "area", "rich", "password", "shown", "once", "card", "marked"]) {
        words[`${name} ${id}`] = `Zq${name[0]}${id}Xw7`;
        await page.evaluate((i) => document.getElementById(i)!.focus(), id);
        await page.keyboard.type(words[`${name} ${id}`]!);
      }
      await page.evaluate("window.sentinel.flush()");
    } finally { await browser.close(); }
  }
  const visitor = new Visitor(shop);
  await visitor.ask({ user: "u-to-find" }); // shows that the search finds what is there
  const kept = everythingKept();
  expect(kept.postgres).toContain("u-to-find");
  expect(kept.redis).toContain("u-to-find");
  expect(kept.logs.length).toBeGreaterThan(100);
  for (const [field, word] of Object.entries(words)) for (const [place, text] of Object.entries(kept)) expect(text.includes(word), `${field} in ${place}`).toBe(false);
  expect(Object.keys(words)).toHaveLength(24);
}, 90_000);

describe("with the engine stopped", () => {
  const visitor = () => new Visitor(shop);
  beforeAll(() => { compose(["stop", "-t", "2", "engine"]); }, 60_000);
  afterAll(() => { compose(["start", "engine"]); }, 60_000);

  it.each([["login", "ask_for_proof"], ["withdraw", "hold"], ["change language", "go_on"]])("%s follows its rule within a second", async (action, rule) => {
    const from = performance.now();
    expect((await visitor().ask({ action, user: "u-outage" })).do).toBe(rule);
    expect(performance.now() - from).toBeLessThan(1000);
  });

  it("and what the app did is reported when it is back", async () => {
    compose(["up", "-d", "--no-deps", "--no-recreate", "--wait", "engine"]);
    const read = () => sql(`SELECT string_agg(r::text, ' ') FROM engine.outcomes r WHERE app = '${keys.app}'`);
    await expect.poll(() => ["asked_for_proof", "held", "went_on"].filter((did) => read().includes(did)), { timeout: 20_000, interval: 1000 }).toHaveLength(3);
  }, 60_000);
});
