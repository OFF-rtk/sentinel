// Each app's own analysts (issue 59: system spec FR-019, D-037, D-082): they see, judge and lift only the cases of their apps.
import { readFileSync } from "node:fs";
import path from "node:path";
import { afterEach, beforeAll, beforeEach, describe, expect, test } from "vitest";
import { addRecord, addReview, analyst, assign, login, owner, request, tokenOf } from "./helpers";
import { GET as getLogs } from "@/app/api/logs/route";
import { GET as getCase } from "@/app/api/logs/[id]/route";
import { POST as postLift } from "@/app/api/logs/[id]/lift/route";
import { POST as postVerdict } from "@/app/api/logs/[id]/verdict/route";
import { asPerson } from "@/lib/access";
import { pool } from "@/lib/database";

const ADMIN = "admin.all@example.com", SARA = "sara.shop@example.com", BOTH = "both.apps@example.com", NONE = "no.app@example.com";
let admin = "", sara = "", both = "", none = "";

const feed = (cookie: string, query = "") => getLogs(request(`/api/logs${query}`, cookie));
const open = (id: string, cookie: string, param = id) => getCase(request(`/api/logs/${id}`, cookie), { params: Promise.resolve({ id: param }) });
type Route = typeof postLift;
const send = (route: Route, id: string, body: object, cookie: string, param = id) =>
  route(request(`/api/logs/${id}/x`, cookie, { method: "POST", body: JSON.stringify(body) }), { params: Promise.resolve({ id: param }) });
const lift = (id: string, cookie: string, param = id) => send(postLift, id, { reason: "x" }, cookie, param);
const judge = (id: string, cookie: string, param = id) => send(postVerdict, id, { verdict: "ALLOW", reason: "x" }, cookie, param);
const events = async (answer: Response) => (await answer.json()).map((l: { event_id: string }) => l.event_id);
const liftedAt = async (id: string) => (await owner.query("SELECT lifted_at FROM engine.blocks WHERE event_id = $1", [id])).rows[0].lifted_at;

/** A blocked case that waits for a person, with a step of its review. */
async function addCase(event: string, app: string) {
  await addRecord(event, "2026-06-01T00:00:00Z", app);
  await owner.query("UPDATE engine.audit_logs SET created_at = now(), payload = payload || $2 WHERE event_id = $1",
    [event, { actor: { session_id: `ses_${event}`, user_id: `user_of_${app}` }, sentinel_analysis: { decision: "BLOCK", risk_score: 1 } }]);
  await addReview(event, "WAITS_FOR_PERSON", null, "BLOCK", app);
  await owner.query("INSERT INTO auditor.agent_traces (app, event_id, agent_role, status, output) VALUES ($1, $2, 'JUDGE', 'COMPLETED', '{}')", [app, event]);
  await owner.query("INSERT INTO engine.blocks (app, event_id, session_id, user_id, reason, created_at, ends_at) "
    + "VALUES ($1, $2, $3, 'maker', 'strikes', now(), now() + interval '1 hour')", [app, event, `ses_${event}`]);
}

const passwords: Record<string, string> = {};
beforeAll(async () => {
  await owner.query("INSERT INTO engine.apps (app) VALUES ('shop'), ('bank') ON CONFLICT DO NOTHING");
  for (const [email, role] of [[ADMIN, "admin"], [SARA, "analyst"], [BOTH, "analyst"], [NONE, "analyst"]]) passwords[email] = await analyst(email, role);
});
beforeEach(async () => {
  await owner.query("TRUNCATE engine.audit_logs, engine.blocks, auditor.review_queue, auditor.reviews, auditor.agent_traces, "
    + "dashboard.verdicts, dashboard.looks, dashboard.lifts, dashboard.sessions, dashboard.app_analysts");
  await assign(SARA, "shop");
  await assign(BOTH, "shop", "bank");
  [admin, sara, both, none] = await Promise.all([ADMIN, SARA, BOTH, NONE].map((email) => login(email, passwords[email])));
  await addCase("evt_shop", "shop");
  await addCase("evt_bank", "bank");
});

