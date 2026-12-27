import { auth } from "@/lib/auth";
import { knownBrowser, mayTry, newBrowserCookie, withoutMark } from "@/lib/browser";

/** The account that someone wants to log in to. The login also takes forms; whoever sends one counts as a stranger. */
async function accountOf(request: Request): Promise<string | null> {
  if (request.headers.get("content-type")?.split(";")[0].trim().toLowerCase() !== "application/json") return null;
  const body = await request.clone().json().catch(() => null);
  return typeof body?.email === "string" ? body.email : null;
}

/** Logging in. Strangers share one limit (lib/auth.ts); a browser that logged in to this account before has its own. */
export async function POST(request: Request) {
  const email = await accountOf(request);
  const browser = email === null ? null : knownBrowser(request.headers, email);
  if (browser && !mayTry(browser)) {
    return Response.json({ message: "Too many requests. Please try again later." }, { status: 429 });
  }
  const answer = await auth.handler(browser ? request : withoutMark(request));
  if (!answer.ok || browser || email === null) return answer;
  const marked = new Response(answer.body, answer);
  marked.headers.append("set-cookie", newBrowserCookie(email));
  return marked;
}
