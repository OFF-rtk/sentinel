import { NextResponse, type NextRequest } from "next/server";
import { getAnalyst } from "@/lib/access";
import { contentRule } from "@/lib/rule";

const SITE = process.env.BETTER_AUTH_URL; // the server only knows its own address inside the container

/** Shows the page, with a new number for its scripts. Next.js reads the number from the request, the browser from the answer. */
function show(request: NextRequest) {
  const rule = contentRule(Buffer.from(crypto.getRandomValues(new Uint8Array(16))).toString("base64"));
  const headers = new Headers(request.headers);
  headers.set("Content-Security-Policy", rule); // also in place of one that the visitor sent
  return NextResponse.next({ request: { headers }, headers: { "Content-Security-Policy": rule } });
}

/** What everybody may see: the landing page, the licence of its fonts, the invitation, which is how somebody gets a login, and how to connect an app. "/" is the analysts' start page (D-150). */
const isOpen = (path: string) => path === "/welcome" || path === "/font-licences.txt" || path === "/invitation" || path === "/connect" || path.startsWith("/connect/");

/** Other pages need a login. app/(analyst)/layout.tsx and the data routes under /api check the visitor again themselves. */
export async function proxy(request: NextRequest) {
  if (isOpen(request.nextUrl.pathname)) return show(request);
  const analyst = await getAnalyst(request.headers);
  const onLoginPage = request.nextUrl.pathname === "/login";

  if (!analyst && !onLoginPage) return NextResponse.redirect(new URL("/login", SITE));
  if (analyst && onLoginPage) return NextResponse.redirect(new URL("/", SITE));

  return show(request);
}

export const config = {
  // Everything except our data routes, Next.js's own files, and the pictures in public/
  matcher: ["/((?!api/|_next/static|_next/image|favicon.ico|[^/]*\\.(?:svg|png|jpg|jpeg|gif|webp)$).*)"],
};
