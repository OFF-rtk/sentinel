/** The ready-made code with the real engine: the example's three answers, a login from start to end, an outage, and what was kept (SC-003, SC-004). */
import { type ChildProcess, spawn } from "node:child_process";
import { fileURLToPath } from "node:url";
import type { Browser, Page } from "puppeteer-core";
import { createServer } from "node:http";
import type { AddressInfo } from "node:net";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { BROWSERS, open } from "../browsers.js";
import { PAGE } from "../fields.js";
import { SETTINGS, Shop, Visitor } from "../shop.js";
import { compose, engineUrl, everythingKept, newAdmin, newApp, sql } from "./stack.js";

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
    expect(await page.evaluate(() => document.activeElement?.getAttribute("name"))).toBe("code"); // whoever can't type the sentence goes on with the keyboard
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

describe("after a person lifted the block", () => {
  let admin: ReturnType<typeof newAdmin>;
  beforeAll(async () => { admin = newAdmin(); expect(await admin.lift("evt_none")).toBe("no_block"); });
  afterAll(() => admin.done());
  const robot = () => ({ keys: [], pointer: [now() - 10_000, now() - 5_000].flatMap((at) => [...Array.from({ length: 60 }, (_, i) => ({ kind: "move", x: 100 + i * 10, y: 100 + i * 10, at: at + i * 10 })),
    { kind: "click", x: 690, y: 690, at: at + 1000 }]) });
  const sessionsOf = (user: string) => sql(`SELECT count(DISTINCT payload #>> '{actor,session_id}') FROM engine.audit_logs WHERE app = '${keys.app}' AND payload #>> '{actor,user_id}' = '${user}'`);

  it("the user goes on in the same session, without a new login", async () => {
    const visitor = new Visitor(shop), user = "u-lifted", withdraw = { action: "withdraw", user };
    await visitor.behave(batch());
    expect((await visitor.ask({ action: "login", user, proof: "code" })).do).toBe("go_on");
    await visitor.login(user);
    await visitor.behave(batch(100));
    expect((await visitor.ask(withdraw)).do).toBe("go_on");
    await visitor.behave(robot());
    const blocked = await visitor.ask(withdraw);
    expect(blocked).toMatchObject({ do: "stop", record: { reasons: ["robot_mouse"] } });
    expect((await visitor.behave(batch(200))).status).toBe(204); // during the block
    expect((await visitor.ask({ ...withdraw, proof: "code" })).do).toBe("stop");

    expect(await admin.lift(blocked.record.reference)).toBe("lifted");
    expect((await visitor.behave(batch(300))).status).toBe(204);
    expect(await visitor.ask(withdraw)).toMatchObject({ do: "go_on", record: { decision: "allow", missing: [], problem: null } });
    expect((await visitor.ask({ action: "change language", user })).do).toBe("go_on");
    expect(sessionsOf(user)).toBe("1");
  });

  it("an old code whose report comes again only now doesn't count: the user is asked for a new one", async () => {
    const reports: { report: string; status: number }[] = [];
    let event = "", lifted = "";
    // Between the app and Sentinel: the first report of the code reaches Sentinel, its answer gets lost, and the block is lifted before it comes again
    const between = createServer(async (req, res) => {
      const parts: Buffer[] = [];
      for await (const part of req) parts.push(part as Buffer);
      const body = Buffer.concat(parts).toString(), said = JSON.parse(body);
      const reply = await fetch(engineUrl() + req.url, { method: "POST", headers: { authorization: req.headers.authorization!, "content-type": "application/json" }, body });
      const text = await reply.text();
      if (said.outcome === "proof_passed") {
        reports.push({ report: said.report, status: reply.status });
        if (event && !lifted) {
          lifted = await admin.lift(event);
          return void res.socket!.destroy();
        }
      }
      res.writeHead(reply.status, { "content-type": "application/json" }).end(reply.status === 204 ? undefined : text);
    });
    await new Promise<void>((done) => between.listen(0, "127.0.0.1", done));
    const other = await new Shop(`http://127.0.0.1:${(between.address() as AddressInfo).port}`, { key: keys.key }).start();
    try {
      const visitor = new Visitor(other), user = "u-old-code", login = { action: "login", user };
      await visitor.behave(batch());
      await visitor.behave(robot());
      const blocked = await visitor.ask(login);
      expect(blocked.do).toBe("stop");
      event = blocked.record.reference;
      const old = await visitor.ask({ ...login, proof: "code" });
      expect(lifted).toBe("lifted");
      expect(reports.map((r) => r.status)).toEqual([409, 204]); // blocked, then taken without counting
      expect(reports[1]!.report).toBe(reports[0]!.report);
      expect(old).toMatchObject({ do: "ask_for_proof", record: { decision: "challenge" } });
      expect((await visitor.ask({ ...login, proof: "code" })).do).toBe("go_on"); // a new one
      expect(reports[2]!.report).not.toBe(reports[0]!.report);
      expect(sessionsOf(user)).toBe("1");
    } finally {
      await other.stop();
      between.closeAllConnections();
      between.close();
    }
  });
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

describe("a visitor can't cause a go_on (the rule of this action, when Sentinel is away)", () => {
  const asks = (visitor: Visitor, details: object = {}) => visitor.ask({ action: "change language", user: "u-tries", details });

  it.each([900, 3_000, 100_000])("with %i lists in each other", async (depth) => {
    const visitor = new Visitor(shop);
    const nested = JSON.parse("[".repeat(depth) + "]".repeat(depth));
    const answer = await visitor.does((s, req, res) => s.ask(req, res, { action: "change language", user: "u-tries", role: "customer", details: { amount: nested } }));
    expect(answer).toMatchObject({ do: "hold", record: { decision: null } });
  });

  const big = (n: number) => ({ keys: Array.from({ length: 500 }, (_, i) => ({ press: 1_000 * n + i, kind: "letter", down: now() + i * 20, up: now() + i * 20 + 15 })),
    pointer: Array.from({ length: 1_000 }, (_, i) => ({ kind: "move", x: i % 700, y: (i * 7) % 500, at: now() + i * 17 })) });

  it("with 30 of the biggest batches in six other visits", async () => {
    const seen: string[] = [];
    for (let round = 0; round < 4; round++) {
      const others = Array.from({ length: 6 }, () => new Visitor(shop)), quiet = new Visitor(shop);
      for (const visit of [...others, quiet]) await visit.behave(batch());
      const sent = others.flatMap((visit) => [1, 2, 3, 4, 5].map((n) => visit.behave(big(n))));
      await new Promise((done) => setTimeout(done, 60));
      const from = performance.now(), answer = await asks(quiet);
      seen.push(`${answer.do} ${answer.record.decision} after ${Math.round(performance.now() - from)} ms`);
      await Promise.all(sent);
      await new Promise((done) => setTimeout(done, 3_000)); // the limit of new visits
    }
    console.log(`six other visits: ${seen.join("; ")}`);
    expect(seen.filter((s) => !s.startsWith("ask_for_proof challenge"))).toEqual([]);
  }, 60_000);

  it("with the biggest batches from 5 and from 15 addresses", async () => {
    const other = await new Shop(engineUrl(), { key: keys.key, address: (req: any) => req.headers["x-from"] ?? "10.9.9.9" }).start();
    const seen: string[] = [], calm: string[] = [];
    const once = async (list: string[]) => { const from = performance.now(), answer = await asks(new Visitor(other)); list.push(`${answer.do} ${answer.record.decision} after ${Math.round(performance.now() - from)} ms`); };
    for (const homes of [5, 15]) {
      const visits: [Visitor, string][] = [];
      for (let i = 0; i < 2 * homes; i++) {
        visits.push([new Visitor(other), `10.${homes}.${i >> 1}.1`]);
        await visits[i]![0].behave(batch(), { "x-from": visits[i]![1] });
      }
      for (let round = 0; round < 4; round++) {
        await new Promise((done) => setTimeout(done, 300));
        await once(calm);
        const sent = visits.map(([visit, from]) => visit.behave(big(round + 1), { "x-from": from }));
        await new Promise((done) => setTimeout(done, 60));
        await once(seen);
        await Promise.all(sent);
      }
    }
    await other.stop();
    console.log(`5 and 15 addresses: ${seen.join("; ")} | without them: ${calm.join("; ")}`);
    expect(seen.filter((s) => s.startsWith("go_on null"))).toEqual([]);
  }, 60_000);

  it("with a real code and a full queue, after a robot's mouse", async () => {
    const seen: string[] = [];
    for (let round = 0; round < 3; round++) {
      const visitor = new Visitor(shop), user = `u-stolen-${round}`, from = now();
      const lines = [from - 10_000, from - 5_000].flatMap((at) => [...Array.from({ length: 60 }, (_, i) => ({ kind: "move", x: 100 + i * 10, y: 100 + i * 10, at: at + i * 10 })),
        { kind: "click", x: 690, y: 690, at: at + 1000 }]);
      expect((await visitor.behave({ keys: [], pointer: lines })).status).toBe(204);
      const login = { action: "login", user, proof: "code" };
      const crowd = [...[1, 2].map((n) => visitor.behave(big(n))), ...Array.from({ length: 40 }, () => visitor.ask({ action: "login", user }))];
      await new Promise((done) => setTimeout(done, 60));
      const answer = await visitor.ask(login);
      seen.push(`${answer.do} ${answer.record.problem ?? answer.record.reasons}`);
      await Promise.all(crowd);
      await new Promise((done) => setTimeout(done, 1_500)); // the limit of questions a second
      expect((await visitor.ask(login)).do).toBe("stop"); // and a moment later the block
    }
    console.log(`stolen code: ${seen.join("; ")}`);
    expect(seen.filter((s) => s.startsWith("go_on"))).toEqual([]);
  }, 60_000);

  it("with a real code, after a robot's mouse, when the app's questions of this second are used up", async () => {
    const others: Visitor[] = [], seen: string[] = [];
    for (let i = 0; i < 12; i++) {
      others.push(new Visitor(shop));
      await others[i]!.ask({ action: "login", user: `u-crowd-${i}` });
      await new Promise((done) => setTimeout(done, 80)); // the limit of new sessions
    }
    for (let round = 0; round < 4; round++) {
      await new Promise((done) => setTimeout(done, 1_500));
      const visitor = new Visitor(shop), login = { action: "login", user: `u-full-${round}`, proof: "code" }, from = now();
      const lines = [from - 10_000, from - 5_000].flatMap((at) => [...Array.from({ length: 60 }, (_, i) => ({ kind: "move", x: 100 + i * 10, y: 100 + i * 10, at: at + i * 10 })),
        { kind: "click", x: 690, y: 690, at: at + 1000 }]);
      expect((await visitor.behave({ keys: [], pointer: lines })).status).toBe(204);
      await Promise.all(others.flatMap((other, i) => Array.from({ length: 9 }, () => other.ask({ action: "login", user: `u-crowd-${i}` }))));
      const answer = await visitor.ask(login);
      seen.push(`${answer.do} ${answer.record.problem ?? answer.record.reasons}`);
      await new Promise((done) => setTimeout(done, 1_500));
      expect((await visitor.ask(login)).do).toBe("stop");
    }
    console.log(`questions used up: ${seen.join("; ")}`);
    expect(seen.filter((s) => s.startsWith("go_on"))).toEqual([]);
  }, 60_000);

  it("with the biggest batches that the route takes, in three visits at once", async () => {
    const seen: string[] = [];
    for (let round = 0; round < 3; round++) {
      const visits = Array.from({ length: 3 }, () => new Visitor(shop));
      for (const visit of visits) await visit.behave(batch());
      const sent = visits.flatMap((visit) => [1, 2, 3, 4, 5].map((n) => visit.behave(big(n))));
      await new Promise((done) => setTimeout(done, 60));
      const from = performance.now(), answer = await asks(visits[0]!);
      seen.push(`${answer.do} ${answer.record.decision} after ${Math.round(performance.now() - from)} ms`);
      await Promise.all(sent);
    }
    console.log(seen.join("; "));
    expect(seen.filter((s) => s.startsWith("go_on null"))).toEqual([]); // null: no answer of Sentinel's
  }, 30_000);
});

it("a batch that comes again because its answer got lost counts once", async () => {
  const kept = new Map<string, any>();
  const other = await new Shop(engineUrl(), { key: keys.key, store: { get: async (id: string) => kept.get(id), set: async (id: string, visit: object) => void kept.set(id, structuredClone(visit)), delete: async (id: string) => void kept.delete(id) } }).start();
  const visitor = new Visitor(other);
  await visitor.behave(batch());
  const again = { ...batch(100), batch: "abcdefgh12" };
  for (let i = 0; i < 3; i++) expect((await visitor.behave(again)).status).toBe(204);
  const answer = await visitor.ask({ action: "login", user: "u-again" });
  expect(answer.record.missing).toEqual([]);
  expect([...kept.values()].map((visit) => visit.batch)).toEqual([2]); // the engine took two, not four
  await other.stop();
});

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
