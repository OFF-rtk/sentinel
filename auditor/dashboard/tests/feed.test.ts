// The dashboard reads through its server, and new records and steps show up (FR-003, FR-006).
import { beforeAll, describe, expect, test } from "vitest";
import { addRecord, addReview, analyst, assign, login, owner, request } from "./helpers";
import { GET as getLogs } from "@/app/api/logs/route";
import { GET as getCase } from "@/app/api/logs/[id]/route";
import { GET as getUnreviewed } from "@/app/api/unreviewed/route";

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

/** Allowed actions that nobody looked at within 24 hours (issues 55 and 74). The hourly job of the engine really runs here. */
describe("what ended without a review", () => {
  const count = async (cookie: string) => (await (await getUnreviewed(request("/api/unreviewed", cookie))).json()).count;

  /** A record that has waited this long for the auditor. */
  async function wait(event: string, app: string, hours: number, decision = "ALLOW", signs: string[] = [], user = event) {
    await owner.query("INSERT INTO engine.audit_logs (app, event_id, payload) VALUES ($1, $2, $3)",
      [app, event, { event_id: event, actor: { user_id: user }, sentinel_analysis: { decision, risk_score: 0, anomaly_vectors: signs } }]);
    await owner.query("UPDATE auditor.review_queue SET created_at = now() - $2 * interval '1 hour' WHERE event_id = $1", [event, hours]);
  }
  async function work() {
    for (let place = "1"; place !== "0";) {
      const next = (await owner.query("SELECT engine.remove_old_data('waiting', 500, $1) AS place", [place])).rows[0].place;
      place = next ?? place;
    }
  }

  test("an admin gets the number of all apps, an analyst that of theirs, and nobody else any", async () => {
    await owner.query("INSERT INTO engine.apps (app) VALUES ('shop'), ('bank') ON CONFLICT DO NOTHING");
    const password = await analyst("count.shop@example.com", "analyst");
    await assign("count.shop@example.com", "shop");
    const ofShop = await login("count.shop@example.com", password);
    expect([await count(admin), await count(ofShop)]).toEqual([0, 0]);

    for (const [event, app] of [["evt_quiet_1", "shop"], ["evt_quiet_2", "shop"], ["evt_quiet_3", "bank"]]) await wait(event, app, 25);
    await wait("evt_young", "shop", 23);
    await wait("evt_refused", "shop", 25, "CHALLENGE"); // a person gets this one, and the one with a sign
    await wait("evt_sign", "shop", 25, "ALLOW", ["Typing: strange"]);
    await work();
    expect([await count(admin), await count(ofShop)]).toEqual([3, 2]);
    for (const [cookie, status] of [["", 401], [viewer, 403]] as const) {
      expect((await getUnreviewed(request("/api/unreviewed", cookie))).status).toBe(status);
    }
  });

  test("a flood has its own case, so it isn't counted here, and neither is what is older than 7 days", async () => {
    const before = await count(admin);
    for (let i = 0; i < 302; i++) await wait(`evt_flood_${i}`, "shop", 1, "ALLOW", [], "flooder");
    await work();
    expect((await owner.query("SELECT count(*)::int AS n FROM auditor.reviews WHERE user_id = 'flooder' AND outcome = 'NOT_REVIEWED'")).rows[0].n).toBe(1);
    await addReview("evt_other", "NOT_REVIEWED", null, "ALLOW");
    expect(await count(admin)).toBe(before);
    await owner.query("UPDATE auditor.reviews SET created_at = now() - interval '8 days' WHERE event_id = 'evt_quiet_1'");
    expect(await count(admin)).toBe(before - 1);
  });
});
