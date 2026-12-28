import { getAdmin, NO_STORE } from "./access";
import { pool } from "./database";

/** The addresses at which the login works, and so our own pages. */
const ourPages = () => [process.env.BETTER_AUTH_URL, ...(process.env.BETTER_AUTH_TRUSTED_ORIGINS ?? "").split(",")]
  .map((address) => address?.trim()).filter((address) => address && URL.canParse(address)).map((address) => new URL(address!).origin);

/**
 * What an admin sent from one of our pages, or the answer to send instead. A browser sends the login's cookie also for a
 * page on another port of this computer, so where the request comes from is checked too.
 */
export async function readFromAdmin(request: Request): Promise<{ email: string; token: string; body: Record<string, unknown> } | Response> {
  if (!ourPages().includes(request.headers.get("origin") ?? "")) return refuse("other_page", 403);
  const admin = await getAdmin(request.headers);
  if (admin instanceof Response) return admin;
  const body = await request.json().catch(() => null);
  return { ...admin, body: body !== null && typeof body === "object" ? body : {} };
}

/** The same, for what needs a reason. */
export async function readAction(request: Request): Promise<{ email: string; token: string; reason: string; body: Record<string, unknown> } | Response> {
  const sent = await readFromAdmin(request);
  if (sent instanceof Response) return sent;
  const reason = typeof sent.body.reason === "string" ? sent.body.reason.trim() : "";
  if (!reason || reason.length > 500 || reason.includes("\0")) return refuse("no_reason", 422);
  return { ...sent, reason };
}

export const refuse = (error: string, status: number) => Response.json({ error }, { status, headers: NO_STORE });
export const done = (result: string) => Response.json({ result }, { headers: NO_STORE });

/** The one place where a lift leaves the dashboard (D-086). The database checks the login again and lifts, or says why not. */
export async function liftBlock(token: string, event: string, reason: string): Promise<string> {
  return (await pool.query("SELECT dashboard.lift_block($1, $2, $3) AS result", [token, event, reason])).rows[0].result;
}
