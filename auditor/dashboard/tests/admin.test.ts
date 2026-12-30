// The admin's screens for apps, keys, limits and settings (issue 58: FR-001, system spec FR-033, D-083, D-085).
import { createHash } from "node:crypto";
import { afterEach, beforeAll, beforeEach, describe, expect, test, vi } from "vitest";
import { analyst, login, owner, request, SITE } from "./helpers";
import { GET as getApps, POST as postApp } from "@/app/api/apps/route";
import { GET as getApp } from "@/app/api/apps/[app]/route";
import { POST as postKey } from "@/app/api/apps/[app]/keys/route";
import { POST as postRevoke } from "@/app/api/apps/[app]/keys/[key]/revoke/route";
import { POST as postLimits } from "@/app/api/apps/[app]/limits/route";
import { POST as postSettings } from "@/app/api/apps/[app]/settings/route";
import { pool } from "@/lib/database";
import { EXAMPLE, STRICTNESS, withStrictness } from "@/lib/settings";

const ANNA = "anna.apps@example.com", BEN = "ben.apps@example.com", VIEWER = "viewer.apps@example.com";
let anna = "", ben = "", viewer = "";

type Headers = Record<string, string>;
const post = (path: string, body: unknown, cookie: string, headers: Headers) => {
  const sent = request(`/api/apps${path}`, cookie, { method: "POST", body: typeof body === "string" ? body : JSON.stringify(body) });
  for (const [name, value] of Object.entries(headers)) sent.headers.set(name, value);
  return sent;
};
const of = <T,>(params: T) => ({ params: Promise.resolve(params) });
const add = (app: unknown, cookie = anna, headers: Headers = {}) => postApp(post("", { app }, cookie, headers));
const addKey = (app: string, test = false, cookie = anna, headers: Headers = {}) => postKey(post(`/${app}/keys`, { test }, cookie, headers), of({ app }));
const revoke = (app: string, key: string | number, cookie = anna, headers: Headers = {}) =>
  postRevoke(post(`/${app}/keys/${key}/revoke`, {}, cookie, headers), of({ app, key: String(key) }));
const limit = (app: string, limits: unknown, cookie = anna, headers: Headers = {}) => postLimits(post(`/${app}/limits`, limits, cookie, headers), of({ app }));
const save = (app: string, settings: unknown, based_on: unknown = null, cookie = anna, headers: Headers = {}) =>
  postSettings(post(`/${app}/settings`, { settings, based_on }, cookie, headers), of({ app }));
const show = async (app: string, cookie = anna) => (await getApp(request(`/api/apps/${app}`, cookie), of({ app }))).json();

const PAY = { strictness: "normal", without_answer: "hold", proofs: ["code"] };
/** Everything the three tables of apps hold, and what was written down about changes. */
const everything = async () => (await owner.query("SELECT to_jsonb(a)::text AS row FROM engine.apps a UNION ALL SELECT to_jsonb(k)::text FROM engine.app_keys k "
  + "UNION ALL SELECT to_jsonb(s)::text FROM engine.app_settings s UNION ALL SELECT to_jsonb(c)::text FROM dashboard.app_changes c ORDER BY 1")).rows.map((r) => r.row);

const passwords: Record<string, string> = {};
beforeAll(async () => {
  for (const [email, role] of [[ANNA, "admin"], [BEN, "admin"], [VIEWER, "viewer"]]) passwords[email] = await analyst(email, role);
});
beforeEach(async () => {
  await owner.query("TRUNCATE dashboard.sessions");
  await owner.query("DELETE FROM engine.app_settings; DELETE FROM engine.app_keys; DELETE FROM engine.apps WHERE app <> 'first'; DELETE FROM dashboard.app_changes");
  [anna, ben, viewer] = await Promise.all([ANNA, BEN, VIEWER].map((email) => login(email, passwords[email])));
});
afterEach(() => vi.restoreAllMocks());

