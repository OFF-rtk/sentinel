// @vitest-environment jsdom
/** The pages draw any record (FR-021, PRIV-33), and say when a case waits for a person (US8). */
import { act, Suspense } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import InvestigationPage from "@/app/(analyst)/investigate/[id]/page";
import ErrorPage from "@/app/(analyst)/error";
import InspectorPanel from "@/components/dashboard/investigate/InspectorPanel";
import LogFeed from "@/components/dashboard/LogFeed";

vi.mock("next/navigation", () => ({ useRouter: () => ({ push: () => {}, replace: () => {}, refresh: () => {} }) }));

const odd = { a: 1 };
const strange = {
  id: "1", app: "shop", event_id: "evt_1", created_at: "2026-12-27T10:00:00Z", cut: null,
  payload: {
    event_id: "evt_1", actor: { user_id: odd, role: odd, session_age_seconds: odd },
    action_context: { service: odd, action_type: odd, resource_target: odd, details: { amount: odd, currency: odd } },
    network_context: { ip_address: odd, geo_location: { city: odd, country: odd }, client_fingerprint: { device_id: odd, user_agent: odd } },
    sentinel_analysis: { decision: odd, risk_score: odd, anomaly_vectors: odd },
  },
};
const traces = [{ id: "1", agent_role: "JUDGE", status: "COMPLETED", created_at: "2026-12-27T10:00:01Z", output: { msg: odd, verdict: odd } }];

let root: Root;
beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
  root = createRoot(document.body.appendChild(document.createElement("div")));
});
afterEach(async () => {
  await act(async () => root.unmount());
  document.body.innerHTML = "";
  vi.unstubAllGlobals();
});

const text = () => document.body.textContent;

async function openCase(answer: () => Response) {
  vi.stubGlobal("fetch", async () => answer());
  const params = Promise.resolve({ id: "evt_1" });
  await act(async () => root.render(<Suspense><InvestigationPage params={params} /></Suspense>));
  await act(async () => { await new Promise((done) => setTimeout(done, 50)); });
}

test("a case with an object where a text belongs opens and shows it", async () => {
  await openCase(() => Response.json({ log: strange, traces, review: null }));
  expect(text()).toContain("INVESTIGATION ID: evt_1");
  expect(text()).toContain('{"a":1}');
});

test("a case without anything in it opens", async () => {
  await openCase(() => Response.json({ log: { ...strange, payload: { event_id: "evt_1" } }, traces: [], review: null }));
  expect(text()).toContain("INVESTIGATION ID: evt_1");
});

test("a case that waits for a person says so, with the reason", async () => {
  const review = { outcome: "WAITS_FOR_PERSON", recommendation: null, reason: "The AI's answer could not be read" };
  await openCase(() => Response.json({ log: strange, traces, review }));
  expect(text()).toContain("Waits for a person");
  expect(text()).toContain("The AI's answer could not be read");
  expect(text()).not.toContain("The AI saw"); // it recommended nothing
});

test("a record that nobody reviewed says so, and that nothing was cleared", async () => {
  const review = { outcome: "NOT_REVIEWED", recommendation: null, reason: "Too many records of this user waited. They are one case: evt_9" };
  await openCase(() => Response.json({ log: strange, traces: [], review }));
  expect(text()).toContain("Nobody reviewed this record, and it was not cleared.");
  expect(text()).toContain("They are one case: evt_9");
  await act(async () => root.render(<LogFeed logs={[{ ...strange, review: { outcome: "NOT_REVIEWED", recommendation: null } }]} waiting={false} onWaiting={() => {}} />));
  expect(text()).toContain("NOT REVIEWED");
});

test("a record of a deleted user can be opened and shows what is left", async () => {
  const payload = { actor: { user_id: "deleted_0a1b", role: "customer" }, action_context: { action_type: "withdraw" },
    sentinel_analysis: { decision: "BLOCK", risk_score: 1, anomaly_vectors: ["mouse_jump"] } };
  await openCase(() => Response.json({ log: { ...strange, payload }, traces, review: null }));
  expect(text()).toContain("deleted_0a1b");
});

test("a recommendation is shown as one, and not as something that was done", async () => {
  await openCase(() => Response.json({ log: strange, traces, review: { outcome: "RECOMMENDED", recommendation: "ALLOW", reason: "fine" } }));
  expect(text()).toContain("The AI recommends ALLOW");
  expect(text()).toContain("changed nothing");
  expect(text()).toContain("The AI saw no free text, such as a note or the recipient");
});

test("a step shows what the model gets, line by line", async () => {
  const sent = "The rules.\n\n<record>\n{\"amount\": 1}\n</record>";
  const node = { id: "n", position: { x: 0, y: 0 }, data: { role: "judge", status: "THINKING", fullOutput: { msg: "Deliberating...", for_the_model: sent } } };
  await act(async () => root.render(<InspectorPanel selectedNode={node} onClose={() => {}} />));
  expect(text()).toContain("What the model gets");
  expect([...document.querySelectorAll("pre")].map((block) => block.textContent)).toContain(sent);
  expect(document.querySelector("record")).toBeNull();
});

test("a case shown in part says so", async () => {
  await openCase(() => Response.json({ log: { ...strange, cut: { characters: 3_000_000, start: "{" } }, traces, review: null }));
  expect(text()).toContain("too large to show whole");
});

test("a case that doesn't exist says so instead of loading forever", async () => {
  await openCase(() => Response.json({ error: "No such record" }, { status: 404 }));
  expect(text()).toContain("No record has the ID evt_1");
});

test("the feed draws a strange record", async () => {
  // @ts-expect-error: on purpose not what the type says
  await act(async () => root.render(<LogFeed logs={[{ ...strange, review: { outcome: "WAITS_FOR_PERSON" } }]} waiting={false} onWaiting={() => {}} />));
  expect(text()).toContain('{"a":1}');
  expect(text()).toContain("WAITS FOR A PERSON");
});

test("the error page says what to do", async () => {
  await act(async () => root.render(<ErrorPage error={new Error("private detail")} reset={() => {}} />));
  expect(text()).toContain("This page can't be shown");
  expect(text()).not.toContain("private detail");
  expect(document.querySelector("a[href='/']")).not.toBeNull();
});

test("the waiting list says how many cases it leaves out", async () => {
  await act(async () => root.render(<LogFeed logs={[{ ...strange, total: 32 }]} waiting={true} onWaiting={() => {}} />));
  expect(document.body.textContent).toContain("1 of 32, blocks first");
});
