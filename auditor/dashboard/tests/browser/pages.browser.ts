/**
 * No page of the dashboard asks another website for anything, and the browser would refuse it (issue 67, P-127).
 * Opens every page of the built dashboard in Firefox and Chromium and lists what the page asks for.
 */
import { spawn, type ChildProcess } from "node:child_process";
import { cpSync, readdirSync } from "node:fs";
import { createServer, type AddressInfo } from "node:net";
import path from "node:path";
import { chromium, firefox, type Browser, type BrowserContext, type Page } from "playwright";
import { afterAll, beforeAll, describe, expect, test, vi } from "vitest";
import { REAL_KEY, startEngine, TEST_KEY } from "../engine";
import { addPayload, addReview, analyst, assign, login, owner } from "../helpers";

const DASHBOARD = path.resolve(import.meta.dirname, "../..");
const BUILD = path.join(DASHBOARD, ".next/standalone");
const ADMIN = "admin.browser@example.com", SARA = "sara.browser@example.com", NONE = "none.browser@example.com";
const SECRET = "browserabcdefghijklmnopqrstuvwxyz0123456789";

/**
 * Every page, who opens it, and what stands on it when it works. A new page needs a line here, or the first test fails.
 * `file` is the page's folder in app/, without the "(analyst)" that is not part of an address.
 */
const PAGES: { file: string; address: string; as: "nobody" | "admin" | "sara" | "none"; shows: string }[] = [
  { file: "/login", address: "/login", as: "nobody", shows: "INITIATE VERIFICATION" },
  { file: "/invitation", address: `/invitation#${SECRET}`, as: "nobody", shows: "This link doesn't work" },
  { file: "/welcome", address: "/welcome", as: "nobody", shows: "Same password, different hands" },
  { file: "/welcome", address: "/welcome", as: "admin", shows: "Same password, different hands" },
  { file: "/connect", address: "/connect", as: "nobody", shows: "Try it here" },
  { file: "/connect", address: "/connect", as: "admin", shows: "Try it here" },
  { file: "/connect/[doc]", address: "/connect/contract", as: "nobody", shows: "A login, from start to end" },
  { file: "/connect/[doc]", address: "/connect/errors", as: "nobody", shows: "unknown_action" },
  { file: "/connect/[doc]", address: "/connect/settings", as: "nobody", shows: "How strict" },
  { file: "/connect/[doc]", address: "/connect/nothing", as: "nobody", shows: "could not be found" },
  { file: "/", address: "/", as: "admin", shows: "maker_of_evt_browser" },
  { file: "/", address: "/", as: "none", shows: "No app is assigned to you" },
  { file: "/investigate/[id]", address: "/investigate/evt_browser", as: "sara", shows: "a made-up step" },
  { file: "/apps", address: "/apps", as: "admin", shows: "browser-shop" },
  { file: "/apps", address: "/apps", as: "sara", shows: "Only an administrator" },
  { file: "/apps/[app]", address: "/apps/browser-shop", as: "admin", shows: "browser-shop" },
  { file: "/people", address: "/people", as: "admin", shows: SARA },
  { file: "(no such page)", address: "/no/such/page", as: "admin", shows: "could not be found" },
];

let server: ChildProcess, site = "", engine: Awaited<ReturnType<typeof startEngine>>;
const passwords: Record<string, string> = {};

const freePort = () => new Promise<number>((done) => {
  const probe = createServer().listen(0, "127.0.0.1", () => {
    const { port } = probe.address() as AddressInfo;
    probe.close(() => done(port));
  });
});

const addCase = async (event: string) => {
  await addPayload(event, {
    actor: { user_id: `maker_of_${event}` }, action_context: { action_type: "withdraw" }, sentinel_analysis: { decision: "BLOCK", risk_score: 1 },
    network_context: { ip_address: "203.0.113.7", geo_location: { city: "London", country: "GB", lat: 51.5, lng: -0.1 } },
  }, new Date().toISOString());
  await owner.query("UPDATE engine.audit_logs SET app = 'browser-shop' WHERE event_id = $1", [event]);
};

