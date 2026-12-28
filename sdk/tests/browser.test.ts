/** What leaves the page, in a real Firefox and a real Chromium: times and kinds of keys, never a character (US4.1, FR-013, SC-004). */
import { readFileSync } from "node:fs";
import { createServer, type Server } from "node:http";
import type { AddressInfo } from "node:net";
import type { Browser, Page } from "puppeteer-core";
import { afterAll, afterEach, beforeAll, beforeEach, describe, expect, it } from "vitest";
import { BROWSERS, open } from "./browsers.js";
import { PAGE } from "./fields.js";

/** The form of the quickstart: it stays on the page, waits for flush, and only then sends the action. */
const FORM = `<!doctype html><title>Form</title><form><input id="text"><button>go</button></form><script type="module">
  import { start } from "/sentinel/browser.js";
  const sentinel = window.sentinel = start();
  document.querySelector("form").addEventListener("submit", async (event) => { event.preventDefault(); await sentinel.flush(); await fetch("/action", { method: "POST" }); window.done = true; });
  window.ready = true;
</script>`;
const TYPED = "Az5 ?q"; // letter letter digit space punctuation letter

const site = {
  batches: [] as any[], raw: [] as string[], headers: [] as any[], status: [] as number[], delay: 0, order: [] as string[], test: 0,
  server: null as unknown as Server, url: "",
};

beforeAll(async () => {
  site.server = createServer(async (req, res) => {
    if (req.url === "/sentinel/browser.js") return void res.writeHead(200, { "content-type": "text/javascript" }).end(readFileSync(new URL("../dist/browser/index.js", import.meta.url)));
    if (req.url === "/sentinel/behaviour") {
      const { order } = site; // of the test that sent it: the answer may come when the next one runs
      let text = "";
      for await (const part of req) text += part;
      site.raw.push(text); site.headers.push(req.headers);
      if (!req.headers.referer?.endsWith(`?${site.test}`)) { site.raw.pop(); site.headers.pop(); return void res.writeHead(204).end(); } // the last keys of an earlier test's page
      const status = site.status.shift() ?? 204;
      if (status === 204) site.batches.push(JSON.parse(text));
      if (site.delay) await new Promise((done) => setTimeout(done, site.delay));
      order.push(...(status === 204 ? JSON.parse(text).keys.filter((k: any) => k.down).map(() => "key") : [String(status)]));
      return void res.writeHead(status).end();
    }
    if (req.url!.startsWith("/flushed")) { site.order.push(req.url!.split("=")[1]!); return void res.writeHead(204).end(); }
    if (req.url!.startsWith("/hangs")) return; // the form's next page never comes
    if (req.url!.startsWith("/nothing")) return void res.writeHead(204).end(); // the browser stays where it is
    if (req.url === "/action") { site.order.push("action"); return void res.writeHead(204).end(); }
    if (req.url!.startsWith("/form")) return void res.writeHead(200, { "content-type": "text/html" }).end(FORM);
    res.writeHead(200, { "content-type": "text/html" }).end(req.url!.startsWith("/fields") ? PAGE : "<!doctype html><title>Next</title>next");
  });
  await new Promise<void>((done) => site.server.listen(0, "127.0.0.1", done));
  site.url = `http://127.0.0.1:${(site.server.address() as AddressInfo).port}`;
});
afterAll(() => { site.server.closeAllConnections(); site.server.close(); });

/** For a page that may be leaving: the remote control then gives an error, or no answer at all. What the page did is checked at the server. */
const soon = (step: Promise<unknown>) => Promise.race([step.catch(() => {}), new Promise((done) => setTimeout(done, 2000))]);