describe("a new app", () => {
  test("gets a key that is shown once and never again", async () => {
    const logged = ["log", "info", "warn", "error"].map((name) => vi.spyOn(console, name as "log"));
    const answer = await add("shop");
    expect(answer.status).toBe(200);
    expect(answer.headers.get("cache-control")).toBe("no-store");
    const { key, number } = await answer.json();
    expect(key).toMatch(/^sentinel_[\w-]{43}$/);
    const { rows } = await owner.query("SELECT id::int, app, key_hash, test, revoked_at FROM engine.app_keys");
    expect(rows).toEqual([{ id: number, app: "shop", key_hash: createHash("sha256").update(key).digest(), test: false, revoked_at: null }]);

    const later = JSON.stringify([await show("shop"), await (await getApps(request("/api/apps", anna))).json()]);
    expect(later).toContain("shop");
    for (const place of [later, JSON.stringify(await everything()), JSON.stringify(logged.map((l) => l.mock.calls))]) {
      expect(place).not.toContain(key);
    }
    expect(later).not.toContain(rows[0].key_hash.toString("hex")); // nor its hash
  });

  test.each([["shop", 409, "exists"], ["Bad Name", 422, "bad_name"], ["a:b", 422, "bad_name"], ["x".repeat(41), 422, "bad_name"], ["", 422, "bad_name"],
    [null, 422, "bad_name"], ["a\0b", 422, "bad_value"], [{ a: 1 }, 422, "bad_name"]])("%j is refused with a reason, and nothing is left of it", async (name, status, error) => {
    await add("shop");
    const before = await everything();
    const answer = await add(name);
    expect([answer.status, (await answer.json()).error]).toEqual([status, error]);
    expect(await everything()).toEqual(before);
  });

  test("two people who add the same name: one gets it", async () => {
    const answers = await Promise.all([add("shop"), add("shop", ben)]);
    expect(answers.map((a) => a.status).sort()).toEqual([200, 409]);
    expect((await show("shop")).keys).toHaveLength(1);
  });
});

describe("keys", () => {
  test("a second one works beside the first, and a revoked one is marked for good", async () => {
    const first = await (await add("shop")).json(), second = await (await addKey("shop")).json();
    expect(first.key).not.toBe(second.key);
    expect((await revoke("shop", first.number, ben)).status).toBe(200);
    const { keys } = await show("shop");
    expect(keys.map((k: { id: number; revoked_at: string | null }) => [k.id, k.revoked_at !== null])).toEqual([[first.number, true], [second.number, false]]);
    const again = await revoke("shop", first.number);
    expect([again.status, (await again.json()).error]).toEqual([409, "revoked_before"]);
    expect((await show("shop")).keys).toEqual(keys); // the first time stays
  });

  test("a key for tests looks like one", async () => {
    await add("shop");
    const { key, number } = await (await addKey("shop", true)).json();
    expect(key).toMatch(/^sentinel_test_[\w-]{43}$/);
    expect((await show("shop")).keys.find((k: { id: number }) => k.id === number).test).toBe(true);
  });

  test("a key is revoked only under its own app", async () => {
    const { number } = await (await add("shop")).json();
    await add("bank");
    const before = await everything();
    for (const [app, key, status] of [["bank", number, 404], ["nobody", number, 404], ["shop", 999_999, 404], ["shop", "x", 422], ["shop", "9".repeat(30), 422]] as const) {
      expect((await revoke(app, key)).status).toBe(status);
    }
    expect((await addKey("nobody")).status).toBe(404);
    expect(await everything()).toEqual(before);
  });
});

describe("limits", () => {
  test("change one by one, and the others stay", async () => {
    await add("shop");
    expect((await limit("shop", { questions: 7 })).status).toBe(200);
    expect((await limit("shop", { behaviour: 1, sessions: 2 }, ben)).status).toBe(200);
    expect((await show("shop")).limits).toEqual({ behaviour: 1, questions: 7, sessions: 2 });
  });

  test.each([[{ questions: 0 }, "bad_limit"], [{ questions: -1 }, "bad_limit"], [{ questions: 1.5 }, "bad_value"], [{ questions: "many" }, "bad_value"], [{ questions: 2 ** 31 }, "bad_value"],
    [{ questions: 9, sessions: 0 }, "bad_limit"], [{}, "no_limit"], [null, "no_limit"], [[], "no_limit"], ["nonsense", "no_limit"]])("%j is refused with a reason and changes nothing", async (limits, error) => {
    await add("shop");
    const before = await everything();
    const answer = await limit("shop", limits);
    expect([answer.status, (await answer.json()).error]).toEqual([422, error]);
    expect(await everything()).toEqual(before);
  });

  test("not for an app that isn't there", async () => expect((await limit("nobody", { questions: 1 })).status).toBe(404));
});

