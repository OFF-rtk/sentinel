// @vitest-environment jsdom
/** The screens of issue 59, as somebody uses them: people, the invitation, and pages that are open while something is taken away. */
import { act, Suspense } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import Home from "@/app/(analyst)/page";
import InvestigationPage from "@/app/(analyst)/investigate/[id]/page";
import PeoplePage from "@/app/(analyst)/people/page";
import InvitationPage from "@/app/invitation/page";
import { AdminProvider } from "@/components/auth/Admin";

const router = vi.hoisted(() => ({ push: vi.fn(), replace: vi.fn(), refresh: vi.fn() }));
vi.mock("next/navigation", () => ({ useRouter: () => router }));
vi.mock("@/components/dashboard/HoloGlobe", () => ({ default: () => null }));
vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });

const LINK = "http://127.0.0.1:3100/invitation#abcdefghijklmnopqrstuvwxyz0123456789ABCDEFG";
const list = {
  result: "ok", apps: ["bank", "shop"], people: [
    { id: "1", email: "admin@example.com", role: "admin", apps: [], invited_until: null, can_log_in: true },
    { id: "2", email: "sara@example.com", role: "analyst", apps: ["shop"], invited_until: null, can_log_in: true },
    { id: "3", email: "late@example.com", role: "analyst", apps: [], invited_until: "2026-01-01T00:00:00Z", can_log_in: false },
  ],
};
const log = { app: "shop", event_id: "evt_1", created_at: "2026-12-28T10:00:00Z", cut: null, payload: { event_id: "evt_1", actor: { user_id: "maker" } } };

let root: Root, answer: () => Response, sent: [string, unknown][], reply: () => Response;
beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  root = createRoot(document.body.appendChild(document.createElement("div")));
  [answer, sent, reply] = [() => Response.json(list), [], () => Response.json({ result: "saved" })];
  vi.stubGlobal("fetch", async (url: string, options?: RequestInit) => {
    if (options?.method !== "POST") return answer();
    sent.push([url, options.body ? JSON.parse(String(options.body)) : null]);
    return reply();
  });
  for (const mock of Object.values(router)) mock.mockClear();
});
afterEach(async () => {
  await act(async () => root.unmount());
  document.body.innerHTML = "";
  vi.useRealTimers();
});

const text = () => document.body.textContent!;
const wait = (ms = 50) => act(async () => { await new Promise((done) => setTimeout(done, ms)); });
const show = async (page: React.ReactNode) => { await act(async () => root.render(<Suspense>{page}</Suspense>)); await wait(); };
const button = (name: RegExp) => [...document.querySelectorAll("button")].find((b) => name.test(b.getAttribute("aria-label") ?? b.textContent!))!;
const click = async (element: HTMLElement) => { await act(async () => element.click()); await wait(); };
const labelled = (name: RegExp) => {
  const label = [...document.querySelectorAll("label")].find((l) => name.test(l.textContent!))!;
  return (label.htmlFor ? document.getElementById(label.htmlFor) : label.querySelector("input")) as HTMLInputElement;
};
async function write(name: RegExp, value: string) {
  const field = labelled(name);
  await act(async () => {
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")!.set!.call(field, value);
    field.dispatchEvent(new Event("input", { bubbles: true }));
  });
}

test("the admin invites somebody and sees the link once", async () => {
  await show(<PeoplePage />);
  reply = () => Response.json({ result: "invited", link: LINK, ends_at: "2027-01-01T00:00:00Z" });
  await write(/email/i, "new@example.com");
  await click([...document.querySelectorAll<HTMLInputElement>("form input[type=checkbox]")][1]);
  await click(button(/INVITE/));
  expect(sent).toEqual([["/api/people", { email: "new@example.com", apps: ["shop"] }]]);
  expect(text()).toContain(LINK);
  await click(button(/I HAVE SAVED IT/));
  expect(text()).not.toContain(LINK);
});

test("each person has a state, and boxes for their apps; an admin has none", async () => {
  await show(<PeoplePage />);
  const rows = [...document.querySelectorAll("tbody tr")];
  expect(rows[0].textContent).toMatch(/admin@example.com.*all apps/i);
  expect(rows[0].querySelector("input, button")).toBeNull();
  expect([...rows[1].querySelectorAll("input")].map((box) => box.checked)).toEqual([false, true]);
  expect(rows[2].textContent).toMatch(/has ended/);
  await click(rows[1].querySelectorAll("input")[1]);
  expect(sent).toEqual([["/api/people/2/apps", { app: "shop", may: false }]]);
});

