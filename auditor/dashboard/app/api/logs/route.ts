import { NO_STORE, refuseUnlessAdmin } from "@/lib/access";
import { pool } from "@/lib/database";

/** The live feed: the newest 25 audit records. */
export async function GET(request: Request) {
  const refused = await refuseUnlessAdmin(request.headers);
  if (refused) return refused;

  const { rows } = await pool.query(
    "SELECT id, event_id, created_at, payload FROM engine.audit_logs ORDER BY created_at DESC, id DESC LIMIT 25");
  return Response.json(rows, { headers: NO_STORE });
}
