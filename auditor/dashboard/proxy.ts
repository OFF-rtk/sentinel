import { NextResponse, type NextRequest } from "next/server";
import { getAnalyst } from "@/lib/access";

const SITE = process.env.BETTER_AUTH_URL; // the server only knows its own address inside the container

/** Pages need a login. The data routes under /api check the visitor themselves. */
export async function proxy(request: NextRequest) {
  const analyst = await getAnalyst(request.headers);
  const onLoginPage = request.nextUrl.pathname === "/login";

  if (!analyst && !onLoginPage) return NextResponse.redirect(new URL("/login", SITE));
  if (analyst && onLoginPage) return NextResponse.redirect(new URL("/", SITE));

  // The layout can't see the path itself
  const headers = new Headers(request.headers);
  headers.set("x-pathname", request.nextUrl.pathname);
  return NextResponse.next({ request: { headers } });
}

export const config = {
  // Everything except our data routes, Next.js's own files, and pictures
  matcher: ["/((?!api/|_next/static|_next/image|favicon.ico|.*\\.(?:svg|png|jpg|jpeg|gif|webp)$).*)"],
};
