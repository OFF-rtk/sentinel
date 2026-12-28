import { execFileSync } from "node:child_process";
import path from "node:path";
import { Pool } from "pg";

export const owner = new Pool({ connectionString: process.env.TEST_OWNER_URL, max: 1 });
export const SITE = "http://127.0.0.1:3100";

/** An analyst with a password, made the way the README says. Returns the password. */
export async function analyst(email: string, role: string) {
  await owner.query("INSERT INTO dashboard.users (email, role) VALUES ($1, $2) ON CONFLICT DO NOTHING", [email, role]);
  return setPassword(email);
}

export function setPassword(email: string) {
  const script = path.join(import.meta.dirname, "../scripts/set-password.mjs");
  const output = execFileSync(process.execPath, [script, email], { encoding: "utf8", stdio: "pipe" });
  return output.trim().split(/\s/).at(-1)!;
}

/** Gives an analyst apps, as the admin does. */
export const assign = (email: string, ...apps: string[]) => owner.query(
  "INSERT INTO dashboard.app_analysts (user_id, app) SELECT id, unnest($2::text[]) FROM dashboard.users WHERE email = $1", [email, apps]);

/** The token of somebody's newest login, as the server finds it behind the cookie. */
export const tokenOf = async (email: string): Promise<string> => (await owner.query(
  "SELECT token FROM dashboard.sessions s JOIN dashboard.users u ON u.id = user_id WHERE email = $1 ORDER BY s.created_at DESC LIMIT 1", [email])).rows[0].token;

/** Logs in and returns the cookie a browser would send. */
export async function login(email: string, password: string) {
  const { auth } = await import("@/lib/auth");
  const response = await auth.api.signInEmail({ body: { email, password }, asResponse: true });
  if (!response.ok) throw new Error(`Login refused: ${response.status}`);
  return cookieOf(response);
}

export const cookieOf = (response: Response) =>
  response.headers.getSetCookie().map((c) => c.split(";")[0]).join("; ");

export const request = (url: string, cookie = "", init: RequestInit = {}) =>
  new Request(SITE + url, { ...init, headers: { cookie, origin: SITE, "content-type": "application/json" } });

export async function addRecord(event: string, createdAt: string, app = "first") {
  await owner.query("INSERT INTO engine.audit_logs (app, event_id, created_at, payload) VALUES ($1, $2, $3, $4)", [
    app, event, createdAt, { event_id: event, sentinel_analysis: { risk_score: 0.9 } }]);
}

/** A record with any content, for example one the engine should never have accepted. */
export async function addPayload(event: string, payload: object, createdAt = "2026-02-01T00:00:00Z") {
  await owner.query("INSERT INTO engine.audit_logs (app, event_id, created_at, payload) VALUES ('first', $1, $2, $3)",
    [event, createdAt, { event_id: event, ...payload }]);
}

export const addReview = (event: string, outcome: string, recommendation: string | null = null, engine: string | null = null, app = "first") => owner.query(
  "INSERT INTO auditor.reviews (app, event_id, user_id, outcome, recommendation, reason, engine_decision) VALUES ($5, $1, 'maker', $2, $3, 'a reason', $4)",
  [event, outcome, recommendation, engine, app]);