describe.each(BROWSERS)("%s", (name) => {
  let browser: Browser, page: Page;
  beforeAll(async () => { browser = await open(name); });
  afterAll(async () => { await browser.close(); });
  beforeEach(async () => {
    Object.assign(site, { batches: [], raw: [], headers: [], status: [], delay: 0, order: [], test: site.test + 1 });
    page = await browser.newPage();
    await visit("/fields");
  });
  afterEach(async () => { await soon(page.close()); });

  async function visit(path: string): Promise<void> {
    await page.goto(`${site.url}${path}?${site.test}`);
    await page.waitForFunction("window.ready", { timeout: 3000 });
  }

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
    await soon(flush()); // Enter sends the form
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
      expect(Object.keys(batch).sort()).toEqual(["batch", "keys", "pointer"]);
      expect(batch.batch).toMatch(/^[a-z0-9]{8,32}$/);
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
    // Firefox's remote control never lets go of a key whose name changed with Shift, so there the A goes up first
    for (const key of name === "firefox" ? ["KeyA", "Shift"] as const : ["Shift", "KeyA"] as const) await page.keyboard.up(key);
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
      await visit("/fields");
      await focus("text");
      await page.keyboard.type("last");
      await Promise.all([page.waitForNavigation(), page.click(leave)]);
      await expect.poll(() => keys().filter((k) => k.kind === "letter" && k.down).length, { timeout: 5000 }).toBe(4);
    }
  });

  describe("a form that stays on the page", () => {
    beforeEach(async () => {
      await visit("/form");
      await focus("text");
    });
    const send = async () => { await page.keyboard.press("Enter"); await page.waitForFunction("window.done", { timeout: 3000 }); };

    it.each([0, 100, 100, 100])("the action comes after every key, and after the answer to them (%i ms)", async (delay) => {
      site.delay = delay;
      await page.keyboard.type("sixkey");
      await send();
      expect(site.order).toEqual([...Array(7).fill("key"), "action"]); // the answer brings a new visitor's cookies: before it, they would be two
    });

    it("keys that were not taken are sent again", async () => {
      site.status = [503];
      await page.keyboard.type("abc");
      await send();
      await expect.poll(() => keys().filter((k) => k.down).length, { timeout: 5000 }).toBe(4);
      await flush();
      expect(new Set(keys().filter((k) => k.down).map((k) => k.press)).size).toBe(4);
      expect(site.raw[1]).toBe(site.raw[0]);
    });

    it("what was sent when the page was hidden: flush waits for it, and it is sent again when it was not taken", async () => {
      const hide = () => page.evaluate(() => {
        Object.defineProperty(document, "visibilityState", { value: "hidden", configurable: true });
        document.dispatchEvent(new Event("visibilitychange"));
      });
      site.delay = 150;
      await page.keyboard.type("ab");
      await hide();
      await flush();
      expect(site.order).toEqual(["key", "key"]);
      site.status = [503];
      await page.keyboard.type("cd");
      await hide();
      await expect.poll(() => keys().filter((k) => k.down).length, { timeout: 8000 }).toBe(4);
    });
  });

  it("a mark around an open component counts inside of it", async () => {
    await page.evaluate(() => document.getElementById("wrapped")!.shadowRoot!.querySelector("input")!.focus());
    await page.keyboard.type("a1");
    await flush();
    expect(kinds()).toEqual([undefined, undefined]);
  });

  it("a password in an open component that is shown before its first key", async () => {
    await page.evaluate(() => {
      const field = document.getElementById("open")!.shadowRoot!.querySelector<HTMLInputElement>("[type=password]")!;
      field.type = "text";
      field.focus();
    });
    await page.keyboard.type("a1");
    await flush();
    expect(kinds()).toEqual([undefined, undefined]);
  });

  it("a closed component inside of a text that can be edited", async () => {
    await page.evaluate("window.focusInner()");
    await page.keyboard.type("a1");
    await flush();
    expect(kinds()).toEqual([undefined, undefined]);
    await focus("around");
    await page.keyboard.type("a1");
    await flush();
    expect(kinds().slice(2)).toEqual(["letter", "digit"]);
  });

  it("a field shown as dots is a secret, also after it is shown", async () => {
    await focus("dots");
    await page.keyboard.type("1");
    await page.evaluate(() => { document.getElementById("dots")!.style.setProperty("-webkit-text-security", "none"); });
    await page.keyboard.type("2");
    await flush();
    expect(kinds()).toEqual([undefined, undefined]);
  });

  it("where somebody clicks in a marked area stays in the page", async () => {
    await page.click("#pad");
    await page.click("#button");
    await flush();
    expect(site.batches.flatMap((b) => b.pointer).filter((p) => p.kind === "click")).toHaveLength(1);
  });

  it.each(["/hangs", "/nothing"])("flush ends while the page is leaving, also when it never gets away: %s", async (to) => {
    await focus("text");
    await page.keyboard.type("ab");
    site.delay = 5000;
    await page.evaluate((address) => {
      const form = document.getElementById("form") as HTMLFormElement;
      form.action = address;
      form.addEventListener("submit", () => { const from = performance.now(); (window as any).sentinel.flush().then(() => fetch(`/flushed?ms=${Math.round(performance.now() - from)}`)); });
    }, to);
    await page.keyboard.press("Enter");
    // The page tells the server, because the remote control may not answer for a page that is leaving
    await expect.poll(() => Number(site.order.find((o) => /^\d+$/.test(o))), { timeout: 3000 }).toBeLessThan(1000);
  });

  it("a marked PIN pad: no point inside of it leaves the page, by mouse or by finger", async () => {
    const pad = await page.evaluate(() => { const { left, right, top, bottom } = document.getElementById("pad")!.getBoundingClientRect(); return { left, right, top, bottom }; });
    const [x, y] = [(pad.left + pad.right) / 2, (pad.top + pad.bottom) / 2];
    await page.mouse.move(20, 200);
    await page.mouse.move(x, y, { steps: 10 });
    await page.mouse.click(x, y);
    await page.touchscreen.tap(x, y);
    await page.mouse.move(30, 210, { steps: 10 });
    await flush();
    const points = site.batches.flatMap((b) => b.pointer);
    expect(points.length).toBeGreaterThan(0); // outside of it the mouse is seen. How often depends on how fast the browser draws
    expect(points.filter((p) => p.x >= pad.left && p.x <= pad.right && p.y >= pad.top && p.y <= pad.bottom)).toEqual([]);
  });

  it("each batch has a number of its own, and the same one when it is sent again", async () => {
    site.status = [503];
    await focus("text");
    for (const letter of ["a", "b"]) { await page.keyboard.type(letter); await flush(); await flush(); }
    const numbers = site.raw.map((text) => JSON.parse(text).batch);
    expect(numbers[1]).toBe(numbers[0]);
    expect(new Set(numbers).size).toBe(numbers.length - 1);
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
