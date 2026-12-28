// @vitest-environment jsdom
/** The admin's screens for apps, keys, limits and settings, as somebody uses them (issue 58). */
import { act, Suspense } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import AppsPage from "@/app/(analyst)/apps/page";
import AppPage from "@/app/(analyst)/apps/[app]/page";

vi.mock("next/navigation", () => {
  const router = { push: () => {}, replace: () => {}, refresh: () => {} };
  return { useRouter: () => router };
});

const KEY = "sentinel_abcdefghijklmnopqrstuvwxyz0123456789ABCDEFG";
const PAY = { strictness: "normal", without_answer: "hold", proofs: ["code"], later: true };
const key = { id: 5, test: false, from_settings: false, created_at: "2026-12-28T10:00:00Z", revoked_at: null as string | null };
const shop = {
  result: "ok", app: "shop", created_at: "2026-12-28T10:00:00Z", limits: { behaviour: 300, questions: 50, sessions: 20 }, keys: [key],
  settings: { number: 3, settings: { actions: { pay: PAY } }, created_at: "2026-12-28T10:00:00Z" } as null | { number: number; settings: object; created_at: string },
  changes: [] as object[],
};

let root: Root, answer: object, sent: [string, unknown][], reply: () => Response | Promise<Response>;
beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  root = createRoot(document.body.appendChild(document.createElement("div")));
  [answer, sent, reply] = [shop, [], () => Response.json({ result: "saved" })];
  vi.stubGlobal("fetch", async (url: string, options?: RequestInit) => {
    if (options?.method !== "POST") return Response.json(answer);
    sent.push([url, JSON.parse(String(options.body))]);
    return reply();
  });
});
afterEach(async () => {
  await act(async () => root.unmount());
  document.body.innerHTML = "";
  vi.unstubAllGlobals();
});

const text = () => document.body.textContent!;
const wait = () => act(async () => { await new Promise((done) => setTimeout(done, 50)); });
const button = (name: RegExp) => [...document.querySelectorAll("button")].find((b) => name.test(b.textContent!))!;
const click = async (name: RegExp) => { await act(async () => button(name).click()); await wait(); };
/** The field that a label names, so a field without one is an error. */
const field = (name: RegExp) => {
  const label = [...document.querySelectorAll("label")].find((l) => name.test(l.textContent!))!;
  return document.getElementById(label.htmlFor) as HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement;
};
async function write(name: RegExp, value: string) {
  const element = field(name);
  await act(async () => {
    Object.getOwnPropertyDescriptor(Object.getPrototypeOf(element), "value")!.set!.call(element, value);
    element.dispatchEvent(new Event(element instanceof HTMLSelectElement ? "change" : "input", { bubbles: true }));
  });
}
const openList = async (apps: object[]) => {
  answer = { result: "ok", apps };
  await act(async () => root.render(<AppsPage />));
  await wait();
};
const openApp = async (more: object = {}) => {
  answer = { ...shop, ...more };
  await act(async () => root.render(<Suspense><AppPage params={Promise.resolve({ app: "shop" })} /></Suspense>));
  await wait();
};
const alert = () => document.querySelector("[role=alert]")?.textContent ?? "";

test("a new app's key is shown once, and is gone when it was put away", async () => {
  await openList([{ app: "first", limits: shop.limits, keys: 1, settings: null }]);
  expect(text()).toContain("first");
  reply = () => Response.json({ result: "added", number: 7, key: KEY });
  await write(/name/i, "shop");
  await click(/^add/i);
  expect(sent).toEqual([["/api/apps", { app: "shop" }]]);
  expect(text()).toContain(KEY);
  expect(text()).toMatch(/only now/i);
  expect(document.activeElement?.textContent).toContain(KEY); // somebody who sees nothing hears it, and Tab goes on from here
  await click(/saved it/i);
  expect(document.documentElement.outerHTML).not.toContain(KEY);
});

test("the browser's own memory of a page keeps no key", async () => {
  await openApp();
  reply = () => Response.json({ result: "added", number: 7, key: KEY });
  await click(/new key$/i);
  expect(text()).toContain(KEY);
  window.dispatchEvent(new Event("pagehide")); // no act: the browser freezes the page right after this
  expect(document.documentElement.outerHTML).not.toContain(KEY);
  expect(JSON.stringify([{ ...localStorage }, { ...sessionStorage }, location.href, history.state])).not.toContain(KEY);
});

test("a key for tests is asked for as one", async () => {
  await openApp();
  await click(/new key for tests/i);
  expect(sent).toEqual([["/api/apps/shop/keys", { test: true }]]);
});

test("revoking asks once more, and says when it is the last key", async () => {
  await openApp({ keys: [key, { ...key, id: 6, test: true }, { ...key, id: 4, revoked_at: "2026-12-28T11:00:00Z" }] });
  await click(/^revoke key 5/i);
  expect(sent).toEqual([]);
  expect(text()).toMatch(/last key/i);
  await click(/cancel/i);
  await click(/^revoke key 5/i);
  await click(/^yes, revoke/i);
  expect(sent).toEqual([["/api/apps/shop/keys/5/revoke", {}]]);
  expect(text()).toMatch(/within 60 seconds/i);
  expect(button(/revoke key 4/i)).toBeUndefined();
});