beforeAll(async () => {
  // As the Dockerfile does it
  cpSync(path.join(DASHBOARD, ".next/static"), path.join(BUILD, ".next/static"), { recursive: true });
  cpSync(path.join(DASHBOARD, "public"), path.join(BUILD, "public"), { recursive: true });

  await owner.query("INSERT INTO engine.apps (app) VALUES ('browser-shop') ON CONFLICT DO NOTHING");
  for (const [email, role] of [[ADMIN, "admin"], [SARA, "analyst"], [NONE, "analyst"]]) passwords[email] = await analyst(email, role);
  await assign(SARA, "browser-shop");
  await addCase("evt_browser");
  await addReview("evt_browser", "WAITS_FOR_PERSON", null, "BLOCK", "browser-shop");
  await owner.query("INSERT INTO auditor.agent_traces (app, event_id, agent_role, status, output) VALUES ('browser-shop', 'evt_browser', 'JUDGE', 'COMPLETED', $1)", [{ msg: "a made-up step" }]);

  engine = await startEngine();
  const port = await freePort();
  site = `http://127.0.0.1:${port}`;
  server = spawn(process.execPath, ["server.js"], {
    cwd: BUILD, stdio: "ignore",
    env: { ...process.env, NODE_ENV: "production", HOSTNAME: "127.0.0.1", PORT: String(port), BETTER_AUTH_URL: site, SENTINEL_ENGINE_URL: engine.url },
  });
  await vi.waitFor(async () => expect((await fetch(`${site}/login`)).status).toBe(200), { timeout: 30_000, interval: 200 });
});
afterAll(async () => {
  server?.kill();
  await engine?.stop();
  await owner.end();
});

test("every page of the dashboard is in the list above", () => {
  const files = readdirSync(path.join(DASHBOARD, "app"), { recursive: true, encoding: "utf8" })
    .filter((file) => /(^|\/)page\.tsx$/.test(file))
    .map((file) => `/${path.dirname(file).split("/").filter((part) => part !== "." && !part.startsWith("(")).join("/")}`);
  expect([...new Set(PAGES.map((page) => page.file))].filter((file) => file.startsWith("/")).sort()).toEqual(files.sort());
});