describe("settings", () => {
  test("get a number, and the old ones stay", async () => {
    await add("shop");
    expect((await show("shop")).settings).toBeNull();
    expect(await (await save("shop", { actions: { pay: PAY } })).json()).toEqual({ result: "saved", number: 1 });
    const strict = { actions: { pay: { ...PAY, strictness: "strict" } } };
    expect(await (await save("shop", strict, 1)).json()).toEqual({ result: "saved", number: 2 });
    expect((await show("shop")).settings).toMatchObject({ number: 2, settings: strict });
    expect((await owner.query("SELECT settings #>> '{actions,pay,strictness}' AS s FROM engine.app_settings ORDER BY number")).rows).toEqual([{ s: "normal" }, { s: "strict" }]);
  });

  test("the example the page starts with is accepted, and so is each strictness it offers", async () => {
    await add("shop");
    expect((await save("shop", EXAMPLE)).status).toBe(200);
    let number = 1;
    for (const strictness of STRICTNESS) expect((await save("shop", { actions: { pay: { ...PAY, strictness } } }, number++)).status).toBe(200);
  });

  test.each([[{}, "actions"], [null, "actions"], [{ actions: { pay: { ...PAY, strictness: "hard" } } }, "strictness"], [{ actions: { pay: { ...PAY, proofs: [] } } }, "proofs"],
    [{ actions: { Login: PAY } }, "login"], [{ actions: { pay: { ...PAY, more: 1 } } }, "pay"]])("%j is refused with the database's own words, and not kept", async (settings, says) => {
    await add("shop");
    await save("shop", { actions: { pay: PAY } });
    const before = await everything();
    const answer = await save("shop", settings, 1);
    const { error, problem } = await answer.json();
    expect([answer.status, error]).toEqual([422, "wrong_settings"]);
    expect(problem).toContain(says);
    expect(await everything()).toEqual(before);
  });

  test("a character that can't be saved is no crash", async () => {
    await add("shop");
    expect((await save("shop", { actions: { "a\0": PAY } })).status).toBe(422);
  });

  // The list of settings is only in the database: one that comes later needs no change here
  test("the dashboard has no list of its own", async () => {
    const { rows: [{ code }] } = await owner.query("SELECT pg_get_functiondef('engine.settings_problem(jsonb)'::regprocedure) AS code");
    await owner.query("CREATE OR REPLACE FUNCTION engine.settings_problem(given jsonb) RETURNS text LANGUAGE sql IMMUTABLE AS "
      + "$$ SELECT CASE WHEN given #>> '{actions,pay,later}' IS DISTINCT FROM 'true' THEN 'later is missing' END $$");
    try {
      await add("shop");
      const settings = { actions: { pay: { ...PAY, later: true } } };
      expect((await save("shop", settings)).status).toBe(200);
      expect((await show("shop")).settings.settings).toEqual(settings);
      expect((await (await save("shop", { actions: { pay: PAY } }, 1)).json()).problem).toBe("later is missing");
    } finally {
      await owner.query("DELETE FROM engine.app_settings");
      await owner.query(code);
    }
  });

  // Built side by side with the screens (issue 57), so it is tried here with the database's real rule
  test("the typed sentence is shown and kept, also when the strictness changes, and refused where it could do harm (issue 74)", async () => {
    await add("shop");
    const language = { strictness: "relaxed", without_answer: "go_on", proofs: ["code"], sentence: true };
    const settings = { actions: { pay: PAY, "change language": language } };
    expect((await save("shop", settings)).status).toBe(200);
    expect((await show("shop")).settings.settings).toEqual(settings);

    const normal = withStrictness((await show("shop")).settings.settings, "change language", "normal"); // what the menu does
    expect((await save("shop", normal, 1)).status).toBe(200);
    expect((await show("shop")).settings.settings).toEqual({ actions: { pay: PAY, "change language": { ...language, strictness: "normal" } } });

    for (const [wrong, says] of [
      [withStrictness(normal, "change language", "strict"), "strictness not strict"],
      [{ actions: { withdraw: language } }, "withdraw"],
      [{ actions: { pay: { ...PAY, sentence: true } } }, "go_on"],
    ] as const) {
      const answer = await save("shop", wrong, 2);
      expect(answer.status).toBe(422);
      expect((await answer.json()).problem).toContain(says);
    }
    expect((await show("shop")).settings.number).toBe(2);
  });

  test("whoever started from older settings doesn't undo what somebody else saved", async () => {
    await add("shop");
    await save("shop", { actions: { pay: PAY } });
    const answers = await Promise.all([save("shop", { actions: { a: PAY } }, 1), save("shop", { actions: { b: PAY } }, 1, ben)]);
    expect(answers.map((a) => a.status).sort()).toEqual([200, 409]);
    const late = await save("shop", { actions: { c: PAY } });
    expect([late.status, (await late.json()).error]).toEqual([409, "changed_before"]);
    expect((await show("shop")).settings.number).toBe(2);
  });

  test("not for an app that isn't there", async () => expect((await save("nobody", { actions: { pay: PAY } })).status).toBe(404));
});

