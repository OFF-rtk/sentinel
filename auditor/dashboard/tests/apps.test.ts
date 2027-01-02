// Records, steps and results of two apps are never mixed (issue 44, FR-003).
import { beforeAll, expect, test } from "vitest";
import { addRecord, addReview, analyst, login, owner, request } from "./helpers";
import { GET as getLogs } from "@/app/api/logs/route";
import { GET as getCase } from "@/app/api/logs/[id]/route";

let admin = "";
const feed = async (query = "") => (await getLogs(request(`/api/logs${query}`, admin))).json();
const open = async (id: string) => (await getCase(request(`/api/logs/${id}`, admin), { params: Promise.resolve({ id }) })).json();
const step = (event: string, app: string) => owner.query(
  "INSERT INTO auditor.agent_traces (app, event_id, agent_role, status, output) VALUES ($1, $2, 'JUDGE', 'COMPLETED', '{}')", [app, event]);

beforeAll(async () => {
  admin = await login("apps@example.com", await analyst("apps@example.com", "admin"));
  await owner.query("TRUNCATE engine.audit_logs, engine.blocks, auditor.review_queue, auditor.reviews, auditor.agent_traces");
  await addRecord("evt_shop", "2026-03-01T00:00:00Z", "shop");
  await addRecord("evt_bank", "2026-03-02T00:00:00Z", "bank");
  await addReview("evt_shop", "WAITS_FOR_PERSON", null, "BLOCK", "shop");
  await step("evt_shop", "shop");
});

test("one admin sees the records of all apps, each with its app", async () => {
  expect((await feed()).map((l: { app: string; event_id: string }) => [l.app, l.event_id])).toEqual([["bank", "evt_bank"], ["shop", "evt_shop"]]);
  expect(await feed("?waiting=1")).toMatchObject([{ app: "shop", event_id: "evt_shop", total: 1 }]);
  expect((await open("evt_shop"))).toMatchObject({ log: { app: "shop" }, traces: [{ agent_role: "JUDGE" }], review: { outcome: "WAITS_FOR_PERSON" } });
});

test("a step or a result under another app is not shown with a record", async () => {
  await step("evt_bank", "shop");
  await addReview("evt_bank", "WAITS_FOR_PERSON", null, "BLOCK", "shop");
  expect(await open("evt_bank")).toMatchObject({ log: { app: "bank" }, traces: [], review: null });
  expect((await feed())[0]).toMatchObject({ app: "bank", review: null });
  expect(await feed("?waiting=1")).toHaveLength(1);
});
