// @vitest-environment jsdom
/** What a person can do on the page of a case: judge it, lift its block, see who looked (issue 54, US5). */
import { act, Suspense } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import InvestigationPage from "@/app/(analyst)/investigate/[id]/page";
import LogFeed from "@/components/dashboard/LogFeed";

vi.mock("next/navigation", () => ({ useRouter: () => ({ push: () => {}, replace: () => {}, refresh: () => {} }) }));

const log = { id: "1", app: "shop", event_id: "evt_1", created_at: "2026-12-28T10:00:00Z", cut: null, payload: { event_id: "evt_1", sentinel_analysis: { decision: "BLOCK" } } };
const block = { event_id: "evt_1", reason: "robot_mouse", ends_at: "2026-12-28T11:00:00Z", ended: false, over: false, lift: null };
const person = { analyst: "anna@example.com", reason: "I called the owner", at: "2026-12-28T10:05:00Z" };
const waits = { outcome: "WAITS_FOR_PERSON", recommendation: null, reason: "It could not be read" };

let root: Root, answer: Record<string, unknown>, sent: [string, unknown][], reply: () => Response;
beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
  root = createRoot(document.body.appendChild(document.createElement("div")));
  [answer, sent, reply] = [{ log, traces: [], review: null, verdict: null, block: null, looks: [] }, [], () => Response.json({ result: "done" })];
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

async function open(more: object) {
  answer = { ...answer, ...more };
  await act(async () => root.render(<Suspense><InvestigationPage params={Promise.resolve({ id: "evt_1" })} /></Suspense>));
  await wait();
}

async function write(value: string) {
  const field = document.querySelector("textarea")!;
  expect(document.querySelector(`label[for="${field.id}"]`)).not.toBeNull();
  await act(async () => {
    Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value")!.set!.call(field, value);
    field.dispatchEvent(new Event("input", { bubbles: true }));
  });
}

test("a block is lifted with a reason, and the page says at once who did it", async () => {
  await open({ block });
  expect(text()).toContain("The mouse moved as no hand can");
  await click(/lift this block/i);
  expect(button(/^lift/i).disabled).toBe(true); // no reason yet
  await write("I called the owner");
  answer = { ...answer, block: { ...block, lift: person } };
  await click(/^lift/i);
  expect(sent).toEqual([["/api/logs/evt_1/lift", { reason: "I called the owner" }]]);
  expect(text()).toMatch(/Lifted by anna@example\.com/);
  expect(text()).toContain("I called the owner");
  expect(button(/lift/i)).toBeUndefined();
  expect(text()).toMatch(/if the session has ended meanwhile, the visitor starts a new one/i); // the engine may have needed its room (issue 78)
});

test("a verdict is sent with a reason and shown beside the AI's recommendation", async () => {
  await open({ review: { outcome: "RECOMMENDED", recommendation: "BLOCK", reason: "fits a robot" } });
  await click(/yes, allow/i);
  await write("a real customer");
  answer = { ...answer, verdict: { ...person, verdict: "ALLOW", reason: "a real customer" } };
  await click(/save/i);
  expect(sent).toEqual([["/api/logs/evt_1/verdict", { verdict: "ALLOW", reason: "a real customer" }]]);
  expect(text()).toContain("The AI recommends BLOCK");
  expect(text()).toMatch(/anna@example\.com.*ALLOW.*a real customer/);
  expect(button(/yes, allow/i)).toBeUndefined();
});

test.each([[409, "judged_before", /somebody else/i], [401, "no_login", /log in again/i], [418, "x", /nothing was saved/i]])(
  "when it was not saved, the page says why (%i)", async (status, error, words) => {
    await open({});
    await click(/no, block/i);
    await write("a thief");
    reply = () => Response.json({ error }, { status });
    await click(/save/i);
    expect(document.querySelector("[role=alert]")!.textContent).toMatch(words);
  });

test("a server that doesn't answer is no success", async () => {
  await open({ block });
  await click(/lift this block/i);
  await write("x");
  reply = () => { throw new TypeError("away"); };
  await click(/^lift/i);
  expect(document.querySelector("[role=alert]")!.textContent).toMatch(/maybe it was saved: look at this case/i);
  expect(text()).not.toContain("Lifted by");
});

// Postgres may have saved it and only its answer got lost, as on the screens for apps (review of PR 69)
test.each([[500, /lift this block/i, /^lift/i], [502, /yes, allow/i, /save/i], [503, /no, block/i, /save/i]])(
  "after a server error (%i) the page doesn't say that nothing was saved", async (status, first, second) => {
    await open({ block });
    await click(first);
    await write("x");
    reply = () => new Response("", { status });
    await click(second);
    const alert = document.querySelector("[role=alert]")!.textContent;
    expect(alert).toMatch(/server had a problem.*maybe it was saved: look at this case.*before you repeat it/i);
    expect(alert).not.toMatch(/nothing was saved/i);
  });

test("a block that has ended can be lifted for its device, one without any effect can't", async () => {
  await open({ block: { ...block, ended: true } });
  expect(text()).toContain("has ended");
  expect(button(/lift this block/i)).toBeDefined();
  await act(async () => root.render(null));
  await open({ block: { ...block, ended: true, over: true } });
  expect(button(/lift this block/i)).toBeUndefined();
});

test("a try during a block leads to the case of the block", async () => {
  await open({ block: { ...block, event_id: "evt_0" } });
  expect(button(/lift this block/i)).toBeUndefined();
  expect(document.querySelector("a[href='/investigate/evt_0']")).not.toBeNull();
});

test("the page lists who looked", async () => {
  await open({ looks: [{ analyst: "ben@example.com", at: person.at }, { analyst: "anna@example.com", at: person.at }] });
  expect(text()).toMatch(/Looked at.*ben@example\.com.*anna@example\.com/);
});

test("a case that somebody judged no longer says that it waits", async () => {
  await open({ review: waits, verdict: { ...person, verdict: "BLOCK" } });
  expect(text()).not.toContain("Waits for a person");
  expect(text()).toContain("It could not be read");
  const entry = { ...log, review: { outcome: "WAITS_FOR_PERSON" as const, recommendation: null } };
  await act(async () => root.render(<LogFeed logs={[{ ...entry, judged: true }]} waiting={false} onWaiting={() => {}} />));
  expect(text()).not.toContain("WAITS FOR A PERSON");
});
