import { auth } from "./auth";

/** The analyst who is logged in, or null. */
export async function getAnalyst(headers: Headers) {
  const session = await auth.api.getSession({ headers });
  return session?.user ?? null;
}

/** For data routes: the admin who asks, with the token of their open login, or the answer to send to anybody else. */
export async function getAdmin(headers: Headers): Promise<{ email: string; token: string } | Response> {
  const open = await auth.api.getSession({ headers });
  if (!open) return Response.json({ error: "Not logged in" }, { status: 401 });
  if (open.user.role !== "admin") return Response.json({ error: "Only for administrators" }, { status: 403 });
  return { email: open.user.email, token: open.session.token };
}

/** The answer to send when the visitor may not see data, or null when they may. */
export async function refuseUnlessAdmin(headers: Headers) {
  const admin = await getAdmin(headers);
  return admin instanceof Response ? admin : null;
}

export const NO_STORE = { "Cache-Control": "no-store" };
