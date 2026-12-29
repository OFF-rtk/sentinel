// @vitest-environment jsdom
/** "How to connect" says what docs/ says (FR-022, US9), and the console as somebody uses it. */
import { readFileSync } from "node:fs";
import path from "node:path";
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import ConnectPage from "@/app/connect/page";
import DocPage from "@/app/connect/[doc]/page";
import copies from "@/lib/docs.json";

vi.mock("next/navigation", () => ({ notFound: () => { throw new Error("not found"); }, useRouter: () => ({}) }));

const REPO = path.resolve(import.meta.dirname, "../../..");
const FILES = { "": "docs/quickstart.md", contract: "docs/api/README.md", errors: "docs/api/errors.md", settings: "docs/api/settings.md" };
const read = (file: string) => readFileSync(path.join(REPO, file), "utf8");
const TEST_KEY = `sentinel_test_${"t".repeat(43)}`, REAL_KEY = `sentinel_${"r".repeat(43)}`;

let root: Root, sent: { url: string; body: { key: string; question: Record<string, unknown> } }[], reply: () => Response;
beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  root = createRoot(document.body.appendChild(document.createElement("div")));
  sent = [];
  reply = () => Response.json({ status: 200, answer: { decision: sent.at(-1)!.body.question.test_answer, test: true } });
  vi.stubGlobal("fetch", async (url: string, options: RequestInit) => {
    sent.push({ url, body: JSON.parse(String(options.body)) });
    return reply();
  });
});
afterEach(async () => {
  await act(async () => root.unmount());
  document.body.innerHTML = "";
  vi.unstubAllGlobals();
});

const show = async (doc: string) => {
  const page = doc ? await DocPage({ params: Promise.resolve({ doc }) }) : <ConnectPage />;
  await act(async () => root.render(page));
};
const text = () => document.body.textContent!;
const codes = () => [...document.querySelectorAll("pre")].map((pre) => pre.textContent);

test("the dashboard's copy is the text in docs/", () => {
  expect(Object.keys(copies).sort()).toEqual(Object.values(FILES).sort());
  // Different? In auditor/dashboard: npx pnpm@10.34.10 run docs
  for (const [file, lines] of Object.entries(copies)) expect(lines.join("\n"), file).toBe(read(file));
});

test.each(Object.entries(FILES))("the page %s has every heading, table row and example of its file", async (doc, file) => {
  await show(doc);
  const source = read(file);
  const examples = [...source.matchAll(/^( *)```[^\n]*\n([^]*?)^ *```$/gm)].map(([, indent, code]) => code.replaceAll(new RegExp(`^${indent}`, "gm"), "").trimEnd());
  expect(examples.length).toBeGreaterThan(0);
  for (const example of examples) expect(codes()).toContain(example);
  const plain = (markdown: string) => markdown.replaceAll(/<a [^>]+>|<\/a>|\*\*|`|(?<!\w)\*|\*(?!\w)/g, "").replaceAll(/\[([^\]]*)\]\([^)]*\)/g, "$1").trim();
  const outside = source.replaceAll(/^ *```[^]*?^ *```$/gm, "");
  const headings = [...document.querySelectorAll("h1, h2, h3")].map((h) => h.textContent);
  for (const [, heading] of outside.matchAll(/^#+ (.*)$/gm)) expect(headings).toContain(plain(heading));
  const cells = new Set([...document.querySelectorAll("th, td")].map((cell) => cell.textContent!.trim()));
  for (const [row] of outside.matchAll(/^\|.*\|$/gm)) {
    if (!/^\|[-| ]+\|$/.test(row)) for (const cell of row.slice(1, -1).split(/(?<!\\)\|/)) expect(cells).toContain(plain(cell));
  }
  const spaces = (value: string) => value.replaceAll(/\s+/g, " ");
  for (const line of outside.split("\n").filter((l) => l && !/^[|#]/.test(l))) expect(spaces(text())).toContain(spaces(plain(line.replace(/^\s*(?:-|\d+\.) /, ""))));
});

test("every link inside leads to a place that is there, and every other one to a file of the repo", async () => {
  const ids: Record<string, Set<string>> = {}, links: [string, string][] = [];
  for (const doc of Object.keys(FILES)) {
    await show(doc);
    const here = doc ? `/connect/${doc}` : "/connect";
    const all = [...document.querySelectorAll("[id]")].map((e) => e.id);
    expect(new Set(all).size).toBe(all.length);
    ids[here] = new Set(all);
    for (const a of document.querySelectorAll("a[href]")) links.push([here, a.getAttribute("href")!]);
  }
  ids["/welcome"] = new Set(); // the landing page, tests/welcome.test.tsx
  expect(links.length).toBeGreaterThan(40);
  for (const [here, href] of links) {
    if (href === "/") continue;
    if (href.startsWith("https://github.com/OFF-rtk/sentinel/blob/main/")) {
      expect(() => read(new URL(href).pathname.split("/main/")[1]), href).not.toThrow();
      continue;
    }
    const url = new URL(href, `http://x${here}`);
    expect(url.origin, href).toBe("http://x");
    expect(ids, href).toHaveProperty([url.pathname]);
    if (url.hash) expect(ids[url.pathname], `${here} -> ${href}`).toContain(decodeURIComponent(url.hash.slice(1)));
  }
});

