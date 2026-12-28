/** What leaves the page, in a real Firefox and a real Chromium: times and kinds of keys, never a character (US4.1, FR-013, SC-004). */
import { readFileSync } from "node:fs";
import { createServer, type Server } from "node:http";
import type { AddressInfo } from "node:net";
import type { Browser, Page } from "puppeteer-core";
import { afterAll, afterEach, beforeAll, beforeEach, describe, expect, it } from "vitest";
import { BROWSERS, open } from "./browsers.js";

const PAGE = `<!doctype html><meta charset="utf-8"><title>Fields</title><style>* { margin: 4px } #far { position: absolute; left: 500px; top: 400px }</style>
<form action="/next" id="form"><label>Name <input id="text"></label><input id="search" type="search"><input id="email" type="email"><input id="tel" type="tel"><input id="url" type="url">
<input id="number" type="number"><textarea id="area"></textarea><div id="rich" contenteditable>x</div>
<input id="password" type="password"><input id="shown" type="password"><input id="once" autocomplete="one-time-code"><input id="card" autocomplete="billing cc-number">
<input id="marked" data-sentinel-secret><button id="button" type="button">b</button><button id="send">send</button></form>
<div id="open"></div><x-closed id="closed" tabindex="0"></x-closed><a id="far" href="/next">next</a>
<script>
  document.querySelector("#open").attachShadow({ mode: "open" }).innerHTML = '<input type="password"><input type="text">';
  const root = document.querySelector("#closed").attachShadow({ mode: "closed" }); root.innerHTML = '<input type="password">';
  window.focusClosed = () => root.firstChild.focus();
</script>
<script type="module">import { start } from "/sentinel/browser.js"; window.sentinel = start(); window.again = start(); window.ready = true;</script>`;
const TYPED = "Az5 ?q"; // letter letter digit space punctuation letter

const site = {
  batches: [] as any[], raw: [] as string[], headers: [] as any[], status: [] as number[], delay: 0,
  server: null as unknown as Server, url: "",
};

beforeAll(async () => {
  site.server = createServer(async (req, res) => {
    if (req.url === "/sentinel/browser.js") return void res.writeHead(200, { "content-type": "text/javascript" }).end(readFileSync(new URL("../dist/browser/index.js", import.meta.url)));
    if (req.url === "/sentinel/behaviour") {
      let text = "";
      for await (const part of req) text += part;
      site.raw.push(text); site.headers.push(req.headers);
      const status = site.status.shift() ?? 204;
      if (status === 204) site.batches.push(JSON.parse(text));
      if (site.delay) await new Promise((done) => setTimeout(done, site.delay));
      return void res.writeHead(status).end();
    }
    res.writeHead(200, { "content-type": "text/html" }).end(req.url === "/fields" ? PAGE : "<!doctype html><title>Next</title>next");
  });
  await new Promise<void>((done) => site.server.listen(0, "127.0.0.1", done));
  site.url = `http://127.0.0.1:${(site.server.address() as AddressInfo).port}`;
});
afterAll(() => { site.server.closeAllConnections(); site.server.close(); });

