import { createHash, randomBytes } from "node:crypto";
import { getAdmin, NO_STORE } from "./access";
import { pool } from "./database";
import { readFromAdmin, refuse } from "./person";
import type { Settings } from "./settings";

export type Limits = { behaviour: number; questions: number; sessions: number };
/** `keys`: how many real ones work. `settings`: the newest number */
export type AppInList = { app: string; limits: Limits; keys: number; settings: number | null };
export type Key = { id: number; test: boolean; from_settings: boolean; created_at: string; revoked_at: string | null };
/** `analyst` is null when it was a command on the server */
export type Change = { what: string; details: Record<string, unknown>; analyst: string | null; at: string };
export type AppDetails = {
  app: string; created_at: string; limits: Limits; keys: Key[];
  settings: { number: number; settings: Settings; created_at: string } | null;
  changes: Change[];
};

const STATUS: Record<string, number> = {
  no_login: 401, no_app: 404, no_key: 404, no_person: 404, no_invitation: 404, exists: 409, revoked_before: 409, changed_before: 409, known_email: 409, has_password: 409,
  bad_email: 422, bad_name: 422, bad_limit: 422, no_limit: 422, wrong_settings: 422, bad_value: 422, too_large: 422,
};

/**
 * The one place where the dashboard reads or changes apps and people (D-085, D-115). Each function in db/migrations/0019_admin_screens.sql and 0021_app_analysts.sql checks the
 * admin's login again and says in `result` what happened. Values go to it as they came: it is the database that says what is wrong.
 */
export async function ask(call: string, token: string | Buffer, values: unknown[], more: object = {}): Promise<Response> {
  const marks = [token, ...values].map((_, i) => `$${i + 1}`).join(", ");
  let answer: { result: string; [more: string]: unknown };
  try {
    answer = (await pool.query(`SELECT dashboard.${call}(${marks}) AS answer`, [token, ...values])).rows[0].answer;
  } catch (error) {
    const code = String((error as { code?: unknown }).code);
    // Class 22: a value that fits no column, such as 1.5 or a text for a number. Class 54: nested too deep for Postgres
    if (code.startsWith("22")) return refuse("bad_value", 422);
    if (code.startsWith("54")) return refuse("too_large", 422);
    throw error;
  }
  const status = STATUS[answer.result];
  if (status) return Response.json({ error: answer.result, problem: answer.problem }, { status, headers: NO_STORE });
  return Response.json({ ...answer, ...more }, { headers: NO_STORE });
}

export async function read(request: Request, call: "list_apps" | "show_app" | "list_people", ...values: string[]) {
  const admin = await getAdmin(request.headers);
  return admin instanceof Response ? admin : ask(call, admin.token, values);
}

type Body = Record<string, unknown>;
/** `values` makes what the function gets out of the body that the admin sent. */
export async function change(request: Request, call: "revoke_key" | "set_limits" | "save_settings" | "assign_app" | "remove_person", values: (body: Body) => unknown[]) {
  const sent = await readFromAdmin(request);
  if (sent instanceof Response) return sent;
  try {
    return await ask(call, sent.token, values(sent.body));
  } catch (error) {
    if (error instanceof RangeError) return refuse("too_large", 422); // nested too deep to be written as text again
    throw error;
  }
}

/** Makes a key here, as db/apps.py does. The database gets its hash, and this answer is the only place where the key is ever shown. */
export async function changeWithKey(request: Request, call: "add_app" | "add_key", values: (body: Body, hash: Buffer) => unknown[]) {
  const sent = await readFromAdmin(request);
  if (sent instanceof Response) return sent;
  const key = `sentinel_${call === "add_key" && sent.body.test === true ? "test_" : ""}${randomBytes(32).toString("base64url")}`;
  return ask(call, sent.token, values(sent.body, createHash("sha256").update(key).digest()), { key });
}
