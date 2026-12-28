// Who may use the dashboard (issue 59): the admin invites people and assigns apps. Nobody else does, and nobody lets themselves in.
import { createHash } from "node:crypto";
import { afterEach, beforeAll, beforeEach, describe, expect, test, vi } from "vitest";
import { analyst, assign, login, owner, request, tokenOf } from "./helpers";
import { GET as getPeople, POST as postInvite } from "@/app/api/people/route";
import { POST as postApps } from "@/app/api/people/[person]/apps/route";
import { POST as postLink } from "@/app/api/people/[person]/link/route";
import { POST as postRemove } from "@/app/api/people/[person]/remove/route";
import { POST as postInvitation } from "@/app/api/invitation/route";
import { GET as getApps } from "@/app/api/apps/route";
import { GET as getApp } from "@/app/api/apps/[app]/route";
import { GET as getLogs } from "@/app/api/logs/route";
import { pool } from "@/lib/database";

const ADMIN = "admin.people@example.com", SARA = "sara.people@example.com", NEW = "new.person@example.com";
const PASSWORD = "a long enough password";
let admin = "", sara = "";

type Headers = Record<string, string>;
const post = (url: string, body: unknown, cookie: string, headers: Headers) => {
  const sent = request(url, cookie, { method: "POST", body: JSON.stringify(body) });
  for (const [name, value] of Object.entries(headers)) sent.headers.set(name, value);
  return sent;
};
const of = (person: string) => ({ params: Promise.resolve({ person }) });
const invite = (email: unknown, apps: unknown = ["shop"], cookie = admin, headers: Headers = {}) => postInvite(post("/api/people", { email, apps }, cookie, headers));
const setApp = (person: string, app: unknown, may: unknown, cookie = admin, headers: Headers = {}) => postApps(post("/api/people/x/apps", { app, may }, cookie, headers), of(person));
const newLink = (person: string, cookie = admin, headers: Headers = {}) => postLink(post("/api/people/x/link", {}, cookie, headers), of(person));
const remove = (person: string, cookie = admin, headers: Headers = {}) => postRemove(post("/api/people/x/remove", {}, cookie, headers), of(person));
const answerTo = (token: unknown, password?: unknown, headers: Headers = {}) => postInvitation(post("/api/invitation", { token, password }, "", headers));
const people = async () => (await (await getPeople(request("/api/people", admin))).json()).people as { id: string; email: string; role: string; apps: string[]; invited_until: string | null; can_log_in: boolean }[];
const idOf = async (email: string) => (await owner.query("SELECT id FROM dashboard.users WHERE email = $1", [email])).rows[0].id;
const tokenIn = (link: string) => new URL(link).hash.slice(1);
const invited = async () => tokenIn((await (await invite(NEW)).json()).link);
const everything = async () => (await owner.query("SELECT to_jsonb(u)::text AS row FROM dashboard.users u UNION ALL SELECT to_jsonb(a)::text FROM dashboard.app_analysts a "
  + "UNION ALL SELECT to_jsonb(i)::text FROM dashboard.invitations i UNION ALL SELECT to_jsonb(c)::text FROM dashboard.accounts c ORDER BY 1")).rows.map((r) => r.row);

const passwords: Record<string, string> = {};
beforeAll(async () => {
  await owner.query("INSERT INTO engine.apps (app) VALUES ('shop'), ('bank') ON CONFLICT DO NOTHING");
  for (const [email, role] of [[ADMIN, "admin"], [SARA, "analyst"]]) passwords[email] = await analyst(email, role);
});
beforeEach(async () => {
  await owner.query("DELETE FROM dashboard.sessions; DELETE FROM dashboard.app_analysts; DELETE FROM dashboard.app_changes");
  await owner.query("DELETE FROM dashboard.users WHERE email = $1", [NEW]);
  await assign(SARA, "shop");
  [admin, sara] = await Promise.all([ADMIN, SARA].map((email) => login(email, passwords[email])));
});
afterEach(() => vi.restoreAllMocks());

