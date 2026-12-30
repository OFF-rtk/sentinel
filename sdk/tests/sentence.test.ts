/** A sentence to type instead of a code: the box in a real Firefox and Chromium, and the way through the app's server (issue 57, US6, D-042). */
import type { Browser, Page } from "puppeteer-core";
import { afterAll, afterEach, beforeAll, beforeEach, describe, expect, it } from "vitest";
import { BROWSERS, open } from "./browsers.js";
import { SETTINGS, Shop, Visitor } from "./shop.js";
import { StandIn, decision, json, later, refuse, silence } from "./standin.js";

const SENTENCE = "a small boat waits";
const TYPED = [...SENTENCE].map((character, i) => ({ character, at: 1000 + i * 100 }));
const PAGE = `<!doctype html><meta charset="utf-8"><title>Sentence</title><input id="other"><form id="form" action="/next"><div id="place"></div></form>
<script type="module">
  import { start, typeSentence } from "/sentinel/browser.js";
  window.sentinel = start();
  window.show = (text) => { window.result = undefined; typeSentence(document.querySelector("#place"), text).then((r) => { window.result = r; }); };
  window.ready = true;
</script>`;

let sentinel: StandIn, shop: Shop, visitor: Visitor;
beforeEach(async () => {
  sentinel = await new StandIn().start();
  sentinel.replies.sentence = json(200, { passed: true, tries_left: 4 });
  shop = await new Shop(sentinel.url).start();
  visitor = new Visitor(shop);
});
afterEach(async () => { await shop.stop(); await sentinel.stop(); });