test("somebody is removed only after a second click", async () => {
  await show(<PeoplePage />);
  await click(button(/^REMOVE sara@example.com/i));
  expect(sent).toEqual([]);
  await click(button(/YES, REMOVE/));
  expect(sent).toEqual([["/api/people/2/remove", {}]]);
});

test("the invitation says for whom it is, takes a password twice, and leads to the login", async () => {
  window.location.hash = "#the-token";
  reply = () => Response.json({ result: "open", email: "new@example.com", apps: ["shop"] });
  await show(<InvitationPage />);
  expect(sent).toEqual([["/api/invitation", { token: "the-token" }]]);
  expect(text()).toContain("new@example.com");
  await write(/^Password/, "a long enough password");
  await write(/again/, "another password");
  await click(button(/SAVE/));
  expect(sent).toHaveLength(1);
  await write(/again/, "a long enough password");
  await click(button(/SAVE/));
  expect(sent[1]).toEqual(["/api/invitation", { token: "the-token", password: "a long enough password" }]);
  expect(router.replace).toHaveBeenCalledWith("/login");
});

// A browser doesn't load the page again when only the part after the "#" changes (review of PR 71)
test("another link in the same tab starts over: for whom it is, and nothing typed stays", async () => {
  const people: Record<string, string> = { first: "first@example.com", second: "second@example.com" };
  const change = async (hash: string) => { await act(async () => { window.location.hash = hash; window.dispatchEvent(new HashChangeEvent("hashchange")); }); await wait(); };
  let asked = "";
  reply = () => {
    asked = (sent.at(-1)![1] as { token: string }).token;
    return people[asked] ? Response.json({ result: "open", email: people[asked], apps: ["shop"] }) : Response.json({ error: "no_invitation" }, { status: 404 });
  };
  window.location.hash = "#used";
  await show(<InvitationPage />);
  expect(text()).toMatch(/doesn't work/);
  await change("#first");
  expect(text()).toContain("first@example.com");
  expect(text()).not.toMatch(/doesn't work/);
  await write(/^Password/, "the password of the first");
  await write(/again/, "the password of the first");
  await change("#second");
  expect(text()).toContain("second@example.com");
  expect(text()).not.toContain("first@example.com");
  expect([labelled(/^Password/).value, labelled(/again/).value]).toEqual(["", ""]);
  await write(/^Password/, "a password of the second");
  await write(/again/, "a password of the second");
  await click(button(/SAVE/));
  expect(sent.at(-1)).toEqual(["/api/invitation", { token: "second", password: "a password of the second" }]);
});

test("an invitation that is over says so", async () => {
  window.location.hash = "#old";
  reply = () => Response.json({ error: "no_invitation" }, { status: 404 });
  await show(<InvitationPage />);
  expect(text()).toMatch(/doesn't work/);
  expect(document.querySelector("input")).toBeNull();
});

test.each([[404], [403]])("an open case leaves the screen when it is taken away (%i)", async (status) => {
  answer = () => Response.json({ log, traces: [], review: null });
  await show(<InvestigationPage params={Promise.resolve({ id: "evt_1" })} />);
  expect(text()).toContain("maker");
  answer = () => Response.json({ error: "x" }, { status });
  await wait(2300);
  expect(text()).not.toContain("maker");
  if (status === 403) expect(router.refresh).toHaveBeenCalled(); // the server decides again what the page shows
}, 10_000);

test("the feed empties when the last app is taken away", async () => {
  answer = () => Response.json([log]);
  await show(<Home />);
  expect(text()).toContain("maker");
  answer = () => Response.json({ error: "x" }, { status: 403 });
  await vi.waitFor(async () => { await wait(100); expect(text()).not.toContain("maker"); }, 6000); // it fades out
  expect(router.refresh).toHaveBeenCalled();
}, 10_000);

test("only an admin gets the links to the admin's screens", async () => {
  answer = () => Response.json([]);
  const links = () => [...document.querySelectorAll("a")].map((a) => a.getAttribute("href"));
  await show(<Home />);
  expect(links()).toEqual([]);
  await show(<AdminProvider admin><Home /></AdminProvider>);
  expect(links()).toEqual(["/apps", "/people"]);
});
