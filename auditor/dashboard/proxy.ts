import { NextResponse, type NextRequest } from "next/server";
import { getAnalyst } from "@/lib/access";

const SITE = process.env.BETTER_AUTH_URL; // the server only knows its own address inside the container

/** Pages need a login, except the invitation, which is how somebody gets one. app/(analyst)/layout.tsx and the data routes under /api check the visitor again themselves. */
export async function proxy(request: NextRequest) {
  if (request.nextUrl.pathname === "/invitation") return NextResponse.next();
  const analyst = await getAnalyst(request.headers);
  const onLoginPage = request.nextUrl.pathname === "/login";

  if (!analyst && !onLoginPage) return NextResponse.redirect(new URL("/login", SITE));
  if (analyst && onLoginPage) return NextResponse.redirect(new URL("/", SITE));

  return NextResponse.next();
}

export const config = {
  // Everything except our data routes, Next.js's own files, and the pictures in public/
  matcher: ["/((?!api/|_next/static|_next/image|favicon.ico|[^/]*\\.(?:svg|png|jpg|jpeg|gif|webp)$).*)"],
};