test("every change says who made it and when", async () => {
  const { number } = await (await add("shop")).json();
  const { number: forTests } = await (await addKey("shop", true, ben)).json();
  await limit("shop", { questions: 7 });
  await save("shop", { actions: { pay: PAY } }, null, ben);
  await revoke("shop", number);
  await owner.query("SELECT engine.set_limits('shop', NULL, 8, NULL)"); // as the command on the server does: no person is known
  await owner.query("SELECT engine.set_limits('shop', NULL, 8, NULL)"); // no change
  const { changes } = await show("shop");
  expect(changes.map((c: { what: string; analyst: string | null; details: object }) => [c.what, c.analyst, c.details])).toEqual([
    ["limits", null, { questions: [7, 8] }],
    ["key_revoked", ANNA, { key: number }],
    ["settings", BEN, { number: 1 }],
    ["limits", ANNA, { questions: [50, 7] }],
    ["key_added", BEN, { key: forTests, test: true }],
    ["key_added", ANNA, { key: number, test: false }],
    ["app_added", ANNA, {}],
  ]);
  for (const { at } of changes) expect(Math.abs(Date.now() - Date.parse(at))).toBeLessThan(60_000);
  expect((await show("first")).changes).toEqual([]); // of its own app only
});

const CHANGES: [string, (cookie: string, headers?: Headers) => Promise<Response>][] = [
  ["add an app", (cookie, headers) => add("bank", cookie, headers)],
  ["make a key", (cookie, headers) => addKey("shop", false, cookie, headers)],
  ["revoke a key", async (cookie, headers) => revoke("shop", (await owner.query("SELECT id FROM engine.app_keys")).rows[0].id, cookie, headers)],
  ["change limits", (cookie, headers) => limit("shop", { questions: 1 }, cookie, headers)],
  ["save settings", (cookie, headers) => save("shop", { actions: { pay: PAY } }, null, cookie, headers)],
];

describe.each(CHANGES)("to %s", (_, change) => {
  let before: string[];
  beforeEach(async () => {
    await add("shop");
    before = await everything();
  });
  afterEach(async () => expect(await everything()).toEqual(before));

  test("takes an admin who is logged in", async () => {
    expect((await change("")).status).toBe(401);
    expect((await change(viewer)).status).toBe(403);
  });

  test("another website can't send it in the admin's name", async () => {
    for (const origin of ["https://evil.example", "http://127.0.0.1:9999", "null", ""]) expect((await change(anna, { origin })).status).toBe(403);
  });
});

test("a viewer and a stranger see no app", async () => {
  for (const [cookie, status] of [["", 401], [viewer, 403]] as const) {
    expect((await getApps(request("/api/apps", cookie))).status).toBe(status);
    expect((await getApp(request("/api/apps/first", cookie), of({ app: "first" }))).status).toBe(status);
  }
});

test("an app that isn't there is a 404", async () => {
  for (const app of ["nobody", "A b", "a\0"]) expect([404, 422]).toContain((await getApp(request("/api/apps/x", anna), of({ app }))).status);
});

