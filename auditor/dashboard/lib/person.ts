import { getAdmin, getPerson, NO_STORE, type Person } from "./access";
import { pool } from "./database";
import { fromText } from "./settings";

/** The addresses at which the login works, and so our own pages. */
const ourPages = () => [process.env.BETTER_AUTH_URL, ...(process.env.BETTER_AUTH_TRUSTED_ORIGINS ?? "").split(",")]
  .map((address) => address?.trim()).filter((address) => address && URL.canParse(address)).map((address) => new URL(address!).origin);

type Body = Record<string, unknown>;

/** Whether one of our own pages sent this. A browser sends the login's cookie also for a page on another port of this computer. */
const isFromUs = (request: Request) => ourPages().includes(request.headers.get("origin") ?? "");

const MOST = 100_000; // bytes, about 1,300 actions in the settings of an app

/** The body, or null when it is larger than MOST. The rest of a larger one isn't read. */
async function textOf(request: Request): Promise<string | null> {
  const reader = request.body?.getReader();
  const parts: Uint8Array[] = [];
  let size = 0;
  for (let part = await reader?.read(); part?.value; part = await reader?.read()) {
    size += part.value.length;
    if (size > MOST) {
      await reader?.cancel();
      return null;
    }
    parts.push(part.value);
  }
  return Buffer.concat(parts).toString("utf8");
}

async function bodyOf(request: Request): Promise<Body | Response> {
  const text = await textOf(request);
  // The rest of the body stays unread, so the connection must end: the browser's next request on it would get no answer
  if (text === null) return Response.json({ error: "too_large" }, { status: 422, headers: { ...NO_STORE, Connection: "close" } });
  const body = fromText(text);
  return body !== null && typeof body === "object" ? body as Body : {};
}

/** What a stranger sent from one of our pages, or the answer to send instead. */
export const readFromAnybody = async (request: Request) => isFromUs(request) ? bodyOf(request) : refuse("other_page", 403);

/** The same with who sent it, for somebody whom `who` lets in. The body is read only then. */
async function readFrom(request: Request, who: typeof getPerson): Promise<Person & { body: Body } | Response> {
  if (!isFromUs(request)) return refuse("other_page", 403);
  const person = await who(request.headers);
  if (person instanceof Response) return person;
  const body = await bodyOf(request);
  return body instanceof Response ? body : { ...person, body };
}

export const readFromAdmin = (request: Request) => readFrom(request, getAdmin);

/** The case that an address names. Postgres takes no text with a zero character, so such a case can't exist: "" isn't one either. */
export async function caseIn(params: Promise<{ id: string }>) {
  const { id } = await params;
  return id.includes("\0") ? "" : id;
}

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