describe("the app's server", () => {
  const type = (body: unknown = { typed: TYPED }, headers: Record<string, string> = {}) =>
    visitor.request("/sentinel/sentence", { method: "POST", headers: { "content-type": "application/json", ...headers }, body: JSON.stringify(body) });
  const challenge = () => { sentinel.replies.decisions = decision("challenge", { sentence: SENTENCE }); return visitor.ask({ action: "change language" }); };

  it("tells the app the sentence, beside its own proofs", async () => {
    expect(await challenge()).toMatchObject({ do: "ask_for_proof", proofs: ["code", "passkey"], sentence: SENTENCE });
  });

  it.each(["allow", "challenge", "block"])("an answer without one: %s", async (what) => {
    sentinel.replies.decisions = decision(what);
    expect((await visitor.ask({})).sentence).toBeNull();
  });

  it("no answer from Sentinel: no sentence, only the action's rule", async () => {
    await challenge();
    sentinel.replies.decisions = silence;
    expect(await visitor.ask({ action: "change language" })).toMatchObject({ do: "go_on", sentence: null });
  });

  it("passes on what was typed, with the session and the user from its own memory", async () => {
    await challenge();
    const reply = await type({ typed: TYPED.map((t) => ({ ...t, more: "x" })), user: "somebody else", session: "ses_x" });
    expect([reply.status, await reply.json()]).toEqual([200, { passed: true, tries_left: 4 }]);
    expect(sentinel.got.at(-1)).toMatchObject({ address: "/v1/sessions/ses_1/sentence", body: { user: "u-1", typed: TYPED, attempt: expect.stringMatching(/^[\w-]{36}$/) } });
    expect(Object.keys(sentinel.got.at(-1)!.body).sort()).toEqual(["attempt", "typed", "user"]);
  });

  it("a refusal: no try is left, and the page doesn't learn why", async () => {
    await challenge();
    for (const word of ["no_sentence", "blocked", "other_user", "bad_value"]) {
      sentinel.replies.sentence = refuse(409, word);
      const reply = await type();
      expect([reply.status, await reply.text()]).toEqual([200, '{"passed":false,"tries_left":0}']);
    }
  });

  it("no answer: 503, and the page can send it again", async () => {
    await challenge();
    sentinel.replies.sentence = silence;
    const from = performance.now();
    expect((await type()).status).toBe(503);
    expect(performance.now() - from).toBeLessThan(1000);
  });

  it("an answer that got lost: the same try once more, with the same number", async () => {
    await challenge();
    sentinel.replies.sentence = [silence, json(200, { passed: false, tries_left: 4 })];
    expect(await (await type()).json()).toEqual({ passed: false, tries_left: 4 });
    const tries = sentinel.to("sentence").map((b) => b.attempt);
    expect(tries).toHaveLength(2);
    expect(new Set(tries).size).toBe(1);
    sentinel.replies.sentence = json(200, { passed: false, tries_left: 3 });
    await type();
    expect(sentinel.to("sentence").at(-1).attempt).not.toBe(tries[0]);
  });

  it("a block that it hears of here counts, also when Sentinel is away right after", async () => {
    await challenge();
    sentinel.replies.sentence = refuse(409, "blocked");
    await type();
    sentinel.replies.decisions = silence;
    expect((await visitor.ask({ action: "change language" })).do).toBe("stop");
  });

  it("time behind the visitor's own tries is no outage", async () => {
    await challenge();
    sentinel.replies.sentence = later(195, json(200, { passed: false, tries_left: 4 }));
    const sent = Array.from({ length: 5 }, () => type());
    await new Promise((done) => setTimeout(done, 50));
    expect((await visitor.ask({ action: "change language" })).do).toBe("hold");
    await Promise.all(sent);
  });

  it("tries have the same share as batches, and give it back however they end", async () => {
    await challenge();
    const visitors = Array.from({ length: 6 }, () => new Visitor(shop)); // of one address: each visit alone has room for five
    for (const one of visitors) await one.ask({ action: "change language" });
    sentinel.replies.sentence = silence;
    const send = (one: Visitor) => one.request("/sentinel/sentence", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ typed: TYPED }) });
    const all = await Promise.all(visitors.flatMap((one) => Array.from({ length: 5 }, () => send(one))));
    expect(all.filter((r) => r.status === 429).length).toBeGreaterThanOrEqual(15);
    sentinel.replies.sentence = json(200, { passed: true, tries_left: 4 });
    for (let i = 0; i < 20; i++) expect((await type()).status).toBe(200);
  }, 20_000);

  it("an answer that can't be read is never a yes", async () => {
    await challenge();
    for (const body of [{ passed: "true", tries_left: 1 }, {}, null, "yes"]) {
      sentinel.replies.sentence = json(200, body);
      expect((await type()).status).toBe(503);
    }
  });

  it("without a session nothing is asked", async () => {
    expect(await (await type()).json()).toEqual({ passed: false, tries_left: 0 });
    expect(sentinel.got).toEqual([]);
  });

  it("refuses another website, another kind of body and too much of it", async () => {
    await challenge();
    const before = sentinel.got.length;
    expect((await type(undefined, { "sec-fetch-site": "cross-site" })).status).toBe(403);
    expect((await type(undefined, { "content-type": "text/plain" })).status).toBe(415);
    expect((await type({ typed: "x" })).status).toBe(400);
    expect((await type({ typed: Array(201).fill(TYPED[0]) })).status).toBe(400);
    for (const one of [{ character: "ab", at: 1 }, { character: "a", at: "1" }, { character: { a: [[]] }, at: 1 }, { at: 1 }, null, "a"]) expect((await type({ typed: [one] })).status).toBe(400);
    expect(sentinel.got.length).toBe(before);
  });

  it("no character is in a problem that it tells", async () => {
    await challenge();
    for (const reply of [silence, refuse(422, "bad_value"), json(500, { error: { word: SENTENCE } })]) {
      sentinel.replies.sentence = reply;
      await type({ typed: [{ character: "\u2603", at: 1 }] });
    }
    expect(shop.problems.length).toBeGreaterThan(0);
    expect(shop.problems.join()).not.toMatch(/\u2603|small boat/);
  });

  it("a wrong setting is noticed at the start", () => {
    const wrong = { actions: { ...SETTINGS.actions, "change language": { ...SETTINGS.actions["change language"], sentence: "yes" } } };
    expect(() => new Shop(sentinel.url, { settings: wrong })).toThrow(/change language.*sentence/);
  });
});

