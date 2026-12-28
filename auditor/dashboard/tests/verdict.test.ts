// A person has the last word: a verdict, "lift this block", and who looked (issue 54: FR-016, SC-008, US5, D-086).
import { beforeAll, beforeEach, describe, expect, test } from "vitest";
import { addRecord, addReview, analyst, login, owner, request, SITE } from "./helpers";
import { GET as getCase } from "@/app/api/logs/[id]/route";
import { POST as postLift } from "@/app/api/logs/[id]/lift/route";
import { POST as postVerdict } from "@/app/api/logs/[id]/verdict/route";
import { GET as getLogs } from "@/app/api/logs/route";

const ANNA = "anna.admin@example.com", BEN = "ben.admin@example.com", VIEWER = "only.looks@example.com";
let anna = "", ben = "", viewer = "";

type Route = (request: Request, context: { params: Promise<{ id: string }> }) => Promise<Response>;
const send = (route: Route, path: string) => (id: string, body: unknown, cookie = anna, headers: Record<string, string> = {}) => {
  const sent = request(`/api/logs/${id}/${path}`, cookie, { method: "POST", body: JSON.stringify(body) });
  for (const [name, value] of Object.entries(headers)) sent.headers.set(name, value);
  return route(sent, { params: Promise.resolve({ id }) });
};
const lift = send(postLift, "lift"), judge = send(postVerdict, "verdict");
const open = async (id: string, cookie = anna) => (await getCase(request(`/api/logs/${id}`, cookie), { params: Promise.resolve({ id }) })).json();

/** A record with its block, as the engine saves them. */
async function addBlock(event: string, app = "first", began = "now()") {
  await addRecord(event, "2026-05-01T00:00:00Z", app);
  await owner.query("UPDATE engine.audit_logs SET created_at = now(), payload = payload || $2 WHERE event_id = $1",
    [event, { actor: { session_id: `ses_${event}` }, sentinel_analysis: { decision: "BLOCK", risk_score: 1 } }]);
  await owner.query("INSERT INTO engine.blocks (app, event_id, session_id, user_id, device_id, reason, created_at, ends_at) "
    + `VALUES ($1, $2, $3, 'maker', 'laptop', 'robot_mouse', ${began}, ${began} + interval '1 hour')`, [app, event, `ses_${event}`]);
}
const liftedAt = async (event: string) => (await owner.query("SELECT lifted_at FROM engine.blocks WHERE event_id = $1", [event])).rows[0].lifted_at;
const count = async (table: string) => (await owner.query(`SELECT count(*)::int AS n FROM dashboard.${table}`)).rows[0].n;

const passwords: Record<string, string> = {};
beforeAll(async () => {
  for (const [email, role] of [[ANNA, "admin"], [BEN, "admin"], [VIEWER, "viewer"]]) passwords[email] = await analyst(email, role);
});
beforeEach(async () => {
  await owner.query("TRUNCATE engine.audit_logs, engine.blocks, auditor.review_queue, auditor.reviews, auditor.agent_traces, "
    + "dashboard.verdicts, dashboard.looks, dashboard.lifts, dashboard.sessions");
  [anna, ben, viewer] = await Promise.all([ANNA, BEN, VIEWER].map((email) => login(email, passwords[email])));
  await addBlock("evt_block");
});

