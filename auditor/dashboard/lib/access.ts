import type { PoolClient } from "pg";
import { auth } from "./auth";
import { pool } from "./database";

/** Whoever is logged in, or null. It says nothing about what they may see. */
export async function getAnalyst(headers: Headers) {
  const session = await auth.api.getSession({ headers });
  return session?.user ?? null;
}

/** Somebody who may see cases: an admin those of all apps, an analyst those of `apps`. `token`: their open login, for the database. */
export type Person = { email: string; token: string; admin: boolean; apps: string[] };

/** For data routes: who asks, or the answer to send to somebody who may see nothing. Read again for every request, so what is taken away is gone at once. */
export async function getPerson(headers: Headers): Promise<Person | Response> {
  const token = (await auth.api.getSession({ headers }))?.session.token;
  const { rows: [who] } = token ? await pool.query("SELECT email, all_apps AS admin, apps FROM dashboard.who_is($1)", [token]) : { rows: [] };
  if (!who) return Response.json({ error: "Not logged in" }, { status: 401 });
  if (!who.admin && !who.apps.length) return Response.json({ error: "No app is assigned to you" }, { status: 403 });
  return { ...who, token };
}

/** The same for what only an admin may do. */
export async function getAdmin(headers: Headers): Promise<Person | Response> {
  const person = await getPerson(headers);
  return person instanceof Response || person.admin ? person : Response.json({ error: "Only for administrators" }, { status: 403 });
}

/**
 * The one way to the cases. It names the person's login to Postgres until `work` is done, and Postgres then shows and takes only what belongs to
 * their apps (db/migrations/0021_app_analysts.sql). A query on `pool` itself gets no case at all.
 */
export async function asPerson<T>(token: string, work: (db: PoolClient) => Promise<T>): Promise<T> {
  const db = await pool.connect();
  let broken: Error | undefined;
  try {
    await db.query("BEGIN");
    await db.query("SELECT set_config('sentinel.login', $1, true)", [token]); // true: only for this transaction, the next visitor gets this connection too
    const result = await work(db);
    await db.query("COMMIT");
    return result;
  } catch (error) {
    await db.query("ROLLBACK").catch((lost) => { broken = lost; });
    throw error;
  } finally {
    db.release(broken); // a broken one is not used again
  }
}

/** Our own filter, beside the one of Postgres: the apps for `ofTheirApps`, null for all. */
export const filterFor = ({ admin, apps }: Person) => admin ? null : apps;
/** SQL: whether `column` is one of the apps in the parameter `mark`. */
export const ofTheirApps = (column: string, mark: string) => `(${mark}::text[] IS NULL OR ${column} = ANY(${mark}))`;

export const NO_STORE = { "Cache-Control": "no-store" };
