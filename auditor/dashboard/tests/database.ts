// A database of its own on the local stack (compose.yaml), built by the migrations and dropped at the end.
import { existsSync, readdirSync, readFileSync } from "node:fs";
import path from "node:path";
import { Client, escapeLiteral } from "pg";

const REPO = path.resolve(import.meta.dirname, "../../..");

/** The settings from .env, made by scripts/create-env.sh. Variables that are already set win. */
function settings() {
  const values: Record<string, string> = {};
  const file = path.join(REPO, ".env");
  if (existsSync(file)) {
    for (const [, name, value] of readFileSync(file, "utf8").matchAll(/^(\w+)=(.*)$/gm)) {
      values[name] = value.replace(/\$\{(\w+)\}/g, (_, other) => process.env[other] ?? values[other]);
    }
  }
  return { ...values, ...process.env } as Record<string, string>;
}

async function run(address: string, ...statements: string[]) {
  const client = new Client({ connectionString: address });
  await client.connect();
  try {
    for (const statement of statements) await client.query(statement);
  } finally {
    await client.end();
  }
}

export default async function setup() {
  const { ADMIN_DATABASE_URL, DASHBOARD_DB_PASSWORD } = settings();
  if (!ADMIN_DATABASE_URL || !DASHBOARD_DB_PASSWORD) {
    throw new Error("Run scripts/create-env.sh and docker compose up first (see README.md)");
  }
  const owner = new URL(ADMIN_DATABASE_URL);
  if (!["127.0.0.1", "localhost"].includes(owner.hostname)) throw new Error("The tests only use the local stack.");

  const name = `sentinel_dashboard_test_${process.pid}`;
  await run(owner.href, `CREATE DATABASE ${name}`);
  const test = new URL(owner.href);
  test.pathname = name;

  const folder = path.join(REPO, "db/migrations");
  await run(test.href, ...readdirSync(folder).sort().map((file) => readFileSync(path.join(folder, file), "utf8")));

  // db/migrate.py sets it in the stack, but on a new Postgres nothing has run yet
  await run(test.href, `ALTER ROLE sentinel_dashboard PASSWORD ${escapeLiteral(DASHBOARD_DB_PASSWORD)}`);

  process.env.TEST_OWNER_URL = test.href;
  test.username = "sentinel_dashboard";
  test.password = DASHBOARD_DB_PASSWORD;
  process.env.DATABASE_URL = test.href;
  process.env.BETTER_AUTH_SECRET = "only-for-tests-0123456789-0123456789";
  process.env.BETTER_AUTH_URL = "http://127.0.0.1:3100";

  return () => run(owner.href, `DROP DATABASE ${name} WITH (FORCE)`);
}