describe("an analyst of one app", () => {
  test("gets only its cases in the feed and in the list that waits, and the total counts only those", async () => {
    await addCase("evt_bank_2", "bank");
    for (const query of ["", "?waiting=1"]) {
      const answer = await feed(sara, query);
      expect(answer.status).toBe(200);
      const text = await answer.text();
      expect(text).toContain("evt_shop");
      expect(text).not.toContain("bank");
    }
    expect((await (await feed(sara, "?waiting=1")).json())[0].total).toBe(1);
    expect((await (await feed(both, "?waiting=1")).json())[0].total).toBe(3);
    expect((await (await feed(admin, "?waiting=1")).json())[0].total).toBe(3);
  });

  test("opens, judges and lifts there, each with their own name", async () => {
    expect((await lift("evt_shop", sara)).status).toBe(200);
    expect((await judge("evt_shop", sara)).status).toBe(200);
    const shown = await (await open("evt_shop", sara)).json();
    expect(shown).toMatchObject({ traces: [{ agent_role: "JUDGE" }], review: { outcome: "WAITS_FOR_PERSON" }, verdict: { analyst: SARA }, block: { lift: { analyst: SARA } } });
    expect(shown.looks.map((l: { analyst: string }) => l.analyst)).toEqual([SARA]);
  });

  test("gets the same answer for another app's case as for one that doesn't exist, and nothing happens to it", async () => {
    for (const ask of [open, judge, lift]) {
      const [theirs, nothing] = [await ask("evt_bank", sara), await ask("evt_never", sara)];
      expect(theirs.status).toBe(404);
      expect([nothing.status, await nothing.text()]).toEqual([404, await theirs.text()]);
    }
    expect(await liftedAt("evt_bank")).toBeNull();
    expect((await owner.query("SELECT FROM dashboard.verdicts UNION ALL SELECT FROM dashboard.looks")).rowCount).toBe(0);
    expect((await lift("evt_bank", both)).status).toBe(200); // the control: an analyst of that app
  });

  test("gets no number that counts the records of all apps", async () => {
    const before = await (await feed(sara)).text(), caseBefore = await (await open("evt_shop", sara)).json();
    // The same case again, after others came in elsewhere
    await owner.query("DELETE FROM engine.blocks; DELETE FROM engine.audit_logs; DELETE FROM auditor.reviews; DELETE FROM auditor.agent_traces");
    for (let i = 0; i < 5; i++) await addCase(`evt_bank_${i}`, "bank");
    await addCase("evt_shop", "shop");
    const withoutTimes = (value: unknown) => JSON.stringify(value).replace(/\d{4}-\d\d-\d\dT[\d:.]+(Z|\+00:00)/g, "");
    expect(withoutTimes(await (await feed(sara)).json())).toBe(withoutTimes(JSON.parse(before)));
    expect(withoutTimes(await (await open("evt_shop", sara)).json())).toBe(withoutTimes(caseBefore));
  });
});

test("somebody without an app gets no data at all", async () => {
  for (const answer of [await feed(none), await feed(none, "?waiting=1"), await open("evt_shop", none), await judge("evt_shop", none), await lift("evt_shop", none)]) {
    expect(answer.status).toBe(403);
    expect(await answer.text()).not.toContain("evt_");
  }
});

describe("at the next click", () => {
  test("an app that was taken away is gone", async () => {
    expect((await open("evt_bank", both)).status).toBe(200);
    await owner.query("DELETE FROM dashboard.app_analysts WHERE app = 'bank'");
    expect(await events(await feed(both))).toEqual(["evt_shop"]);
    expect([(await open("evt_bank", both)).status, (await judge("evt_bank", both)).status, (await lift("evt_bank", both)).status]).toEqual([404, 404, 404]);
    await owner.query("DELETE FROM dashboard.app_analysts");
    expect((await feed(both)).status).toBe(403);
  });

  test("a login that was taken away is closed, and what the person did stays, with their name", async () => {
    await judge("evt_shop", sara);
    await owner.query("DELETE FROM dashboard.users WHERE email = $1", [SARA]);
    try {
      expect([(await feed(sara)).status, (await open("evt_shop", sara)).status, (await lift("evt_shop", sara)).status]).toEqual([401, 401, 401]);
      expect((await (await open("evt_shop", admin)).json()).verdict.analyst).toBe(SARA);
    } finally {
      passwords[SARA] = await analyst(SARA, "analyst");
    }
  });
});

