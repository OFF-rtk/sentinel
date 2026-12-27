import { NO_STORE, refuseUnlessAdmin } from "@/lib/access";
import { pool } from "@/lib/database";

/** One investigation: the audit record and the steps of its review so far. */
export async function GET(request: Request, { params }: { params: Promise<{ id: string }> }) {
  const refused = await refuseUnlessAdmin(request.headers);
  if (refused) return refused;

  const { id } = await params;
  const [logs, traces] = await Promise.all([
    pool.query("SELECT id, event_id, created_at, payload FROM engine.audit_logs WHERE event_id = $1", [id]),
    pool.query("SELECT id, event_id, agent_role, status, output, created_at FROM auditor.agent_traces "
      + "WHERE event_id = $1 ORDER BY id", [id]),
  ]);
  if (!logs.rowCount) return Response.json({ error: "No such record" }, { status: 404, headers: NO_STORE });
  return Response.json({ log: logs.rows[0], traces: traces.rows }, { headers: NO_STORE });
}