describe("lifting a block", () => {
  test("the case says who lifted it, when and why", async () => {
    expect((await open("evt_block")).block).toMatchObject({ event_id: "evt_block", reason: "robot_mouse", lift: null, over: false });
    const answer = await lift("evt_block", { reason: "  I called the owner  " });
    expect([answer.status, await answer.json()]).toEqual([200, { result: "lifted" }]);
    expect(await liftedAt("evt_block")).not.toBeNull();
    const { block } = await open("evt_block", ben);
    expect(block.lift).toMatchObject({ analyst: ANNA, reason: "I called the owner" });
    expect(Math.abs(Date.now() - Date.parse(block.lift.at))).toBeLessThan(60_000);
  });

  test("the same block can't be lifted twice", async () => {
    const answers = await Promise.all([lift("evt_block", { reason: "first" }), lift("evt_block", { reason: "second" }, ben)]);
    expect(answers.map((a) => a.status).sort()).toEqual([200, 409]);
    const at = await liftedAt("evt_block");
    expect((await lift("evt_block", { reason: "third" })).status).toBe(409);
    expect(await liftedAt("evt_block")).toEqual(at);
    expect(await count("lifts")).toBe(1);
  });

  test.each([["nobody", () => "", 401], ["a viewer", () => viewer, 403]])("not by %s", async (_, cookie, status) => {
    expect((await lift("evt_block", { reason: "x" }, cookie())).status).toBe(status);
    expect(await liftedAt("evt_block")).toBeNull();
  });

  // The routes ask first; the database asks again, so a mistake in a route lifts nothing
  test.each([
    ["has ended", "UPDATE dashboard.sessions SET expires_at = now() - interval '1 second'"],
    ["was closed", "DELETE FROM dashboard.sessions"],
    ["belongs to somebody who is no longer an admin", `UPDATE dashboard.users SET role = 'viewer' WHERE email = '${ANNA}'`],
  ])("not with a login that %s, says the database itself", async (_, change) => {
    const { pool } = await import("@/lib/database");
    const { token } = (await owner.query("SELECT token FROM dashboard.sessions JOIN dashboard.users u ON u.id = user_id WHERE email = $1", [ANNA])).rows[0];
    const ask = async () => (await pool.query("SELECT dashboard.lift_block($1, 'evt_block', 'x') AS result", [token])).rows[0].result;
    try {
      await owner.query(change);
      expect(await ask()).toBe("no_login");
      expect((await lift("evt_block", { reason: "x" })).status).toBeGreaterThanOrEqual(401);
      expect(await liftedAt("evt_block")).toBeNull();
    } finally {
      await owner.query("UPDATE dashboard.users SET role = 'admin' WHERE email = $1", [ANNA]);
    }
  });

  test.each([[{}], [{ reason: "" }], [{ reason: " \n " }], [{ reason: 7 }], [{ reason: "x".repeat(501) }], [null], [[]]])("not without a reason: %j", async (body) => {
    expect((await lift("evt_block", body)).status).toBe(422);
    expect(await liftedAt("evt_block")).toBeNull();
  });

  test("only where there is one, and only while it has an effect", async () => {
    await addRecord("evt_allowed", "2026-05-01T00:00:00Z");
    await addBlock("evt_ended", "first", "now() - interval '2 hours'");
    await addBlock("evt_over", "first", "now() - interval '25 hours'");
    expect((await open("evt_allowed")).block).toBeNull();
    expect((await open("evt_over")).block.over).toBe(true);
    const answers = [];
    for (const id of ["evt_allowed", "evt_none", "evt_ended", "evt_over"]) answers.push((await lift(id, { reason: "x" })).status);
    expect(answers).toEqual([404, 404, 200, 409]);
  });

  test("changes no other block, and nothing the AI recommended", async () => {
    await addBlock("evt_other");
    await addReview("evt_block", "RECOMMENDED", "BLOCK", "BLOCK");
    const before = (await owner.query("SELECT * FROM auditor.reviews")).rows;
    await lift("evt_block", { reason: "x" });
    await judge("evt_block", { verdict: "ALLOW", reason: "x" });
    expect((await owner.query("SELECT * FROM auditor.reviews")).rows).toEqual(before);
    expect((await open("evt_block")).review.recommendation).toBe("BLOCK");
    expect(await liftedAt("evt_other")).toBeNull();
  });
});

describe("a verdict", () => {
  test("is saved with the person, the time and the reason, and the first one stays", async () => {
    const answer = await judge("evt_block", { verdict: "ALLOW", reason: "a real customer" });
    expect([answer.status, await answer.json()]).toEqual([200, { result: "saved" }]);
    const second = await judge("evt_block", { verdict: "BLOCK", reason: "no, a thief" }, ben);
    expect([second.status, (await second.json()).error]).toEqual([409, "judged_before"]);
    expect((await open("evt_block")).verdict).toMatchObject({ analyst: ANNA, verdict: "ALLOW", reason: "a real customer" });
    expect(await liftedAt("evt_block")).toBeNull(); // a verdict is no lift
  });

  test.each([["nobody", () => "", 401], ["a viewer", () => viewer, 403]])("not by %s", async (_, cookie, status) => {
    expect((await judge("evt_block", { verdict: "ALLOW", reason: "x" }, cookie())).status).toBe(status);
    expect(await count("verdicts")).toBe(0);
  });

  test.each([[{ verdict: "ALLOW" }], [{ verdict: "ALLOW", reason: " " }], [{ reason: "x" }], [{ verdict: "MAYBE", reason: "x" }], [null]])("refused: %j", async (body) => {
    expect((await judge("evt_block", body)).status).toBe(422);
    expect(await count("verdicts")).toBe(0);
  });

  test("not about a record that doesn't exist", async () => {
    expect((await judge("evt_none", { verdict: "ALLOW", reason: "x" })).status).toBe(404);
    expect(await count("verdicts")).toBe(0);
  });

  test("a case that a person judged no longer waits for one", async () => {
    await addReview("evt_block", "WAITS_FOR_PERSON", null, "BLOCK");
    const waiting = async () => (await getLogs(request("/api/logs?waiting=1", anna))).json();
    const newest = async () => (await getLogs(request("/api/logs", anna))).json();
    expect(await waiting()).toMatchObject([{ event_id: "evt_block", total: 1 }]);
    expect((await newest())[0].judged).toBe(false);
    await judge("evt_block", { verdict: "BLOCK", reason: "x" });
    expect(await waiting()).toEqual([]);
    expect((await newest())[0].judged).toBe(true);
  });
});

