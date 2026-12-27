// Strangers can't use up the login limit of a browser that has logged in before (PRIV-16, made harder).
import { beforeAll, expect, test } from "vitest";
import { analyst, cookieOf, request } from "./helpers";
import { POST as signIn } from "@/app/api/auth/sign-in/email/route";

const EMAIL = "limit@example.com";
let password = "";
const attempt = (body: string, cookie = "") => signIn(request("/api/auth/sign-in/email", cookie, {
  method: "POST", body: JSON.stringify({ email: EMAIL, password: body }) }));

beforeAll(async () => { password = await analyst(EMAIL, "admin"); });

// One test: the limits count per 10 seconds, so the order matters.
test("a known browser has a limit of its own", async () => {
  const first = await attempt(password);
  expect(first.status).toBe(200);
  const cookies = first.headers.getSetCookie();
  const mark = cookies.find((c) => c.startsWith("sentinel_browser="))!;
  expect(mark).toMatch(/HttpOnly/i);
  expect(mark).toMatch(/SameSite=Lax/i);
  const browser = mark.split(";")[0];
  expect(cookieOf(first)).toContain(browser);

  // Strangers use up the shared limit, and naming a browser that was never here doesn't help them
  expect((await attempt("wrong")).status).toBe(401);
  expect((await attempt("wrong")).status).toBe(401);
  for (const cookie of ["", "sentinel_browser=made.up", `${browser}x`, "sentinel_browser=", "sentinel_browser=%"]) {
    expect((await attempt(password, cookie)).status, cookie).toBe(429);
  }

  // The analyst's browser gets in; it may not guess without end either
  const again = await attempt(password, browser);
  expect(again.status).toBe(200);
  expect(again.headers.getSetCookie().some((c) => c.startsWith("sentinel_browser="))).toBe(false);
  expect((await attempt("wrong", browser)).status).toBe(401);
  expect((await attempt("wrong", browser)).status).toBe(401);
  expect((await attempt(password, browser)).status).toBe(429);
});

test("the mark of a browser is no login", async () => {
  const { getAnalyst } = await import("@/lib/access");
  const { newBrowserCookie } = await import("@/lib/browser");
  expect(await getAnalyst(new Headers({ cookie: newBrowserCookie().split(";")[0] }))).toBeNull();
});
