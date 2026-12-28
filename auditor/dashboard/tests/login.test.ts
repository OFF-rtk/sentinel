// Analysts log in through the dashboard's own login (FR-006, D-019).
import { NextRequest } from "next/server";
import { beforeAll, describe, expect, test } from "vitest";
import { analyst, cookieOf, login, owner, request, setPassword, SITE } from "./helpers";
import { POST as signIn } from "@/app/api/auth/sign-in/email/route";
import { POST as signOut } from "@/app/api/auth/sign-out/route";
import { getAnalyst } from "@/lib/access";
import { auth } from "@/lib/auth";
import { proxy } from "@/proxy";

const EMAIL = "admin@example.com";
let password = "";

const post = (body: object) => signIn(request("/api/auth/sign-in/email", "", {
  method: "POST", body: JSON.stringify(body) }));
const who = (cookie: string) => getAnalyst(new Headers({ cookie }));

beforeAll(async () => { password = await analyst(EMAIL, "admin"); });

describe("logging in", () => {
  // One test: three attempts are allowed per 10 seconds, and the fourth proves the limit.
  test("needs the right password, tells a stranger nothing, and slows guessing down", async () => {
    const right = await post({ email: EMAIL, password });
    expect(right.status).toBe(200);
    expect(right.headers.getSetCookie()[0]).toMatch(/HttpOnly/i);
    expect(right.headers.getSetCookie()[0]).toMatch(/SameSite=Lax/i);
    expect(await who(cookieOf(right))).toMatchObject({ email: EMAIL, role: "admin" });

    const wrong = await post({ email: EMAIL, password: "not-the-password" });
    const unknown = await post({ email: "nobody@example.com", password: "not-the-password" });
    expect(wrong.status).toBe(401);
    expect(unknown.status).toBe(401);
    expect(await wrong.json()).toEqual(await unknown.json());

    const fourth = signIn(new Request(`${SITE}/api/auth/sign-in/email`, {
      method: "POST", body: JSON.stringify({ email: EMAIL, password }),
      headers: { origin: SITE, "content-type": "application/json", "x-forwarded-for": "203.0.113.9" } }));
    expect((await fourth).status).toBe(429); // naming another address doesn't help
  });

  test("nobody can make their own account", async () => {
    await expect(auth.api.signUpEmail({ body: { email: "new@example.com", password: "long-enough-password", name: "x" } }))
      .rejects.toThrow();
    expect((await owner.query("SELECT 1 FROM dashboard.users WHERE email = 'new@example.com'")).rowCount).toBe(0);
  });
});

describe("a session", () => {
  test("ends for good when the analyst signs out", async () => {
    const cookie = await login(EMAIL, password);
    expect(await who(cookie)).not.toBeNull();
    expect((await signOut(request("/api/auth/sign-out", cookie, { method: "POST", body: "{}" }))).status).toBe(200);
    expect(await who(cookie)).toBeNull();
  });

  test("ends after 12 hours, also with a page left open", async () => {
    const cookie = await login(EMAIL, password);
    const ends = "SELECT max(expires_at) AS at FROM dashboard.sessions";
    const before = (await owner.query(ends)).rows[0].at;
    expect((before - Date.now()) / 3_600_000).toBeCloseTo(12, 1);
    await owner.query("UPDATE dashboard.sessions SET created_at = created_at - interval '11 hours', "
      + "updated_at = updated_at - interval '11 hours', expires_at = expires_at - interval '11 hours'");
    expect(await who(cookie)).not.toBeNull();
    expect((await owner.query(ends)).rows[0].at.getTime()).toBe(before.getTime() - 11 * 3_600_000);
    await owner.query("UPDATE dashboard.sessions SET expires_at = now() - interval '1 second'");
    expect(await who(cookie)).toBeNull();
  });

  test("ends when the password is replaced", async () => {
    const cookie = await login(EMAIL, password);
    const old = password;
    password = setPassword(EMAIL);
    expect(password).not.toBe(old);
    expect(await who(cookie)).toBeNull();
    await expect(login(EMAIL, old)).rejects.toThrow();
    expect(await who(await login(EMAIL, password))).not.toBeNull();
  });

  test("a made-up cookie is nobody", async () => {
    expect(await who("better-auth.session_token=made.up")).toBeNull();
  });
});

describe("the pages", () => {
  const open = (url: string, cookie = "") => proxy(new NextRequest(SITE + url, { headers: { cookie } }));

  test("send a visitor without a session to the login page", async () => {
    for (const url of ["/", "/investigate/evt_1"]) {
      expect((await open(url)).headers.get("location")).toBe(`${SITE}/login`);
    }
    expect((await open("/login")).headers.get("location")).toBeNull();
  });

  test("only the invitation opens without a login, and nothing whose address looks like it (issue 59)", async () => {
    expect((await open("/invitation")).headers.get("location")).toBeNull();
    for (const url of ["/invitations", "/invitation/x", "/people"]) expect((await open(url)).headers.get("location")).toBe(`${SITE}/login`);
  });

  test("open for an analyst, who doesn't need the login page", async () => {
    const cookie = await login(EMAIL, password);
    expect((await open("/", cookie)).headers.get("location")).toBeNull();
    expect((await open("/login", cookie)).headers.get("location")).toBe(`${SITE}/`);
  });
});

test("a password is only made for an analyst that exists", () => {
  expect(() => setPassword("nobody@example.com")).toThrow(/No analyst/);
});
