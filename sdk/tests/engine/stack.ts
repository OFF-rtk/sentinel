/**
 * The real Sentinel. These tests stop its engine and search its storage, so they need a stack of their own, never the one you use:
 *   SENTINEL_TEST_COMPOSE   how to call docker compose for that stack
 *   SENTINEL_TEST_URL       where its engine answers
 */
import { spawn, spawnSync } from "node:child_process";
import { randomBytes } from "node:crypto";
import { fileURLToPath } from "node:url";

const REPO = fileURLToPath(new URL("../../..", import.meta.url));

function setting(name: string): string {
  const value = process.env[name];
  if (!value) throw new Error(`${name} is not set. These tests stop the engine, so say which stack is theirs (sdk/tests/engine/stack.ts)`);
  return value;
}

export const engineUrl = () => setting("SENTINEL_TEST_URL");

export function compose(words: string[], input = ""): string {
  const done = spawnSync("bash", ["-c", `${setting("SENTINEL_TEST_COMPOSE")} "$@"`, "compose", ...words], { cwd: REPO, input, encoding: "utf8", maxBuffer: 200_000_000 });
  if (done.status !== 0) throw new Error(`docker compose ${words.slice(0, 2).join(" ")} failed: ${done.stderr.slice(-500)}`);
  return done.stdout;
}

const admin = (words: string[], input = "") => compose(["run", "--rm", "-T", "migrate", "python", "/db/apps.py", ...words], input);
const keyIn = (text: string) => text.match(/\bsentinel_[\w-]{40,}/)![0];

/** A new app with a real key and a test key. */
export function newApp(settings: object): { app: string; key: string; testKey: string } {
  const app = `sdk-${Date.now().toString(36)}`;
  const key = keyIn(admin(["add", app]));
  admin(["settings", app], JSON.stringify(settings));
  return { app, key, testKey: keyIn(admin(["key", app, "--test"])) };
}

export const sql = (query: string) => compose(["exec", "-T", "postgres", "psql", "-U", "postgres", "-d", "sentinel", "-At", "-c", query]).trim();

/** An admin of the dashboard who is logged in. `lift` does what the dashboard does, with its rights. The line to the database stays open, so it is quick. */
export function newAdmin(): { lift: (event: string) => Promise<string>; done: () => void } {
  const login = randomBytes(16).toString("hex");
  sql(`WITH person AS (INSERT INTO dashboard.users (email, role) VALUES ('admin-${login}@example.com', 'admin') RETURNING id)
    INSERT INTO dashboard.sessions (user_id, token, expires_at) SELECT id, '${login}', now() + interval '1 hour' FROM person`);
  const psql = spawn("bash", ["-c", `${setting("SENTINEL_TEST_COMPOSE")} exec -T postgres psql -U postgres -d sentinel -qAt`], { cwd: REPO, stdio: ["pipe", "pipe", "inherit"] });
  psql.stdin.write("SET ROLE sentinel_dashboard;\n");
  const lift = (event: string) => new Promise<string>((done) => {
    psql.stdout.once("data", (text) => done(String(text).trim()));
    psql.stdin.write(`SELECT dashboard.lift_block('${login}', '${event}', 'It was the owner');\n`);
  });
  return { lift, done: () => void psql.stdin.end() };
}

/** Everything Sentinel wrote anywhere. Redis writes each change into its log, so what was deleted since is there too. */
export const everythingKept = () => ({
  postgres: compose(["exec", "-T", "postgres", "pg_dump", "-U", "postgres", "--data-only", "sentinel"]),
  redis: compose(["exec", "-T", "redis", "sh", "-c", "cat /data/appendonlydir/*"]),
  logs: compose(["logs", "--no-color", "engine"]),
});