describe("the database asks for the admin's login itself (D-086)", () => {
  const CALLS = [
    "dashboard.list_apps($1)", "dashboard.show_app($1, 'shop')", "dashboard.add_app($1, 'bank', sha256('x'))", "dashboard.add_key($1, 'shop', sha256('x'), false)",
    "dashboard.revoke_key($1, 'shop', (SELECT $2::bigint))", "dashboard.set_limits($1, 'shop', 1, 1, 1)",
    `dashboard.save_settings($1, 'shop', '${JSON.stringify({ actions: { pay: PAY } })}', NULL)`,
  ];
  const ask = async (call: string, token: string | null, key: number) =>
    (await pool.query(`SELECT ${call} AS answer`, call.includes("$2") ? [token, key] : [token])).rows[0].answer;

  test.each([
    ["has ended", "UPDATE dashboard.sessions SET expires_at = now() - interval '1 second'"],
    ["was closed", "DELETE FROM dashboard.sessions"],
    ["belongs to somebody who is no longer an admin", `UPDATE dashboard.users SET role = 'viewer' WHERE email = '${ANNA}'`],
  ])("a login that %s does nothing", async (_, end) => {
    const { number } = await (await add("shop")).json();
    const { token } = (await owner.query("SELECT token FROM dashboard.sessions JOIN dashboard.users u ON u.id = user_id WHERE email = $1", [ANNA])).rows[0];
    const before = await everything();
    try {
      await owner.query(end);
      for (const call of CALLS) for (const login of [token, "", null]) expect(await ask(call, login, number), call).toEqual({ result: "no_login" });
      expect(await everything()).toEqual(before);
    } finally {
      await owner.query("UPDATE dashboard.users SET role = 'admin' WHERE email = $1", [ANNA]);
    }
    expect((await ask(CALLS[0], token, number)).result).toBe(end.startsWith("UPDATE dashboard.users") ? "ok" : "no_login"); // the control
  });

  test("the dashboard's own database login reads and changes no table of apps, and can't write down a change", async () => {
    for (const table of ["engine.apps", "engine.app_keys", "engine.app_settings", "dashboard.app_changes"]) {
      for (const sql of [`SELECT FROM ${table}`, `DELETE FROM ${table}`, `INSERT INTO ${table} DEFAULT VALUES`, `UPDATE ${table} SET app = 'x'`]) {
        await expect(pool.query(sql), sql).rejects.toThrow(/permission denied/);
      }
    }
  });
});

test("the address where the login works, does", async () => expect((await add("shop", anna, { origin: SITE })).status).toBe(200));

describe("too much at once is refused with a reason, and changes nothing (review of PR 69)", () => {
  const nested = (levels: number) => `{"settings":${"[".repeat(levels)}${"]".repeat(levels)},"based_on":null}`;
  const many = (actions: number) => JSON.stringify({ settings: { actions: Object.fromEntries(Array.from({ length: actions }, (_, i) => [`a${i}`, PAY])) }, based_on: null });
  const send = (body: string) => postSettings(post("/shop/settings", body, anna, {}), of({ app: "shop" }));

  test.each([["100 levels", nested(100), "wrong_settings"], ["5,000 levels", nested(5_000), "too_large"], ["45,000 levels", nested(45_000), "too_large"], ["20,000 actions", many(20_000), "too_large"]])(
    "%s", async (_, body, error) => {
      await add("shop");
      const before = await everything();
      const answer = await send(body);
      expect([answer.status, (await answer.json()).error]).toEqual([422, error]);
      expect(await everything()).toEqual(before);
    });

  test("the most actions that fit are saved, well within the 5 seconds a statement may take", async () => {
    await add("shop");
    const body = many(1_200);
    expect(body.length).toBeGreaterThan(80_000);
    const began = Date.now();
    expect((await send(body)).status).toBe(200);
    expect(Date.now() - began).toBeLessThan(2_500);
  });

  test("a very large body isn't read to its end", async () => {
    let sent = 0;
    const body = new ReadableStream({ pull(to) { if (sent++ < 480) to.enqueue(new Uint8Array(65_536).fill(32)); else to.close(); } }); // 30 MB
    const answer = await postApp(new Request(`${SITE}/api/apps`, { method: "POST", headers: { cookie: anna, origin: SITE }, body, duplex: "half" } as RequestInit));
    expect([answer.status, (await answer.json()).error]).toEqual([422, "too_large"]);
    expect(sent).toBeLessThan(10);
    expect(answer.headers.get("connection")).toBe("close"); // else the browser's next request waits behind the part that nobody reads
    expect((await add("Bad Name")).headers.get("connection")).toBeNull(); // the body was read, so the connection can be used again
  });
});
