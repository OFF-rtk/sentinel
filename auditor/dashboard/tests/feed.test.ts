// The dashboard reads through its server, and new records and steps show up (FR-003, FR-006).
import { beforeAll, describe, expect, test } from "vitest";
import { addRecord, analyst, login, owner, request } from "./helpers";
import { GET as getLogs } from "@/app/api/logs/route";
import { GET as getCase } from "@/app/api/logs/[id]/route";

let admin = "", viewer = "";

const logs = (cookie: string) => getLogs(request("/api/logs", cookie));
const investigation = (id: string, cookie: string) =>
  getCase(request(`/api/logs/${id}`, cookie), { params: Promise.resolve({ id }) });

beforeAll(async () => {
  await owner.query("TRUNCATE engine.audit_logs, engine.blocks, auditor.review_queue, auditor.reviews, auditor.agent_traces"); // other files leave newer records, and the order of the files changes
  admin = await login("admin2@example.com", await analyst("admin2@example.com", "admin"));
  viewer = await login("viewer@example.com", await analyst("viewer@example.com", "viewer"));
  for (let i = 10; i < 40; i++) await addRecord(`evt_${i}`, `2026-01-01T00:00:${i}Z`);
});

describe("only an admin gets data", () => {
  test.each([["nobody", () => "", 401], ["a viewer", () => viewer, 403], ["an admin", () => admin, 200]])(
    "%s", async (_, cookie, status) => {
      for (const response of [await logs(cookie()), await investigation("evt_39", cookie())]) {
        expect(response.status).toBe(status);
        if (status !== 200) expect(await response.text()).not.toContain("evt_");
      }
    });
});

test("the feed is the newest 25 records, and a new one comes first", async () => {
  const first = await (await logs(admin)).json();
  expect(first).toHaveLength(25);
  expect(first[0]).toMatchObject({ created_at: "2026-01-01T00:00:39.000Z", payload: { event_id: "evt_39" } });
  expect(first[24].payload.event_id).toBe("evt_15");

  await addRecord("evt_new", "2026-01-02T00:00:00Z");
  expect((await (await logs(admin)).json())[0].payload.event_id).toBe("evt_new");
});

test("an investigation has the record and its steps in order, and new steps show up", async () => {
  const add = (role: string) => owner.query(
    "INSERT INTO auditor.agent_traces (app, event_id, agent_role, status, output) VALUES ('first', 'evt_20', $1, 'COMPLETED', '{}')", [role]);
  await add("TRIAGE");
  const before = await (await investigation("evt_20", admin)).json();
  expect(before.log).toMatchObject({ event_id: "evt_20", payload: { event_id: "evt_20" } });
  expect(before.traces.map((t: { agent_role: string }) => t.agent_role)).toEqual(["TRIAGE"]);

  await add("INTEL");
  const after = await (await investigation("evt_20", admin)).json();
  expect(after.traces.map((t: { agent_role: string }) => t.agent_role)).toEqual(["TRIAGE", "INTEL"]);
});

test("a record that doesn't exist is not found", async () => {
  expect((await investigation("evt_none", admin)).status).toBe(404);
});

test("answers are never kept by a cache", async () => {
  expect((await logs(admin)).headers.get("cache-control")).toContain("no-store");
});