test("a visitor without a login gets back to the landing page, not to the login (issue 61)", async () => {
  await show("");
  expect([...document.querySelectorAll("header a")].map((a) => a.getAttribute("href"))).toEqual(["/welcome"]);
});

test("an address without a doc is no page", async () => {
  await expect(DocPage({ params: Promise.resolve({ doc: "constructor" }) })).rejects.toThrow("not found");
});

const place = () => document.querySelector<HTMLElement>("section[aria-label='Try it here']")!;
const button = (name: RegExp) => [...place().querySelectorAll("button")].find((b) => name.test(b.getAttribute("aria-label") ?? b.textContent!))!;
const click = (name: RegExp) => act(async () => button(name).click());
const keyField = () => place().querySelector<HTMLInputElement>("input")!;
const type = (field: HTMLInputElement | HTMLTextAreaElement, value: string) => act(async () => {
  Object.getOwnPropertyDescriptor(Object.getPrototypeOf(field), "value")!.set!.call(field, value);
  field.dispatchEvent(new Event("input", { bubbles: true }));
});
const alert = () => place().querySelector("[role=alert]")?.textContent ?? "";

test("the examples are the contract's own, one for each answer", async () => {
  await show("");
  const own = JSON.parse(read(FILES.contract).match(/^```json request POST \/v1\/decisions\n(\{[^`]*"test_answer"[^`]*)^```$/m)![1]);
  for (const answer of ["allow", "challenge", "block"]) {
    await click(new RegExp(`^${answer}$`, "i"));
    expect(JSON.parse(place().querySelector("textarea")!.value)).toEqual({ ...own, test_answer: answer });
  }
});

