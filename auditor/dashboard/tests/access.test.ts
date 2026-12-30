// The role is checked without trusting a header (PRIV-15), and every login ends after 12 hours (PRIV-34).
import { unstable_doesMiddlewareMatch as proxyRuns } from "next/experimental/testing/server";
import { isValidElement } from "react";
import { beforeAll, describe, expect, test, vi } from "vitest";
import { analyst, assign, cookieOf, login, owner, request } from "./helpers";
import { POST as signIn } from "@/app/api/auth/sign-in/email/route";
import AnalystLayout from "@/app/(analyst)/layout";
import AppsLayout from "@/app/(analyst)/apps/layout";
import PeopleLayout from "@/app/(analyst)/people/layout";
import AccessDenied from "@/components/auth/AccessDenied";
import { config } from "@/proxy";

let sent = new Headers();
vi.mock("next/headers", () => ({ headers: async () => sent }));
vi.mock("next/navigation", () => ({
  redirect: (url: string) => { throw new Error(`sent to ${url}`); },
  useRouter: () => ({}),
}));

const open = (cookie: string) => {
  sent = new Headers({ cookie, "x-pathname": "/login" }); // the header that used to skip the check
  return AnalystLayout({ children: "the page" });
};

describe("a page behind the login", () => {
  test("sends a visitor to the login page", async () => {
    await expect(open("")).rejects.toThrow("sent to /login");
  });

  test("is refused to a viewer and shown to an admin", async () => {
    const viewer = await open(await login("viewer3@example.com", await analyst("viewer3@example.com", "viewer")));
    expect(isValidElement(viewer) && viewer.type).toBe(AccessDenied);
    const admin = await open(await login("admin3@example.com", await analyst("admin3@example.com", "admin")));
    expect(JSON.stringify(admin)).toContain("the page");
  });

  test("is shown to an analyst with an app, but not the admin's pages (issue 59)", async () => {
    const cookie = await login("sara3@example.com", await analyst("sara3@example.com", "analyst"));
    const isDenied = (page: unknown) => isValidElement(page) && page.type === AccessDenied;
    expect(isDenied(await open(cookie))).toBe(true); // no app yet
    await assign("sara3@example.com", "first");
    expect(JSON.stringify(await open(cookie))).toContain("the page");
    for (const layout of [AppsLayout, PeopleLayout]) expect(isDenied(await layout({ children: "the page" }))).toBe(true);
    sent = new Headers({ cookie: await login("admin5@example.com", await analyst("admin5@example.com", "admin")) });
    for (const layout of [AppsLayout, PeopleLayout]) expect(JSON.stringify(await layout({ children: "the page" }))).toContain("the page");
  });
});

test("the proxy also runs for a case whose address ends like a picture", () => {
  const runs = (url: string) => proxyRuns({ config, nextConfig: {}, url });
  expect(["/", "/investigate/x", "/investigate/x.png", "/login"].map(runs)).toEqual([true, true, true, true]);
  expect(["/earth.png", "/_next/static/a.js", "/api/logs"].map(runs)).toEqual([false, false, false]);
});

describe("every login ends after 12 hours", () => {
  let password = "";
  beforeAll(async () => { password = await analyst("hours@example.com", "admin"); });

  test.each([[undefined], [true], [false]])("rememberMe: %s", async (rememberMe) => {
    const response = await signIn(request("/api/auth/sign-in/email", "", {
      method: "POST", body: JSON.stringify({ email: "hours@example.com", password, rememberMe }) }));
    expect(response.status).toBe(200);
    expect(cookieOf(response)).not.toBe("");
    const { rows: [{ hours }] } = await owner.query("SELECT extract(epoch FROM expires_at - now())::float / 3600 AS hours "
      + "FROM dashboard.sessions JOIN dashboard.users u ON u.id = user_id WHERE email = 'hours@example.com' ORDER BY sessions.created_at DESC LIMIT 1");
    expect(hours).toBeCloseTo(12, 1);
  });
});