describe("who looked", () => {
  test("is recorded once while a page stays open, for each person", async () => {
    for (let i = 0; i < 4; i++) await open("evt_block"); // the page asks every 2 seconds
    const { looks } = await open("evt_block", ben);
    expect(looks.map((l: { analyst: string }) => l.analyst)).toEqual([BEN, ANNA]);
    expect(Math.abs(Date.now() - Date.parse(looks[0].at))).toBeLessThan(60_000);
  });

  test("somebody who comes back later has looked again", async () => {
    await open("evt_block");
    await owner.query("UPDATE dashboard.looks SET looked_at = looked_at - interval '31 minutes'");
    expect((await open("evt_block")).looks).toHaveLength(2);
  });

  test("whoever may not see the case has not looked, and nobody sees a case without being noted", async () => {
    await getCase(request("/api/logs/evt_block", viewer), { params: Promise.resolve({ id: "evt_block" }) });
    await getCase(request("/api/logs/evt_none", anna), { params: Promise.resolve({ id: "evt_none" }) });
    expect(await count("looks")).toBe(0);
    await owner.query("ALTER TABLE dashboard.looks ADD CONSTRAINT refused CHECK (false) NOT VALID");
    try {
      await expect(open("evt_block")).rejects.toThrow();
    } finally {
      await owner.query("ALTER TABLE dashboard.looks DROP CONSTRAINT refused");
    }
  });
});

test("every look, verdict and lift has a person, a time and a reason (SC-008)", async () => {
  await open("evt_block");
  await judge("evt_block", { verdict: "ALLOW", reason: "x" });
  await lift("evt_block", { reason: "x" });
  for (const [table, columns] of [["looks", ["analyst", "looked_at"]], ["verdicts", ["analyst", "judged_at", "reason"]], ["lifts", ["analyst", "lifted_at", "reason"]]] as const) {
    expect(await count(table)).toBe(1);
    for (const column of columns) await expect(owner.query(`UPDATE dashboard.${table} SET ${column} = NULL`)).rejects.toThrow(/null value/);
  }
});

test("a case shows only its own app's data", async () => {
  await addBlock("evt_bank", "bank");
  await judge("evt_bank", { verdict: "ALLOW", reason: "x" });
  await open("evt_bank");
  // As if another app's rows named this case, and shared its session's name
  for (const table of ["dashboard.verdicts", "dashboard.looks", "engine.blocks"]) await owner.query(`UPDATE ${table} SET app = 'shop' WHERE event_id = 'evt_bank'`);
  await owner.query("DELETE FROM dashboard.looks WHERE event_id <> 'evt_bank'");
  const { verdict, block, looks } = await open("evt_bank");
  expect([verdict, block, looks.length]).toEqual([null, null, 1]);
  expect((await owner.query("SELECT app FROM dashboard.looks ORDER BY id")).rows.map((r) => r.app)).toEqual(["shop", "bank"]);
});

test("a try during a block names the case where it can be lifted", async () => {
  await addRecord("evt_try", "2026-05-01T00:00:00Z");
  await owner.query("UPDATE engine.audit_logs SET created_at = now(), payload = payload || $1 WHERE event_id = 'evt_try'",
    [{ actor: { session_id: "ses_evt_block" }, sentinel_analysis: { decision: "BLOCK", risk_score: 1 } }]);
  expect((await open("evt_try")).block).toMatchObject({ event_id: "evt_block" });
  expect((await lift("evt_try", { reason: "x" })).status).toBe(404); // it has no block of its own
});

describe("another website can't act for an analyst", () => {
  test.each([["another site", "https://evil.example"], ["another program on this computer", "http://127.0.0.1:9999"], ["nothing", ""]])("sent by %s", async (_, origin) => {
    for (const answer of [await lift("evt_block", { reason: "x" }, anna, { origin }), await judge("evt_block", { verdict: "ALLOW", reason: "x" }, anna, { origin })]) {
      expect(answer.status).toBe(403);
    }
    expect([await liftedAt("evt_block"), await count("verdicts")]).toEqual([null, 0]);
  });

  test("the address where the login works, does", async () => {
    expect((await lift("evt_block", { reason: "x" }, anna, { origin: SITE })).status).toBe(200);
  });
});
