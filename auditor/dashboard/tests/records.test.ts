// Every stored record can be opened, whatever it contains, and the feed stays small (FR-021, PRIV-30).
import { afterAll, beforeAll, expect, test } from "vitest";
import { addPayload, addReview, analyst, login, owner, request } from "./helpers";
import { GET as getLogs } from "@/app/api/logs/route";
import { GET as getCase } from "@/app/api/logs/[id]/route";

let admin = "";
const logs = async (query = "") => getLogs(request(`/api/logs${query}`, admin));
const open = async (id: string) => getCase(request(`/api/logs/${id}`, admin), { params: Promise.resolve({ id }) });

// The files share one database, and feed.test.ts counts on its own records being the newest
const empty = () => owner.query("TRUNCATE engine.audit_logs, engine.blocks, auditor.review_queue, auditor.reviews");
afterAll(empty);
beforeAll(async () => {
  await empty();
  admin = await login("admin4@example.com", await analyst("admin4@example.com", "admin"));
});

test("the feed sends summaries, not whole records", async () => {
  for (let i = 0; i < 25; i++) {
    await addPayload(`evt_big_${i}`, {
      actor: { user_id: "u".repeat(100_000), role: "seller" },
      action_context: { action_type: "withdraw", details: { note: "x".repeat(200_000) } },
      network_context: { ip_address: "203.0.113.5", geo_location: { country: "GB", city: "London", lat: 51.5, lng: -0.1 } },
      sentinel_analysis: { decision: "BLOCK", risk_score: 0.9, anomaly_vectors: Array(500).fill("y".repeat(1000)) },
    });
  }
  const text = await (await logs()).text();
  expect(text.length).toBeLessThan(150_000);
  const [first] = JSON.parse(text);
  expect(first.payload).toMatchObject({
    action_context: { action_type: "withdraw" },
    network_context: { geo_location: { country: "GB", city: "London", lat: 51.5, lng: -0.1 } },
    sentinel_analysis: { decision: "BLOCK", risk_score: 0.9 },
  });
  expect(text).not.toContain("note");
});

test("strange values become text or are left out", async () => {
  await addPayload("evt_strange", {
    actor: { user_id: { a: 1 } }, action_context: { action_type: 7 }, network_context: "none",
    sentinel_analysis: { risk_score: "high", anomaly_vectors: { b: 2 } },
  }, "2026-02-02T00:00:00Z");
  await addPayload("evt_empty", { actor: null }, "2026-02-02T00:00:01Z");
  const [empty, strange] = await (await logs()).json();
  expect(empty.event_id).toBe("evt_empty");
  expect(strange.payload.actor.user_id).toBe('{"a": 1}');
  expect(strange.payload.action_context.action_type).toBe("7");
  expect(strange.payload.sentinel_analysis).toMatchObject({ risk_score: null, anomaly_vectors: [] });
});

test("a normal case is whole", async () => {
  await addPayload("evt_whole", { action_context: { details: { note: "every detail" } } });
  const answer = await (await open("evt_whole")).json();
  expect(answer.log.payload.action_context.details.note).toBe("every detail");
  expect(answer.log.cut).toBeNull();
});

test("a huge case opens, in part, and says so", async () => {
  await addPayload("evt_huge", { actor: { user_id: "maker" }, action_context: { details: { note: "z".repeat(3_000_000) } } });
  const response = await open("evt_huge");
  const text = await response.text();
  expect(response.status).toBe(200);
  expect(text.length).toBeLessThan(100_000);
  const { log } = JSON.parse(text);
  expect(log.payload.actor.user_id).toBe("maker");
  expect(log.cut.characters).toBeGreaterThan(3_000_000);
  expect(log.cut.start).toContain("zzzz");
});

test("the result of a review is in the feed and in the case", async () => {
  await addPayload("evt_waits", {}, "2026-02-03T00:00:00Z");
  await addPayload("evt_done", {}, "2026-02-03T00:00:01Z");
  await addPayload("evt_none", {}, "2026-02-03T00:00:02Z");
  await addReview("evt_waits", "WAITS_FOR_PERSON");
  await addReview("evt_done", "RECOMMENDED", "BLOCK");
  const [none, done, waits] = await (await logs()).json();
  expect([none.review, done.review.recommendation, waits.review.outcome]).toEqual([null, "BLOCK", "WAITS_FOR_PERSON"]);
  expect((await (await open("evt_waits")).json()).review).toMatchObject({ outcome: "WAITS_FOR_PERSON", reason: "a reason" });
  expect((await (await open("evt_none")).json()).review).toBeNull();
});

test("the cases that wait for a person can be listed alone, also behind newer records", async () => {
  await addPayload("evt_old", {}, "2020-01-01T00:00:00Z");
  await addReview("evt_old", "WAITS_FOR_PERSON");
  const all = (await (await logs()).json()).map((l: { event_id: string }) => l.event_id);
  const waiting = (await (await logs("?waiting=1")).json()).map((l: { event_id: string }) => l.event_id);
  expect(all).not.toContain("evt_old");
  expect(waiting).toEqual(["evt_waits", "evt_old"]);
});

test("a waiting block is not pushed out of the list by newer cases, and the total is told", async () => {
  await empty();
  const wait = async (id: string, engine: string, createdAt: string) => {
    await addPayload(id, {}, createdAt);
    await addReview(id, "WAITS_FOR_PERSON", null, engine);
  };
  await wait("evt_old_block", "BLOCK", "2026-02-01T00:00:00Z");
  await wait("evt_new_block", "BLOCK", "2026-02-01T00:00:01Z");
  for (let i = 10; i < 40; i++) await wait(`evt_challenge_${i}`, "CHALLENGE", `2026-02-02T00:00:${i}Z`);
  await addReview("evt_record_is_gone", "WAITS_FOR_PERSON", null, "BLOCK"); // can't be opened, so it doesn't count
  const list = await (await logs("?waiting=1")).json();
  expect(list).toHaveLength(25);
  expect(list.slice(0, 3).map((l: { event_id: string }) => l.event_id)).toEqual(["evt_new_block", "evt_old_block", "evt_challenge_39"]);
  expect(list[0].total).toBe(32);
});