describe.each(BROWSERS)("the box in %s", (name) => {
  let browser: Browser, page: Page;
  beforeAll(async () => { browser = await open(name); });
  afterAll(async () => { await browser.close(); });
  beforeEach(async () => {
    sentinel.replies.decisions = decision("challenge", { sentence: SENTENCE });
    shop.handler = async (s, req, res) => {
      if (req.url === "/ask") return s.ask(req, res, { action: "change language", user: "u-1", role: "customer" });
      res.setHeader("content-type", "text/html");
      res.end(PAGE);
      return null;
    };
    page = await browser.newPage();
    await page.goto(shop.url + "/page");
    await page.waitForFunction("window.ready", { timeout: 5000 });
    await page.evaluate(async () => { await fetch("/ask"); });
    await page.evaluate((text) => (window as any).show(text), SENTENCE);
  });
  afterEach(async () => { await page.close(); });

  const field = "#place input";
  const done = () => page.click("#place button");
  const result = () => page.waitForFunction("window.result !== undefined", { timeout: 5000 }).then(() => page.evaluate("window.result"));
  const sent = () => sentinel.to("sentence");
  const says = (text: string) => page.waitForFunction((t) => document.querySelector("#place [role=status]")!.textContent!.includes(t), { timeout: 5000 }, text);
  const text = (typed: any[]) => typed.map((t) => t.character ?? "_").join("");

  it("shows the sentence, and typing it whole passes", async () => {
    expect(await page.$eval("#place", (e) => e.textContent)).toContain(SENTENCE);
    await page.type(field, SENTENCE, { delay: 5 });
    await done();
    expect(await result()).toBe(true);
    expect(text(sent()[0].typed)).toBe(SENTENCE);
    expect(sent()[0].typed.every((t: any) => Object.keys(t).sort().join() === "at,character" && typeof t.at === "number")).toBe(true);
    expect(await page.$eval("#place", (e) => e.childNodes.length)).toBe(0); // the box is gone
  });

  it("a wrong character leaves the page only as wrong", async () => {
    await page.type(field, "a smXll qoat");
    await done();
    await expect.poll(() => sent().length).toBe(1);
    expect(text(sent()[0].typed)).toBe("a sm_ll _oat");
    expect(JSON.stringify(sentinel.got)).not.toMatch(/"[Xq]"/);
  });

  it("a mistake can be corrected, at the end and in the middle", async () => {
    await page.type(field, "a smallX");
    await page.keyboard.press("Backspace");
    await page.type(field, " bat waits");
    for (let i = 0; i < 8; i++) await page.keyboard.press("ArrowLeft");
    await page.keyboard.type("o");
    await done();
    expect(await result()).toBe(true);
    expect(text(sent()[0].typed)).toBe(SENTENCE);
  });

  it("Enter sends it, and not the form around it", async () => {
    await page.type(field, SENTENCE);
    await page.keyboard.press("Enter");
    expect(await result()).toBe(true);
    expect(page.url()).toContain("/page");
  });

  it("pasted text is not typed", async () => {
    sentinel.replies.sentence = json(200, { passed: false, tries_left: 3 });
    await page.evaluate((s) => { const o = document.querySelector<HTMLInputElement>("#other")!; o.value = s; o.focus(); o.select(); }, SENTENCE);
    const control = async (key: "c" | "v") => { await page.keyboard.down("Control"); await page.keyboard.press(key); await page.keyboard.up("Control"); };
    await control("c");
    await page.focus(field);
    await control("v");
    await says("type");
    expect(await page.$eval(field, (e) => (e as HTMLInputElement).value)).toBe("");
    // The same without the clipboard: many characters at once, however they got in
    await page.evaluate((s) => document.execCommand("insertText", false, s), SENTENCE);
    await done();
    await expect.poll(() => sent().length).toBe(1);
    expect(sent()[0].typed.filter((t: any) => t.character !== null)).toEqual([]);
  });

  it("text that a script puts in is not typed", async () => {
    sentinel.replies.sentence = json(200, { passed: false, tries_left: 3 });
    await page.evaluate((s) => {
      const f = document.querySelector<HTMLInputElement>("#place input")!;
      for (let i = 1; i <= s.length; i++) { f.value = s.slice(0, i); f.dispatchEvent(new InputEvent("input", { bubbles: true, data: s[i - 1]!, inputType: "insertText" })); }
    }, SENTENCE);
    await done();
    await expect.poll(() => sent().length).toBe(1);
    expect(sent()[0].typed.filter((t: any) => t.character !== null)).toEqual([]);
  });

  it("not right yet: it says so, and they go on", async () => {
    sentinel.replies.sentence = [json(200, { passed: false, tries_left: 4 }), json(200, { passed: true, tries_left: 3 })];
    await page.type(field, "a small boat wait");
    await done();
    await says("not the whole sentence");
    await page.type(field, "s");
    await done();
    expect(await result()).toBe(true);
  });

  it("no try left, or somebody who can't type it: the app's own proof", async () => {
    sentinel.replies.sentence = json(200, { passed: false, tries_left: 0 });
    await page.type(field, "x");
    await done();
    expect(await result()).toBe(false);
    await page.evaluate((s) => (window as any).show(s), SENTENCE);
    await page.click("#place button:last-of-type");
    expect(await result()).toBe(false);
    expect(await page.$eval("#place", (e) => e.childNodes.length)).toBe(0);
  });

  it("no answer: it says so, and what was typed stays", async () => {
    sentinel.replies.sentence = [refuse(503, "not_kept"), refuse(503, "not_kept"), json(200, { passed: true, tries_left: 4 })];
    await page.type(field, SENTENCE);
    await done();
    await says("again");
    await done();
    expect(await result()).toBe(true);
  });

  it("nothing typed in the box is behaviour: it could be learned", async () => {
    await page.type(field, SENTENCE);
    await page.evaluate("window.sentinel.flush()");
    expect(sentinel.to("behaviour").flatMap((b) => b.keys)).toEqual([]);
    await page.type("#other", "ab");
    await page.evaluate("window.sentinel.flush()");
    expect(sentinel.to("behaviour").flatMap((b) => b.keys).filter((k: any) => k.down)).toHaveLength(2);
  });

  const focused = () => page.evaluate(() => (document.activeElement as HTMLElement).outerHTML.slice(0, 30));

  it.each(["wrong", "no answer"])("the keyboard stays in the box after Done: %s", async (what) => {
    sentinel.replies.sentence = what === "wrong" ? json(200, { passed: false, tries_left: 4 }) : refuse(503, "not_kept");
    await page.type(field, "a sm");
    await page.keyboard.press("Tab");
    await page.keyboard.press("Enter");
    await says(what === "wrong" ? "not the whole sentence" : "again");
    expect(await focused()).toContain("<input type=\"text\"");
    await page.keyboard.type("all");
    expect(await page.$eval(field, (e) => (e as HTMLInputElement).value)).toBe("a small");
  });

  it("when the box goes, the keyboard is where it was before", async () => {
    for (const way of ["can't", "passed"]) {
      await page.evaluate((s) => { document.querySelector<HTMLElement>("#other")!.focus(); (window as any).show(s); }, SENTENCE);
      if (way === "passed") await page.type(field, SENTENCE);
      await page.click(way === "passed" ? "#place button" : "#place button:last-of-type");
      expect(await result()).toBe(way === "passed");
      expect(await focused()).toContain('id="other"');
    }
  });

  describe("somebody who has moved on to another field", () => {
    const at = (id: string) => page.$eval(id, (e) => (e as HTMLInputElement).value);
    const wrong = json(200, { passed: false, tries_left: 4 });
    beforeEach(async () => {
      await page.evaluate(() => { document.body.insertAdjacentHTML("beforeend", '<input id="secret" type="password"><button id="ask" type="button">Change</button>'); });
    });

    it.each([["wrong", wrong], ["no answer", refuse(503, "not_kept")], ["no try left", json(200, { passed: false, tries_left: 0 })], ["passed", json(200, { passed: true, tries_left: 4 })]])(
      "keeps the keyboard when the answer comes late: %s", async (what, reply) => {
        sentinel.replies.sentence = what === "no answer" ? [later(300, reply), later(300, reply)] : later(400, reply);
        await page.type(field, "x");
        await page.keyboard.press("Enter");
        await page.focus("#secret");
        await page.keyboard.type("hunter2", { delay: 150 });
        expect(await at("#secret")).toBe("hunter2");
        if (await page.$(field)) expect(await at(field)).toBe("x");
        else expect(await result()).toBe(what === "passed");
      });

    it("keeps it also when the box opens late", async () => {
      for (const where of ["#secret", "#open", "#frame"]) {
        await page.evaluate((s) => {
          document.querySelector("#place")!.replaceChildren();
          if (!document.querySelector("#open")) {
            document.body.insertAdjacentHTML("beforeend", '<div id="open"></div><iframe id="frame" srcdoc="<input>"></iframe>');
            document.querySelector("#open")!.attachShadow({ mode: "open" }).innerHTML = "<input type=password>";
          }
          setTimeout(() => (window as any).show(s), 300);
        }, SENTENCE);
        await page.evaluate((w) => { const e = document.querySelector<HTMLElement>(w)!; (e.shadowRoot?.querySelector("input") ?? e).focus(); }, where);
        await page.waitForSelector(field);
        expect(await page.evaluate(() => "#" + document.activeElement!.id)).toBe(where);
      }
    });

    it("the box takes it from the button that asked", async () => {
      await page.evaluate((s) => { document.querySelector<HTMLElement>("#ask")!.focus(); (window as any).show(s); }, SENTENCE);
      expect(await focused()).toContain('<input type="text"');
    });

    it("and stays on \"I can't type this\" for somebody who is there", async () => {
      sentinel.replies.sentence = later(200, wrong);
      await page.type(field, "x");
      await page.keyboard.press("Enter");
      await page.keyboard.press("Tab");
      await page.keyboard.press("Tab");
      await says("not the whole sentence");
      expect(await page.evaluate(() => document.activeElement!.textContent)).toBe("I can't type this");
    });

    it.each(["can't", "passed"])("Enter held down presses nothing after the box is gone: %s", async (way) => {
      await page.evaluate((s) => {
        const ask = document.querySelector<HTMLElement>("#ask")!;
        (window as any).clicks = 0;
        ask.addEventListener("click", () => { (window as any).clicks++; });
        ask.focus();
        (window as any).show(s);
      }, SENTENCE);
      await page.type(field, "x");
      if (way === "can't") await page.focus("#place button:last-of-type");
      await page.keyboard.down("Enter");
      await page.waitForFunction("!document.querySelector('#place input')", { timeout: 5000 });
      for (let i = 0; i < 3; i++) await page.keyboard.down("Enter"); // the keyboard repeats it
      expect(await page.evaluate("window.result")).toBeUndefined(); // the app goes on when the key is up, else the repeats land in its own form
      await page.keyboard.up("Enter");
      expect(await result()).toBe(way === "passed");
      expect(await page.evaluate("window.clicks")).toBe(0);
      expect(await focused()).toContain('id="ask"');
    });
  });

  describe("a key whose end never comes", () => {
    const cannot = () => page.evaluate(() => document.querySelector<HTMLElement>("#place button:last-of-type")!.click());

    it("holds nobody up for more than 2 seconds", async () => {
      await page.focus(field);
      await page.keyboard.down("x");
      const from = performance.now();
      await cannot();
      expect(await result()).toBe(false);
      expect(performance.now() - from).toBeGreaterThan(1500);
      expect(performance.now() - from).toBeLessThan(3000);
      await page.keyboard.up("x");
    });

    it("events that a script makes count neither as down nor as up", async () => {
      const made = (type: string) => page.evaluate((t) => document.querySelector("#place input")!.dispatchEvent(new KeyboardEvent(t, { key: "x", code: "KeyX", bubbles: true })), type);
      await made("keydown");
      const from = performance.now();
      await cannot();
      expect(await result()).toBe(false);
      expect(performance.now() - from).toBeLessThan(1000);
      await page.evaluate((s) => (window as any).show(s), SENTENCE);
      await page.focus(field);
      await page.keyboard.down("x");
      await made("keyup");
      await cannot();
      await new Promise((done) => setTimeout(done, 300));
      expect(await page.evaluate("window.result")).toBeUndefined();
      await page.keyboard.up("x");
      expect(await result()).toBe(false);
    });
  });

  it("the box takes the keyboard from something that is a button by its role", async () => {
    await page.evaluate((s) => {
      document.body.insertAdjacentHTML("beforeend", '<div id="role" role="button" tabindex="0">Change</div>');
      document.querySelector<HTMLElement>("#role")!.focus();
      (window as any).show(s);
    }, SENTENCE);
    expect(await page.evaluate(() => document.activeElement!.closest("#place") !== null)).toBe(true);
  });

  it("a key that goes down outside and up in the box is one whole press, and holding Enter sends nothing", async () => {
    await page.evaluate((s) => {
      document.querySelector("#place")!.replaceChildren();
      const other = document.querySelector<HTMLElement>("#other")!;
      other.focus();
      other.addEventListener("keydown", () => setTimeout(() => (window as any).show(s), 20), { once: true });
    }, SENTENCE);
    await page.keyboard.down("Enter");
    await page.waitForSelector(field);
    await page.keyboard.down("Enter"); // the keyboard repeats it
    await page.keyboard.up("Enter");
    await page.type(field, "ab");
    await page.evaluate("window.sentinel.flush()");
    const keys = sentinel.to("behaviour").flatMap((b) => b.keys);
    const press = Object.assign({}, ...keys);
    expect(new Set(keys.map((k: any) => k.press)).size).toBe(1);
    expect(press.up).toBeGreaterThan(press.down);
    expect(sent()).toEqual([]);
  });

  it("a key whose end went to another window isn't ended by the same key in the box", async () => {
    await page.evaluate(() => { const frame = document.createElement("iframe"); frame.srcdoc = "<input>"; document.body.append(frame); return new Promise((done) => { frame.onload = done; }); });
    await page.focus("#other");
    await page.keyboard.down("a");
    await page.evaluate(() => { const frame = document.querySelector("iframe")!; frame.focus(); frame.contentDocument!.querySelector("input")!.focus(); });
    await page.keyboard.up("a");
    await page.type(field, "a");
    await page.evaluate("window.sentinel.flush()");
    const keys = sentinel.to("behaviour").flatMap((b) => b.keys);
    expect(keys.filter((k: any) => k.down)).toHaveLength(1);
    expect(keys.filter((k: any) => k.up)).toEqual([]);
  });

  it("has a name for each part, for people who don't see it", async () => {
    const box = await page.$eval("#place", (e) => ({
      label: (e.querySelector("input") as HTMLInputElement).labels![0]!.textContent, buttons: [...e.querySelectorAll("button")].map((b) => [b.type, b.textContent]),
      fill: ["autocomplete", "autocapitalize", "autocorrect", "spellcheck"].map((a) => e.querySelector("input")!.getAttribute(a)),
      focused: document.activeElement === e.querySelector("input"), language: e.querySelector("input")!.closest("[lang]")?.getAttribute("lang"),
    }));
    expect(box.label).toContain(SENTENCE);
    expect(box.buttons.map(([type]) => type)).toEqual(["button", "button"]);
    expect(box.buttons.every(([, label]) => label)).toBe(true);
    expect(box.fill).toEqual(["off", "none", "off", "false"]);
    expect(box.focused).toBe(true);
    expect(box.language).toBe("en");
  });
});
