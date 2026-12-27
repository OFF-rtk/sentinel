// A mark for browsers that have logged in before. It is no login: it only gives the browser a login limit of its own, so
// that strangers who use up the shared limit don't keep analysts out (PRIV-16). A new browser still shares that limit.
// It counts for one account only: else each login would bring its owner 3 more guesses at every other account.
import { createHmac, randomBytes, timingSafeEqual } from "node:crypto";

const NAME = "sentinel_browser";
const DAYS = 180;
const WINDOW = 10_000; // milliseconds
const MAX = 3;

const sign = (id: string, email: string) => createHmac("sha256", process.env.BETTER_AUTH_SECRET!)
  .update(JSON.stringify(["known browser", id, email.toLowerCase()])).digest("base64url"); // the login ignores case too

/** The ID in the visitor's mark, or null when there is none or we didn't make it for this account. */
export function knownBrowser(headers: Headers, email: string): string | null {
  const value = markIn(headers)?.slice(NAME.length + 1);
  const [id, signature] = value?.split(".") ?? [];
  if (!id || !signature) return null;
  const given = Buffer.from(signature), right = Buffer.from(sign(id, email));
  return given.length === right.length && timingSafeEqual(given, right) ? id : null;
}

const markIn = (headers: Headers) => headers.get("cookie")?.split(/; */).find((c) => c.startsWith(`${NAME}=`));

/** Whether a mark came along. The sign-in route has already removed one that isn't right for the account. */
export const hasMark = (headers: Headers) => markIn(headers) !== undefined;

export function withoutMark(request: Request): Request {
  const headers = new Headers(request.headers);
  const cookies = headers.get("cookie")?.split(/; */).filter((c) => !c.startsWith(`${NAME}=`)) ?? [];
  headers.set("cookie", cookies.join("; "));
  return new Request(request, { headers });
}

export function newBrowserCookie(email: string) {
  const id = randomBytes(16).toString("base64url");
  const secure = process.env.BETTER_AUTH_URL?.startsWith("https:") ? "; Secure" : "";
  return `${NAME}=${id}.${sign(id, email)}; Path=/api/auth; Max-Age=${DAYS * 86_400}; HttpOnly; SameSite=Lax${secure}`;
}

const attempts = new Map<string, number[]>(); // in memory, like Better Auth's own limit

/** Counts a login attempt of a known browser. False when it had 3 in the last 10 seconds. */
export function mayTry(browser: string): boolean {
  const now = Date.now();
  for (const [id, times] of attempts) if (times.at(-1)! <= now - WINDOW) attempts.delete(id);
  const recent = (attempts.get(browser) ?? []).filter((time) => time > now - WINDOW);
  if (recent.length >= MAX) return false;
  attempts.set(browser, [...recent, now]);
  return true;
}