test("a test key gets the answer, what it means, and the request without the key", async () => {
  await show("");
  await type(keyField(), ` ${TEST_KEY} `);
  await click(/^block$/i);
  await click(/^send$/i);
  expect(sent).toHaveLength(1);
  expect(sent[0].url).toBe("/api/console");
  expect(sent[0].body.key).toBe(TEST_KEY);
  expect(sent[0].body.question.test_answer).toBe("block");
  expect(place().textContent).toMatch(/200[^]*"decision": "block"[^]*Don't do it\. The session is blocked/);
  const command = [...place().querySelectorAll("pre")].map((p) => p.textContent!).find((c) => c.startsWith("curl"))!;
  expect(command).toContain("http://127.0.0.1:8100/v1/decisions");
  expect(command).toContain('"Authorization: Bearer $SENTINEL_KEY"');
  expect(document.documentElement.outerHTML).not.toContain(TEST_KEY);
});

test("another question takes the old answer away", async () => {
  await show("");
  await type(keyField(), TEST_KEY);
  await click(/^send$/i);
  expect(place().textContent).toContain('"decision": "allow"');
  await click(/^challenge$/i);
  expect(place().textContent).not.toContain('"decision": "allow"');
});

test("a real key isn't sent, and is taken out of the field", async () => {
  await show("");
  await type(keyField(), REAL_KEY);
  await click(/^send$/i);
  expect(sent).toEqual([]);
  expect(alert()).toMatch(/real key/i);
  expect(keyField().value).toBe("");
});

test.each([
  ["the first app's key, from create-env.sh", "a1".repeat(24)], ["a key with Bearer before it", `Bearer ${TEST_KEY}`], ["a real key with Bearer", `Bearer ${REAL_KEY}`],
  ["half a test key", TEST_KEY.slice(0, 30)], ["two keys", `${TEST_KEY} ${REAL_KEY}`], ["something else", "my password"],
])("%s isn't sent, is taken out of the field, and isn't repeated", async (_, typed) => {
  await show("");
  await type(keyField(), typed);
  await click(/^send$/i);
  expect(sent).toEqual([]);
  expect(keyField().value).toBe("");
  expect(alert()).toMatch(/starts with sentinel_test_ and has 43 more characters/);
  expect(document.documentElement.outerHTML).not.toContain(typed);
});

test("a key that only the engine knows to be real is taken out of the field too", async () => {
  await show("");
  await type(keyField(), TEST_KEY);
  reply = () => Response.json({ error: "no_test_key" }, { status: 422 });
  await click(/^send$/i);
  expect(keyField().value).toBe("");
});

test("without a key, or with a question that is no JSON or asks for no answer, nothing is sent", async () => {
  await show("");
  await click(/^send$/i);
  expect(alert()).toMatch(/sentinel_test_/);
  await type(keyField(), TEST_KEY);
  await type(place().querySelector("textarea")!, "{");
  await click(/^send$/i);
  expect(alert()).toMatch(/JSON/);
  await type(place().querySelector("textarea")!, '{"action":"login"}');
  await click(/^send$/i);
  expect(alert()).toMatch(/test_answer/);
  expect(sent).toEqual([]);
});

test("each error of the contract says what to do, in the words of errors.md", async () => {
  await show("");
  await type(keyField(), TEST_KEY);
  const rows = [...read(FILES.errors).matchAll(/^\| <a id="(\w+)"><\/a>.*\| ([^|]+) \|$/gm)];
  expect(rows.length).toBeGreaterThan(20);
  for (const [, word, todo] of rows) {
    reply = () => Response.json({ status: 422, answer: { error: { word, says: "It says so." } } });
    await click(/^send$/i);
    expect(place().textContent).toContain(todo.replaceAll(/\[([^\]]*)\]\([^)]*\)/g, "$1").replaceAll("`", "").trim());
  }
});

test.each([
  ["no_test_key", 422, /test key/], ["no_test_answer", 422, /test_answer/], ["too_many_tries", 429, /10 seconds/], ["engine_away", 502, /docker compose up/], ["too_large", 422, /too large/i], ["other_page", 403, /address/],
])("the server's own no, %s, is explained", async (error, status, says) => {
  await show("");
  await type(keyField(), TEST_KEY);
  reply = () => Response.json({ error }, { status });
  await click(/^send$/i);
  expect(alert()).toMatch(says);
});

test("when the server is away it says so, and it can be sent again", async () => {
  await show("");
  await type(keyField(), TEST_KEY);
  reply = () => { throw new TypeError("no network"); };
  await click(/^send$/i);
  expect(alert()).toMatch(/didn't answer/);
  expect(button(/^send$/i).disabled).toBe(false);
});

test("a quote in the question stays inside the command", async () => {
  await show("");
  await type(place().querySelector("textarea")!, `{"test_answer":"allow","user":"o'neil'; ls #"}`);
  const command = [...place().querySelectorAll("pre")].map((p) => p.textContent!).find((c) => c.startsWith("curl"))!;
  expect(command).toContain(`o'\\''neil'\\''; ls #`);
});

test("the key is forgotten when the page is left", async () => {
  await show("");
  await type(keyField(), TEST_KEY);
  await act(async () => { window.dispatchEvent(new Event("pagehide")); });
  expect(keyField().value).toBe("");
  expect(keyField().name).toBe(""); // without a name no form can put it into an address
  expect(keyField().autocomplete).toBe("off");
});