describe("an invitation", () => {
  test("is a link that is shown once and stored nowhere, and lets the person in with their apps", async () => {
    const logged = ["log", "info", "warn", "error"].map((name) => vi.spyOn(console, name as "log"));
    const answer = await invite(` ${NEW.toUpperCase()} `, ["shop", "bank"]);
    expect([answer.status, answer.headers.get("cache-control")]).toEqual([200, "no-store"]);
    const { link, ends_at } = await answer.json();
    expect(link).toMatch(/^http:\/\/127\.0\.0\.1:3100\/invitation#[\w-]{43}$/); // after the "#", so no server gets it with the address
    expect((Date.parse(ends_at) - Date.now()) / 3_600_000).toBeCloseTo(72, 1);
    for (const place of [JSON.stringify(await people()), JSON.stringify(await everything()), JSON.stringify(logged.map((l) => l.mock.calls))]) expect(place).not.toContain(tokenIn(link));
    expect((await owner.query("SELECT token_hash FROM dashboard.invitations")).rows[0].token_hash).toEqual(createHash("sha256").update(tokenIn(link)).digest());
    expect((await people()).find((p) => p.email === NEW)).toMatchObject({ role: "analyst", apps: ["bank", "shop"], can_log_in: false });

    expect(await (await answerTo(tokenIn(link))).json()).toMatchObject({ result: "open", email: NEW, apps: ["bank", "shop"] });
    expect((await answerTo(tokenIn(link), PASSWORD)).status).toBe(200);
    const cookie = await login(NEW, PASSWORD);
    expect((await getLogs(request("/api/logs", cookie))).status).toBe(200);
    expect((await people()).find((p) => p.email === NEW)).toMatchObject({ can_log_in: true, invited_until: null });
  });

  test("works once, also when two people use it at the same moment", async () => {
    const token = await invited();
    const answers = await Promise.all([answerTo(token, PASSWORD), answerTo(token, `${PASSWORD} 2`)]);
    expect(answers.map((a) => a.status).sort()).toEqual([200, 404]);
    for (const password of [undefined, PASSWORD]) expect((await answerTo(token, password)).status).toBe(404);
  });

  test("ends after 3 days, when the person is removed, and when there is a newer link", async () => {
    const first = await invited(), person = await idOf(NEW);
    const second = tokenIn((await (await newLink(person)).json()).link);
    expect([(await answerTo(first)).status, (await answerTo(second)).status]).toEqual([404, 200]);
    await owner.query("UPDATE dashboard.invitations SET ends_at = now() - interval '1 second'");
    expect([(await answerTo(second)).status, (await answerTo(second, PASSWORD)).status]).toEqual([404, 404]);
    const third = tokenIn((await (await newLink(person)).json()).link);
    await remove(person);
    expect((await answerTo(third, PASSWORD)).status).toBe(404);
  });

  test("never replaces a password", async () => {
    const refused = await newLink(await idOf(SARA));
    expect([refused.status, (await refused.json()).error]).toEqual([409, "has_password"]);
    const token = await invited();
    const { setPassword } = await import("./helpers");
    const password = setPassword(NEW); // the command on the server was faster
    expect((await answerTo(token, PASSWORD)).status).toBe(404);
    await expect(login(NEW, PASSWORD)).rejects.toThrow();
    await login(NEW, password);
  });

  test.each([["short"], ["x".repeat(129)], [7], [null], [""]])("isn't used up by a password that can't be: %j", async (password) => {
    const token = await invited();
    expect((await answerTo(token, password)).status).toBe(422);
    expect((await answerTo(token, PASSWORD)).status).toBe(200);
  });

  test.each([[""], ["made up"], [null], [7], [{ a: 1 }]])("%j is none", async (token) => {
    for (const password of [undefined, PASSWORD]) expect((await answerTo(token, password)).status).toBe(404);
  });

  test("a stranger can't make us read more than 100 KB", async () => {
    expect((await answerTo("x".repeat(200_000))).status).toBe(422);
  });

  test("is only taken from our own page", async () => {
    const token = await invited();
    expect((await answerTo(token, PASSWORD, { origin: "https://evil.example" })).status).toBe(403);
    expect((await answerTo(token, PASSWORD)).status).toBe(200);
  });

  test.each([["", 422, "bad_email"], ["nobody", 422, "bad_email"], ["a b@example.com", 422, "bad_email"], [`${"x".repeat(250)}@example.com`, 422, "bad_email"], [7, 422, "bad_email"],
    ["a\0@example.com", 422, "bad_value"], [SARA, 409, "known_email"], [ADMIN, 409, "known_email"]])("for %j is refused", async (email, status, error) => {
    const before = await everything();
    const answer = await invite(email);
    expect([answer.status, (await answer.json()).error]).toEqual([status, error]);
    expect(await everything()).toEqual(before);
  });

  test("for an app that isn't there leaves nothing behind", async () => {
    const before = await everything();
    expect((await invite(NEW, ["shop", "nobody"])).status).toBe(404);
    expect(await everything()).toEqual(before);
  });
});

describe("the apps of a person", () => {
  test("are given and taken one at a time, and it is written down who did it", async () => {
    const id = await idOf(SARA);
    expect((await setApp(id, "bank", true)).status).toBe(200);
    expect((await setApp(id, "bank", true)).status).toBe(200); // no change
    expect((await people()).find((p) => p.id === id)!.apps).toEqual(["bank", "shop"]);
    await setApp(id, "shop", false);
    expect((await people()).find((p) => p.id === id)!.apps).toEqual(["bank"]);
    const { changes } = await (await getApp(request("/api/apps/bank", admin), { params: Promise.resolve({ app: "bank" }) })).json();
    expect(changes).toMatchObject([{ what: "analyst_added", details: { person: SARA }, analyst: ADMIN }]);
    await remove(id);
    const { rows } = await owner.query("SELECT app, what, details, analyst FROM dashboard.app_changes ORDER BY id DESC LIMIT 1");
    expect(rows).toEqual([{ app: "bank", what: "analyst_removed", details: { person: SARA }, analyst: ADMIN }]);
    passwords[SARA] = await analyst(SARA, "analyst");
  });

  test("only an app that exists, for an analyst who exists, and only yes or no", async () => {
    const id = await idOf(SARA), before = await everything();
    const answers = [await setApp(id, "nobody", true), await setApp(crypto.randomUUID(), "bank", true), await setApp(await idOf(ADMIN), "bank", true), await setApp("x", "bank", true), await setApp(id, "bank", "yes")];
    expect(answers.map((a) => a.status)).toEqual([404, 404, 404, 422, 422]);
    expect(await everything()).toEqual(before);
  });
});

test("removing a person closes their login at once; an admin can't be removed", async () => {
  const token = await invited();
  await answerTo(token, PASSWORD);
  const cookie = await login(NEW, PASSWORD);
  expect((await remove(await idOf(NEW))).status).toBe(200);
  expect((await getLogs(request("/api/logs", cookie))).status).toBe(401);
  await expect(login(NEW, PASSWORD)).rejects.toThrow();
  expect((await remove(await idOf(ADMIN))).status).toBe(404);
});

const CHANGES: [string, (cookie: string, headers?: Headers) => Promise<Response>][] = [
  ["invite somebody", (cookie, headers) => invite(NEW, ["shop"], cookie, headers)],
  ["give themselves an app", async (cookie, headers) => setApp(await idOf(SARA), "bank", true, cookie, headers)],
  ["make a link", async (cookie, headers) => newLink(await idOf(SARA), cookie, headers)],
  ["remove somebody", async (cookie, headers) => remove(await idOf(SARA), cookie, headers)],
];
test.each(CHANGES)("an analyst, a stranger and another website can't %s", async (_, change) => {
  const before = await everything();
  expect([(await change(sara)).status, (await change("")).status, (await change(admin, { origin: "https://evil.example" })).status]).toEqual([403, 401, 403]);
  expect(await everything()).toEqual(before);
});

test("an analyst reads no admin screen's data", async () => {
  for (const answer of [await getPeople(request("/api/people", sara)), await getApps(request("/api/apps", sara)),
    await getApp(request("/api/apps/shop", sara), { params: Promise.resolve({ app: "shop" }) })]) expect(answer.status).toBe(403);
});

describe("the database asks for the admin's login itself", () => {
  test("so an analyst's login changes nobody", async () => {
    const id = await idOf(SARA), before = await everything();
    for (const token of [await tokenOf(SARA), "", null]) {
      for (const [call, values] of [["list_people($1)", []], ["invite($1, 'x@example.com', '{shop}', sha256('x'))", []], ["new_link($1, $2, sha256('x'))", [id]],
        ["assign_app($1, $2, 'bank', true)", [id]], ["remove_person($1, $2)", [id]]] as [string, string[]][]) {
        expect((await pool.query(`SELECT dashboard.${call} AS answer`, [token, ...values])).rows[0].answer, call).toEqual({ result: "no_login" });
      }
    }
    expect(await everything()).toEqual(before);
  });

  test("and the dashboard's own database login adds no person, gives no role and no app", async () => {
    for (const sql of ["INSERT INTO dashboard.users (email, role) VALUES ('x@example.com', 'admin')", `UPDATE dashboard.users SET role = 'admin' WHERE email = '${SARA}'`,
      "DELETE FROM dashboard.users", "SELECT FROM dashboard.app_analysts", "INSERT INTO dashboard.app_analysts DEFAULT VALUES", "SELECT FROM dashboard.invitations",
      "INSERT INTO dashboard.invitations DEFAULT VALUES"]) await expect(pool.query(sql), sql).rejects.toThrow(/permission denied/);
  });
});