describe.each(BROWSERS)("%s", (name) => {
  let browser: Browser, page: Page;
  beforeAll(async () => { browser = await open(name); });
  afterAll(async () => { await browser.close(); });
  beforeEach(async () => {
    Object.assign(site, { batches: [], raw: [], headers: [], status: [], delay: 0 });
    page = await browser.newPage();
    await page.goto(site.url + "/fields");
    await page.waitForFunction("window.ready", { timeout: 3000 });
  });
  afterEach(async () => { await page.close(); });

  const flush = () => page.evaluate("window.sentinel.flush()");
  const keys = () => site.batches.flatMap((b) => b.keys);
  const kinds = () => keys().filter((k) => k.down).map((k) => k.kind);
  const focus = (id: string) => page.evaluate((i) => document.getElementById(i)!.focus(), id);

  it.each(["text", "search", "email", "tel", "url", "area", "rich"])("field %s: the kind of each key and its times, nothing else", async (id) => {
    await focus(id);
    await page.keyboard.type(TYPED);
    await page.keyboard.press("Backspace");
    await flush();
    expect(kinds()).toEqual(expect.arrayContaining(["letter", "digit", "space", "punctuation", "delete"]));
    onlyTimesAndKinds();
  });

  it.each(["password", "once", "card", "marked"])("secret field %s: not even the kind", async (id) => {
    await focus(id);
    await page.keyboard.type(TYPED);
    await page.keyboard.press("Backspace");
    await page.keyboard.press("Enter");
    await flush().catch(() => {}); // Enter sends the form
    await expect.poll(() => keys().filter((k) => k.down).length).toBeGreaterThanOrEqual(7);
    expect(new Set(kinds())).toEqual(new Set([undefined]));
    onlyTimesAndKinds();
  });

  it("a password that is shown stays a secret", async () => {
    await page.evaluate(() => { (document.getElementById("shown") as HTMLInputElement).type = "text"; });
    await focus("shown");
    await page.keyboard.type(TYPED);
    await flush();
    expect(new Set(kinds())).toEqual(new Set([undefined]));
  });

  it("fields inside of components, open and closed", async () => {
    await page.evaluate(() => (document.getElementById("open")!.shadowRoot!.querySelector("[type=password]") as HTMLElement).focus());
    await page.keyboard.type("ab");
    await page.evaluate("window.focusClosed()");
    await page.keyboard.type("ab");
    await flush();
    expect(kinds()).toEqual([undefined, undefined, undefined, undefined]);
    await page.evaluate(() => (document.getElementById("open")!.shadowRoot!.querySelector("[type=text]") as HTMLElement).focus());
    await page.keyboard.type("ab");
    await flush();
    expect(kinds().slice(4)).toEqual(["letter", "letter"]);
  });

  it("two different words of the same form look the same", async () => {
    const shapes: string[] = [];
    for (const word of ["aaaa 1111!", "qzmw 7302?"]) {
      site.batches = [];
      await focus("text");
      await page.keyboard.type(word);
      await flush();
      const first = Math.min(...keys().map((k) => k.press));
      shapes.push(JSON.stringify(keys().filter((k) => k.down).map((k) => [k.press - first, k.kind, Object.keys(k).sort()])));
    }
    expect(shapes[0]).toBe(shapes[1]);
  });

  /** Every value that left the page is one of these. A character would have nowhere to be. */
  function onlyTimesAndKinds(): void {
    expect(site.raw.length).toBeGreaterThan(0);
    for (const text of site.raw) {
      const batch = JSON.parse(text);
      expect(Object.keys(batch).sort()).toEqual(["keys", "pointer"]);
      for (const { press, down, up, kind, ...more } of batch.keys) {
        expect(more).toEqual({});
        expect(Number.isSafeInteger(press) && press > 0).toBe(true);
        for (const time of [down, up]) expect(time === undefined || Number.isFinite(time)).toBe(true);
        expect([undefined, "letter", "digit", "space", "punctuation", "delete", "enter", "other"]).toContain(kind);
      }
      for (const { kind, x, y, at, ...more } of batch.pointer) {
        expect(more).toEqual({});
        expect(["move", "click"]).toContain(kind);
        expect([x, y].every(Number.isInteger) && Number.isFinite(at)).toBe(true);
      }
    }
  }

  it("a press keeps its number when it ends in a later batch, and a held key is one press", async () => {
    await focus("text");
    await page.keyboard.down("a");
    await page.keyboard.down("a");
    await page.keyboard.down("a");
    await flush();
    await page.keyboard.up("a");
    await flush();
    const [down, up] = keys();
    expect(keys()).toHaveLength(2);
    expect(up).toMatchObject({ press: down.press, kind: "letter" });
    expect(up.up).toBeGreaterThan(down.down);
  });

  it("a capital is one press, also when Shift goes up first", async () => {
    await focus("text");
    await page.keyboard.down("Shift");
    await page.keyboard.down("KeyA");
    await page.keyboard.up("Shift");
    await page.keyboard.up("KeyA");
    await flush();
    expect(keys().map((k) => [k.kind, "up" in k])).toEqual([["other", true], ["letter", true]]);
  });

  it("the mouse: moves and clicks where they happen, and no click that a key or a script made", async () => {
    await page.mouse.move(20, 200);
    await page.mouse.move(300, 220, { steps: 15 });
    await page.mouse.click(310, 225);
    await focus("button");
    await page.keyboard.press("Enter");
    await page.keyboard.press("Space");
    await page.evaluate(() => { document.getElementById("button")!.click(); document.body.dispatchEvent(new MouseEvent("mousemove", { clientX: 9, clientY: 9, bubbles: true })); });
    await flush();
    const pointer = site.batches.flatMap((b) => b.pointer);
    expect(pointer.filter((p) => p.kind === "click").map((p) => [p.x, p.y])).toEqual([[310, 225]]);
    expect(pointer.some((p) => p.kind === "move")).toBe(true);
    expect(pointer.some((p) => p.x === 9 && p.y === 9)).toBe(false);
    const times = pointer.map((p) => p.at);
    expect([...times].sort((a, b) => a - b)).toEqual(times);
  });

  it("at most 60 moves a second", async () => {
    const from = Date.now();
    for (let i = 0; Date.now() - from < 1500; i++) await page.mouse.move(100 + (i % 300), 200);
    const seconds = (Date.now() - from) / 1000;
    await flush();
    const moves = site.batches.flatMap((b) => b.pointer).length;
    expect(moves).toBeGreaterThan(5);
    expect(moves).toBeLessThanOrEqual(60 * seconds + 2);
  });

  it("sends by itself about once a second, and nothing when nothing happens", async () => {
    await new Promise((done) => setTimeout(done, 1500));
    expect(site.raw).toEqual([]);
    await focus("text");
    for (let i = 0; i < 26; i++) { await page.keyboard.type("a"); await new Promise((done) => setTimeout(done, 100)); }
    await expect.poll(() => keys().filter((k) => k.down).length, { timeout: 3000 }).toBe(26);
    expect(site.batches.length).toBeGreaterThanOrEqual(2);
    expect(site.batches.length).toBeLessThanOrEqual(6);
    expect(site.headers[0]["content-type"]).toBe("application/json");
  });

  it("the same batch is sent again until it is taken, and nothing is lost or sent twice", async () => {
    site.status = [503, 429];
    await focus("text");
    await page.keyboard.type("abc");
    await expect.poll(() => site.batches.length, { timeout: 15_000 }).toBeGreaterThan(0);
    expect(site.raw[1]).toBe(site.raw[0]);
    expect(site.raw[2]).toBe(site.raw[0]);
    await flush();
    const downs = keys().filter((k) => k.down).map((k) => k.press);
    expect([downs.length, new Set(downs).size]).toEqual([3, 3]);
  });

  it("a batch that is refused for good is not sent again", async () => {
    site.status = [400];
    await focus("text");
    await page.keyboard.type("a");
    await flush();
    await page.keyboard.type("b");
    await flush();
    expect(keys().filter((k) => k.down)).toHaveLength(1);
  });

  it("flush never stops the page: slow, or refused", async () => {
    await focus("text");
    await page.keyboard.type("a");
    site.delay = 5000;
    const took = await page.evaluate(async () => { const from = performance.now(); await (window as any).sentinel.flush(); return performance.now() - from; });
    expect(took).toBeLessThan(1000);
  });

  it("the last keys arrive when the page is left by a link or a form", async () => {
    for (const leave of ["#far", "#send"]) {
      site.batches = [];
      await page.goto(site.url + "/fields");
      await page.waitForFunction("window.ready", { timeout: 3000 });
      await focus("text");
      await page.keyboard.type("last");
      await Promise.all([page.waitForNavigation(), page.click(leave)]);
      await expect.poll(() => keys().filter((k) => k.kind === "letter" && k.down).length, { timeout: 5000 }).toBe(4);
    }
  });

  it("started twice it collects once; stopped, it collects nothing", async () => {
    expect(await page.evaluate("window.sentinel === window.again")).toBe(true);
    await page.evaluate("window.sentinel.stop()");
    await focus("text");
    await page.keyboard.type("abc");
    await flush();
    expect(site.raw).toEqual([]);
  });
});
