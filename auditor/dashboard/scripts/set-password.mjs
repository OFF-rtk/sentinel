// Gives an analyst a new random password, shows it once, and ends their open sessions.
//
//   docker compose exec dashboard node scripts/set-password.mjs analyst@example.com
import { randomBytes } from "node:crypto";
import { hashPassword } from "better-auth/crypto";
import pg from "pg";

const email = process.argv[2]?.toLowerCase();
if (!email) {
  console.error("Usage: node scripts/set-password.mjs <email>");
  process.exit(1);
}

const password = randomBytes(18).toString("base64url");
const client = new pg.Client({ connectionString: process.env.DATABASE_URL });
await client.connect();
try {
  const { rows: [analyst] } = await client.query("SELECT id FROM dashboard.users WHERE email = $1", [email]);
  if (!analyst) {
    console.error(`No analyst has the email ${email}. auditor/dashboard/README.md says how to add one.`);
    process.exit(1);
  }
  await client.query("BEGIN");
  await client.query(
    `INSERT INTO dashboard.accounts (user_id, account_id, provider_id, password)
     VALUES ($1::uuid, $1::text, 'credential', $2)
     ON CONFLICT (provider_id, account_id) DO UPDATE SET password = excluded.password, updated_at = now()`,
    [analyst.id, await hashPassword(password)]);
  await client.query("DELETE FROM dashboard.sessions WHERE user_id = $1", [analyst.id]);
  await client.query("COMMIT");
  console.log(`New password for ${email}: ${password}`);
} finally {
  await client.end();
}
