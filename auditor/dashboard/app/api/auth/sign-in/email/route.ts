import { auth } from "@/lib/auth";
import { knownBrowser, mayTry, newBrowserCookie } from "@/lib/browser";

/** Logging in. Strangers share one limit (lib/auth.ts); a browser that logged in before has its own. */
export async function POST(request: Request) {
  const browser = knownBrowser(request.headers);
  if (browser && !mayTry(browser)) {
    return Response.json({ message: "Too many requests. Please try again later." }, { status: 429 });
  }
  const answer = await auth.handler(request);
  if (!answer.ok || browser) return answer;
  const marked = new Response(answer.body, answer);
  marked.headers.append("set-cookie", newBrowserCookie());
  return marked;
}