test("only the limit that was changed is sent", async () => {
  await openApp();
  expect(button(/save limits/i).disabled).toBe(true);
  await write(/questions/i, "70");
  await click(/save limits/i);
  expect(sent).toEqual([["/api/apps/shop/limits", { questions: 70 }]]);
});

test("the strictness of one action changes, and a setting this page doesn't know stays", async () => {
  await openApp();
  await write(/pay/i, "strict");
  await click(/save settings/i);
  expect(sent).toEqual([["/api/apps/shop/settings", { settings: { actions: { pay: { ...PAY, strictness: "strict" } } }, based_on: 3 }]]);
});

test("everything else is changed as text, and wrong JSON can't be sent", async () => {
  await openApp();
  await write(/all settings/i, "{ nonsense");
  expect(button(/save settings/i).disabled).toBe(true);
  expect(text()).toMatch(/no JSON/i);
  const more = { actions: { pay: PAY, "change language": PAY } };
  await write(/all settings/i, JSON.stringify(more));
  expect((field(/change language/i) as HTMLSelectElement).value).toBe("normal");
  await click(/save settings/i);
  expect(sent).toEqual([["/api/apps/shop/settings", { settings: more, based_on: 3 }]]);
});

test("refused settings show the database's reason, and what was written stays", async () => {
  await openApp();
  await write(/pay/i, "strict");
  reply = () => Response.json({ error: "wrong_settings", problem: '"pay": later is only for something harmless' }, { status: 422 });
  await click(/save settings/i);
  expect(alert()).toContain("later is only for something harmless");
  expect((field(/pay/i) as HTMLSelectElement).value).toBe("strict");
});

test("settings that somebody else saved meanwhile are not overwritten by mistake", async () => {
  await openApp();
  await write(/pay/i, "strict");
  reply = () => Response.json({ error: "changed_before" }, { status: 409 });
  answer = { ...shop, settings: { ...shop.settings!, number: 4, settings: { actions: { pay: { ...PAY, strictness: "relaxed" } } } } };
  await click(/save settings/i);
  expect(alert()).toMatch(/somebody else/i);
  expect((field(/pay/i) as HTMLSelectElement).value).toBe("strict");
  await click(/drop my changes/i);
  expect((field(/pay/i) as HTMLSelectElement).value).toBe("relaxed");
});

test("an app without settings starts with an example", async () => {
  await openApp({ settings: null });
  expect((field(/login/i) as HTMLSelectElement).value).toBe("normal");
  await click(/save settings/i);
  expect(sent[0]).toMatchObject(["/api/apps/shop/settings", { based_on: null }]);
});

test("the changes name the person, or the command", async () => {
  await openApp({ changes: [
    { what: "limits", details: { questions: [50, 7] }, analyst: "anna@example.com", at: "2026-12-28T10:00:00Z" },
    { what: "key_revoked", details: { key: 4 }, analyst: null, at: "2026-12-28T09:00:00Z" },
    { what: "something_later", details: { x: 1 }, analyst: null, at: "2026-12-28T09:00:00Z" },
  ] });
  expect(text()).toMatch(/anna@example\.com.*questions.*50.*7/);
  expect(text()).toMatch(/command on the server.*revoked key 4/i);
  expect(text()).toContain("something_later");
});

test.each([[409, "exists", /already/i], [422, "bad_name", /small letter/i], [401, "no_login", /log in again/i], [418, "x", /nothing was saved/i]])(
  "when it was not saved, the page says why (%i)", async (status, error, words) => {
    await openList([]);
    await write(/name/i, "shop");
    reply = () => Response.json({ error }, { status });
    await click(/^add/i);
    expect(alert()).toMatch(words);
    expect(field(/name/i).value).toBe("shop");
  });

test("a server that doesn't answer is no success, and a key may have been made", async () => {
  await openApp();
  reply = () => Promise.reject(new TypeError("NetworkError"));
  await click(/new key$/i);
  expect(alert()).toMatch(/didn't answer/i);
  expect(alert()).toMatch(/list/i);
});

test("what was wrong with dropped changes is dropped too", async () => {
  await openApp();
  await write(/pay/i, "strict");
  reply = () => Response.json({ error: "wrong_settings", problem: "later is missing" }, { status: 422 });
  await click(/save settings/i);
  expect(alert()).toContain("later is missing");
  await click(/drop my changes/i);
  expect(alert()).toBe("");
});

// Postgres may have saved it and only its answer got lost, so a server error is no "nothing was saved" (review of PR 69)
test.each([500, 502, 503])("after a server error (%i) the page doesn't say that nothing was saved", async (status) => {
  await openApp();
  reply = () => new Response("", { status });
  await click(/new key$/i);
  expect(alert()).not.toMatch(/nothing was saved/i);
  expect(alert()).toMatch(/maybe it was saved/i);
  expect(alert()).toMatch(/look at the list/i);
  expect(alert()).toMatch(/revoke a key you don't know/i);
});

test("settings that are too large are refused in words", async () => {
  await openApp();
  await write(/pay/i, "strict");
  reply = () => Response.json({ error: "too_large" }, { status: 422 });
  await click(/save settings/i);
  expect(alert()).toMatch(/too large.*too deep.*100 KB.*nothing was saved/i);
});
