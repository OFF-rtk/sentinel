import { auth } from "./auth";

/** The analyst who is logged in, or null. */
export async function getAnalyst(headers: Headers) {
  const session = await auth.api.getSession({ headers });
  return session?.user ?? null;
}

/** For data routes: the answer to send when the visitor may not see data, or null when they may. */
export async function refuseUnlessAdmin(headers: Headers) {
  const analyst = await getAnalyst(headers);
  if (!analyst) return Response.json({ error: "Not logged in" }, { status: 401 });
  if (analyst.role !== "admin") return Response.json({ error: "Only for administrators" }, { status: 403 });
  return null;
}

export const NO_STORE = { "Cache-Control": "no-store" };