describe.each([["Firefox", firefox], ["Chromium", chromium]] as const)("in %s", (name, kind) => {
  let browser: Browser;
  const people: Record<string, BrowserContext> = {};
  beforeAll(async () => {
    browser = await kind.launch();
    for (const [who, email] of [["nobody", ""], ["admin", ADMIN], ["sara", SARA], ["none", NONE]]) {
      people[who] = await browser.newContext();
      const cookie = email ? await login(email, passwords[email]) : "";
      await people[who].addCookies(cookie.split("; ").filter(Boolean).map((pair) => {
        const [key, ...value] = pair.split("=");
        return { name: key, value: value.join("="), url: site };
      }));
    }
  });
  afterAll(() => browser?.close());

  /** A new page that keeps what it asked for, what the rule refused, and what went wrong in it. Nothing leaves this computer. */
  async function open(context: BrowserContext) {
    const page = await context.newPage();
    const asked: string[] = [], problems: string[] = [];
    await page.exposeFunction("tellRefused", (what: string) => { problems.push(`refused: ${what}`); });
    await page.addInitScript(() => document.addEventListener("securitypolicyviolation", (e) => {
      (window as unknown as { tellRefused: (what: string) => void }).tellRefused(`${e.effectiveDirective} ${e.blockedURI} ${e.sourceFile}:${e.lineNumber} ${e.sample}`);
    }));
    page.on("pageerror", (error) => problems.push(`error: ${error.message}`));
    page.on("request", (request) => asked.push(request.url()));
    await page.route((url) => url.origin !== site, (route) => route.abort());
    const elsewhere = () => asked.filter((url) => !/^(data|blob):/.test(url) && new URL(url).origin !== site);
    return { page, asked, problems, elsewhere };
  }
  const settled = (page: Page) => page.waitForTimeout(2500); // the globe loads late, and the feed asks every 2 seconds

  test.concurrent.each(PAGES)("$address as $as asks only the dashboard, and works", async ({ address, as, shows }) => {
    const { page, asked, problems, elsewhere } = await open(people[as]);
    await page.goto(site + address);
    await page.getByText(shows).first().waitFor({ timeout: 20_000 });
    await settled(page);
    // Nobody checked how the page came, and over plain HTTP it would be wrong (P-160). The docs may tell an admin to use TLS
    expect(await page.locator("body").innerText()).not.toMatch(/TLS \d|AES|cipher|secure connection|session: encrypted/i);
    expect(elsewhere()).toEqual([]);
    expect(problems).toEqual([]);
    expect(asked.length).toBeGreaterThan(3); // the page, its styles and its scripts: the list is not empty by mistake
    await page.close();
  });

  test("a person logs in with the form, and a new record appears in the open feed", async () => {
    const context = await browser.newContext();
    const { page, problems, elsewhere } = await open(context);
    await page.goto(`${site}/login`);
    await page.locator("#email").fill(ADMIN);
    await page.locator("#password").fill(passwords[ADMIN]);
    await page.locator("button[type=submit]").click();
    await page.getByText("maker_of_evt_browser").first().waitFor();
    const event = `evt_new_${name.toLowerCase()}`;
    await addCase(event);
    await page.getByText(`maker_of_${event}`).first().waitFor({ timeout: 10_000 });
    await page.locator("canvas, :text(\"The globe can't be shown\")").first().waitFor();
    await page.getByText(`maker_of_${event}`).first().click(); // and its case opens, by a change of page without a new load
    await page.getByText(`INVESTIGATION ID: ${event}`).waitFor();
    expect(elsewhere()).toEqual([]);
    expect(problems).toEqual([]);
    await context.close();
  });

  test("the console gives all three answers by keyboard alone, and keeps the key nowhere", async () => {
    const context = await browser.newContext();
    const { page, asked, problems, elsewhere } = await open(context);
    await page.goto(`${site}/connect#console`);
    const key = page.getByLabel("Test key", { exact: true });
    await key.focus();
    await page.keyboard.type(TEST_KEY);
    for (const answer of ["allow", "challenge", "block"]) {
      const at = () => page.evaluate(() => document.activeElement?.textContent ?? "");
      await key.focus();
      for (let i = 0; i < 10 && (await at()).toLowerCase() !== answer; i++) await page.keyboard.press("Tab");
      await page.keyboard.press("Enter");
      for (let i = 0; i < 10 && await at() !== "SEND"; i++) await page.keyboard.press("Tab");
      await page.keyboard.press("Enter");
      await page.getByText(`"decision": "${answer}"`).waitFor();
    }
    // Wherever a browser could keep it
    const kept = () => page.evaluate(() => [location.href, document.documentElement.outerHTML, JSON.stringify(localStorage), JSON.stringify(sessionStorage), JSON.stringify(history.state), document.cookie].join());
    expect(await kept()).not.toContain(TEST_KEY);
    expect(asked.join()).not.toContain(TEST_KEY);
    expect(JSON.stringify(await context.storageState())).not.toContain(TEST_KEY);
    await page.reload();
    await key.waitFor();
    expect(await key.inputValue()).toBe("");
    await key.fill(TEST_KEY);
    await page.goto(`${site}/login`);
    await page.goBack();
    await key.waitFor();
    expect(await key.inputValue()).toBe("");
    expect(problems).toEqual([]);
    expect(elsewhere()).toEqual([]);
    await context.close();
  });

  test("the console takes everything that is no test key out of its field, and sends none of it", async () => {
    const { page, asked, problems } = await open(people.nobody);
    await page.goto(`${site}/connect#console`);
    const key = page.getByLabel("Test key", { exact: true }), before = engine.got.length;
    for (const typed of ["a1".repeat(24), `Bearer ${TEST_KEY}`, REAL_KEY]) {
      await key.fill(typed);
      await key.press("Enter");
      await expect.poll(() => key.inputValue()).toBe("");
      await page.getByRole("alert").filter({ hasText: "sentinel_test_" }).waitFor();
      expect(await page.content()).not.toContain(typed);
    }
    expect(asked.filter((url) => url.includes("/api/console"))).toEqual([]);
    expect(engine.got).toHaveLength(before);
    expect(problems).toEqual([]);
    await page.close();
  });

  test("before its scripts run, or without them, the console puts no key into the address", async () => {
    const context = await browser.newContext({ javaScriptEnabled: false });
    const page = await context.newPage();
    await page.goto(`${site}/connect`);
    await page.getByLabel("Test key", { exact: true }).fill(TEST_KEY);
    await page.getByLabel("Test key", { exact: true }).press("Enter");
    await page.waitForTimeout(500);
    expect(page.url()).not.toContain("sentinel_");
    await context.close();
  });

  test("the landing page says everything without scripts", async () => {
    const context = await browser.newContext({ javaScriptEnabled: false });
    const page = await context.newPage();
    await page.goto(`${site}/welcome`);
    for (const heading of await page.locator("h1, h2, h3").all()) expect(await heading.isVisible()).toBe(true);
    for (const text of ["10 of 10", "0 of 10", "28 of 33", "no real users"]) expect(await page.getByText(text).first().isVisible(), text).toBe(true);
    await page.getByRole("link", { name: "How to connect" }).first().click();
    await page.waitForURL(`${site}/connect`);
    await context.close();
  });

  test("the landing page by keyboard: past the menu first, then every link, each with a ring that can be seen", async () => {
    const { page } = await open(people.nobody);
    await page.goto(`${site}/welcome`);
    const now = () => page.evaluate(() => {
      const at = document.activeElement as HTMLElement, box = at.getBoundingClientRect(), style = getComputedStyle(at);
      return { text: at.textContent!.trim(), href: at.getAttribute("href"), ring: style.outlineStyle !== "none" && parseFloat(style.outlineWidth) >= 2, seen: box.width > 1 && box.bottom > 0 && box.top < innerHeight };
    });
    await page.keyboard.press("Tab");
    expect(await now()).toMatchObject({ text: "Skip to the content", href: "#content", ring: true, seen: true });
    const reached = new Set<string | null>();
    const all = await page.locator("a[href]").count();
    for (let i = 1; i < all; i++) {
      await page.keyboard.press("Tab");
      const { text, href, ring, seen } = await now();
      expect({ text, ring, seen }).toEqual({ text, ring: true, seen: true });
      reached.add(href);
    }
    for (const href of ["/connect", "/connect#console", "/login"]) expect(reached).toContain(href);
    await page.close();
  });

  test("the landing page moves only for people who want movement, and shows the same either way", async () => {
    const seen: string[] = [];
    for (const reducedMotion of ["no-preference", "reduce"] as const) {
      const context = await browser.newContext({ reducedMotion, viewport: { width: 1440, height: 900 } });
      const page = await context.newPage();
      await page.goto(`${site}/welcome`);
      const moving = await page.evaluate(() => document.getAnimations().length);
      if (reducedMotion === "reduce") expect(moving).toBe(0);
      else expect(moving).toBeGreaterThan(0);
      await page.evaluate(() => Promise.all(document.getAnimations().map((animation) => animation.finished)));
      seen.push(JSON.stringify(await page.locator("figure [data-key]").evaluateAll((keys) => keys.map((key) => { const { x, width } = key.getBoundingClientRect(); return [Math.round(x), Math.round(width)]; }))));
      await context.close();
    }
    expect(JSON.parse(seen[0]).length).toBeGreaterThan(10);
    expect(seen[1]).toBe(seen[0]);
  });

  test.each(["/welcome", "/connect", "/connect/contract", "/connect/errors", "/connect/settings"])("%s fits a narrow screen", async (address) => {
    const page = await people.nobody.newPage();
    await page.setViewportSize({ width: 320, height: 640 });
    await page.goto(site + address);
    await page.locator("h1").waitFor();
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(320);
    await page.close();
  });

  test.each([["/login", 320], ["/login", 360], ["/welcome", 360]])("%s fits a phone %i pixels wide", async (address, width) => {
    const page = await people.nobody.newPage();
    await page.setViewportSize({ width, height: 740 });
    await page.goto(site + address);
    await page.locator("h1").waitFor();
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
    await page.close();
  });

  test.each([360, 1440])("the landing page with letters twice as big, %i pixels wide: no broken word, nothing on top of something", async (width) => {
    const page = await people.nobody.newPage();
    await page.setViewportSize({ width, height: 900 });
    await page.goto(`${site}/welcome`);
    await page.evaluate(() => { document.documentElement.style.fontSize = "200%"; });
    expect(await page.evaluate(() => {
      const broken: string[] = [];
      for (const heading of document.querySelectorAll("h1, h2, h3")) {
        const walk = document.createTreeWalker(heading, NodeFilter.SHOW_TEXT);
        for (let text = walk.nextNode(); text; text = walk.nextNode()) for (const word of text.textContent!.matchAll(/\S+/g)) {
          const range = document.createRange();
          range.setStart(text, word.index); range.setEnd(text, word.index + word[0].length);
          if (new Set([...range.getClientRects()].map(({ top }) => Math.round(top))).size > 1) broken.push(word[0]);
        }
      }
      const letters = [...document.querySelectorAll("figure [role=img]")].map((word) => [...word.querySelectorAll("b")].map((letter) => {
        const range = document.createRange();
        range.selectNodeContents(letter);
        return range.getBoundingClientRect();
      }));
      return { broken, covered: letters.flatMap((word) => word.filter((box, i) => i > 0 && box.left < word[i - 1].right - 0.5)).length, wide: document.documentElement.scrollWidth };
    })).toEqual({ broken: [], covered: 0, wide: width });
    if (width === 1440) { // ten marks stand in one line
      const tops = await page.locator("dl span[aria-hidden]").first().locator("i").evaluateAll((marks) => marks.map((mark) => mark.getBoundingClientRect().top));
      expect([tops.length, new Set(tops).size]).toEqual([10, 1]);
    }
    await page.close();
  });

  test("the landing page in high contrast: full and empty marks differ, and the bars can be seen", async () => {
    const context = await browser.newContext({ forcedColors: "active" });
    const page = await context.newPage();
    await page.goto(`${site}/welcome`);
    const { full, empty, bar, ground } = await page.evaluate(() => {
      const color = (element: Element) => getComputedStyle(element).backgroundColor;
      const rows = [...document.querySelectorAll("dl span[aria-hidden]")];
      const canvas = document.body.appendChild(document.createElement("div"));
      canvas.style.background = "Canvas";
      return { full: color(rows[0].children[0]), empty: color(rows[1].children[0]), bar: color(document.querySelector("figure [data-key]")!), ground: color(canvas) };
    });
    expect(full).not.toBe(empty);
    expect(full).not.toBe(ground);
    expect(bar).not.toBe(ground);
    await context.close();
  });

  test("somebody without a login can read the fonts' licence", async () => {
    const page = await people.nobody.newPage();
    const answer = await page.goto(`${site}/font-licences.txt`);
    expect([answer!.status(), new URL(page.url()).pathname]).toEqual([200, "/font-licences.txt"]);
    expect(await answer!.text()).toContain("SIL OPEN FONT LICENSE Version 1.1");
    await page.close();
  });

  test("the browser refuses what the rule doesn't allow", async () => {
    const { page, problems } = await open(people.nobody);
    await page.goto(`${site}/login`);
    await page.getByText("INITIATE VERIFICATION").waitFor();
    await page.evaluate(() => {
      const add = (tag: string, attributes: Record<string, string>, text = "") =>
        document.body.append(Object.assign(document.createElement(tag), attributes, text && { textContent: text }));
      const other = "https://elsewhere.example";
      add("img", { src: `${other}/a.png` });
      add("script", { src: `${other}/a.js` });
      add("link", { rel: "stylesheet", href: `${other}/a.css` });
      add("iframe", { src: `${other}/a` });
      add("object", { data: `${other}/a` });
      add("base", { href: `${other}/` });
      add("style", {}, `@font-face { font-family: other; src: url(${other}/a.woff2) } body { font-family: other }`);
      fetch(`${other}/a.json`).catch(() => {});
      add("script", {}, "window.ranInline = true");
      document.body.insertAdjacentHTML("beforeend", '<img src="/none.png" onerror="window.ranInline = true">');
      document.body.insertAdjacentHTML("beforeend", `<form action="${other}/a" method="post"><button id="led-away"></button></form>`);
      document.getElementById("led-away")!.click();
    });
    await expect.poll(() => new Set(problems.map((p) => p.split(" ")[1])), { timeout: 10_000 })
      .toEqual(new Set(["img-src", "script-src-elem", "style-src-elem", "frame-src", "font-src", "connect-src", "script-src-attr", "object-src", "base-uri", "form-action"]));
    expect(await page.evaluate(() => (window as unknown as { ranInline?: boolean }).ranInline)).toBeUndefined();
    await page.close();
  });
});