describe("with our own filter switched off, Postgres checks it a second time", () => {
  const TABLES = ["engine.audit_logs", "engine.blocks", "auditor.reviews", "auditor.agent_traces", "dashboard.verdicts", "dashboard.looks", "dashboard.lifts"];
  const apps = async (token: string | null) => {
    const found: Record<string, string> = {};
    for (const table of TABLES) {
      const ask = `SELECT coalesce(string_agg(DISTINCT app, ',' ORDER BY app), '') AS apps FROM ${table}`;
      found[table] = (token === null ? await pool.query(ask) : await asPerson(token, (db) => db.query(ask))).rows[0].apps;
    }
    return found;
  };
  const all = (value: string) => Object.fromEntries(TABLES.map((table) => [table, value]));

  beforeEach(async () => {
    for (const id of ["evt_shop", "evt_bank"]) for (const ask of [open, judge, lift]) await ask(id, admin);
  });

  test("each table gives each person the rows of their apps", async () => {
    expect(await apps(await tokenOf(SARA))).toEqual(all("shop"));
    expect(await apps(await tokenOf(BOTH))).toEqual(all("bank,shop"));
    expect(await apps(await tokenOf(ADMIN))).toEqual(all("bank,shop"));
    expect(await apps(await tokenOf(NONE))).toEqual(all(""));
  });

  test("a query that doesn't say for whom gets nothing, also right after one that did", async () => {
    await Promise.all(Array.from({ length: 10 }, async () => apps(await tokenOf(ADMIN)))); // every connection was used
    expect(await apps(null)).toEqual(all(""));
    for (const wrong of ["", "made up", SARA]) expect(await apps(wrong)).toEqual(all(""));
  });

  test("a login that has ended sees nothing", async () => {
    const token = await tokenOf(SARA);
    await owner.query("UPDATE dashboard.sessions SET expires_at = now() - interval '1 second'");
    expect(await apps(token)).toEqual(all(""));
  });

  test("nobody writes a look or a verdict for another app, or in another name", async () => {
    await owner.query("TRUNCATE dashboard.verdicts, dashboard.looks");
    const token = await tokenOf(SARA);
    const write = (table: string, app: string, name: string) => asPerson(token, (db) => db.query(table === "looks"
      ? "INSERT INTO dashboard.looks (event_id, app, analyst) VALUES ('evt_x', $1, $2)"
      : "INSERT INTO dashboard.verdicts (event_id, app, verdict, reason, analyst) VALUES ('evt_x', $1, 'ALLOW', 'x', $2)", [app, name]));
    for (const table of ["looks", "verdicts"]) {
      await expect(write(table, "bank", SARA)).rejects.toThrow(/row-level security/);
      await expect(write(table, "shop", ADMIN)).rejects.toThrow(/row-level security/);
      await write(table, "shop", SARA);
    }
  });

  test("the function that lifts a block asks whose app it is", async () => {
    await owner.query("UPDATE engine.blocks SET lifted_at = NULL; DELETE FROM dashboard.lifts");
    const ask = async (event: string) => (await pool.query("SELECT dashboard.lift_block($1, $2, 'x') AS result", [await tokenOf(SARA), event])).rows[0].result;
    expect([await ask("evt_bank"), await ask("evt_never"), await ask("evt_shop")]).toEqual(["no_block", "no_block", "lifted"]);
    expect(await liftedAt("evt_bank")).toBeNull();
  });
});

describe("with the rules of Postgres switched off, our own filter still holds", () => {
  const RULES = "SELECT schemaname || '.' || tablename AS table, policyname AS name, qual, with_check FROM pg_policies WHERE 'sentinel_dashboard' = ANY(roles)";
  type Rule = { table: string; name: string; qual: string | null; with_check: string | null };
  let rules: Rule[] = [];
  const write = async ({ table, name, qual, with_check }: Rule) => owner.query(
    `ALTER POLICY ${name} ON ${table} ${qual === null ? "" : `USING (${qual})`} ${with_check === null ? "" : `WITH CHECK (${with_check})`}`);

  beforeEach(async () => {
    rules = (await owner.query(RULES)).rows;
    for (const rule of rules) await write({ ...rule, qual: rule.qual && "true", with_check: rule.with_check && "true" });
  });
  afterEach(async () => { for (const rule of rules) await write(rule); });

  test("the rules are really off", async () => {
    expect(rules).toHaveLength(9); // seven for reading, two for writing
    expect((await pool.query("SELECT FROM engine.audit_logs")).rowCount).toBe(2);
  });

  test("the feed, the waiting list and its total", async () => {
    expect(await events(await feed(sara))).toEqual(["evt_shop"]);
    const waiting = await (await feed(sara, "?waiting=1")).json();
    expect(waiting.map((l: { event_id: string; total: number }) => [l.event_id, l.total])).toEqual([["evt_shop", 1]]);
  });

  test("one case, a verdict and a lift", async () => {
    for (const ask of [open, judge, lift]) expect((await ask("evt_bank", sara)).status).toBe(404);
    await judge("evt_bank", admin);
    expect((await judge("evt_bank", sara)).status).toBe(404); // not "somebody judged it before you"
    expect((await owner.query("SELECT analyst FROM dashboard.verdicts")).rows).toEqual([{ analyst: ADMIN }]);
    expect(await liftedAt("evt_bank")).toBeNull();
    expect((await open("evt_shop", sara)).status).toBe(200); // the control
  });
});

test("an address that can't be stored is no case", async () => {
  for (const id of ["\0", "evt_shop\0"]) for (const ask of [open, judge, lift]) expect((await ask(encodeURIComponent(id), sara, id)).status).toBe(404);
});

test("no data route asks the database without saying for whom", () => {
  for (const file of ["route.ts", "[id]/route.ts", "[id]/verdict/route.ts", "[id]/lift/route.ts", "../unreviewed/route.ts"]) {
    expect(readFileSync(path.join(import.meta.dirname, "../app/api/logs", file), "utf8"), file).not.toContain("pool");
  }
});
