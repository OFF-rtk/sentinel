import { getAdmin, getPerson, NO_STORE, type Person } from "./access";
import { pool } from "./database";

/** The addresses at which the login works, and so our own pages. */
const ourPages = () => [process.env.BETTER_AUTH_URL, ...(process.env.BETTER_AUTH_TRUSTED_ORIGINS ?? "").split(",")]
  .map((address) => address?.trim()).filter((address) => address && URL.canParse(address)).map((address) => new URL(address!).origin);

type Body = Record<string, unknown>;

/** What one of our pages sent, or the answer to send instead. A browser sends the login's cookie also for a page on another port of this computer. */
export async function readBody(request: Request): Promise<Body | Response> {
  if (!ourPages().includes(request.headers.get("origin") ?? "")) return refuse("other_page", 403);
  const body = await request.json().catch(() => null);
  return body !== null && typeof body === "object" ? body : {};
}

/** The same with who sent it, for somebody whom `who` lets in. */
async function readFrom(request: Request, who: typeof getPerson): Promise<Person & { body: Body } | Response> {
  const body = await readBody(request);
  if (body instanceof Response) return body;
  const person = await who(request.headers);
  return person instanceof Response ? person : { ...person, body };
}

export const readFromAdmin = (request: Request) => readFrom(request, getAdmin);

/** What a person does to a case. It needs a reason. */
export async function readAction(request: Request): Promise<Person & { reason: string; body: Body } | Response> {
  const sent = await readFrom(request, getPerson);
  if (sent instanceof Response) return sent;
  const reason = typeof sent.body.reason === "string" ? sent.body.reason.trim() : "";
  if (!reason || reason.length > 500 || reason.includes("\0")) return refuse("no_reason", 422);
  return { ...sent, reason };
}

export const refuse = (error: string, status: number) => Response.json({ error }, { status, headers: NO_STORE });
export const done = (result: string) => Response.json({ result }, { headers: NO_STORE });

/** The one place where a lift leaves the dashboard (D-086). The database checks the login and the app again and lifts, or says why not. */
export async function liftBlock(token: string, event: string, reason: string): Promise<string> {
  return (await pool.query("SELECT dashboard.lift_block($1, $2, $3) AS result", [token, event, reason])).rows[0].result;
}
