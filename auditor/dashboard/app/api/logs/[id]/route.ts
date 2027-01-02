import { NO_STORE, refuseUnlessAdmin } from "@/lib/access";
import { pool } from "@/lib/database";
import { MAX_WHOLE, SUMMARY } from "@/lib/records";

// The open page asks every 2 seconds, so a very large record is sent as its summary and its beginning
const CASE_FILE = `
  SELECT l.id, l.app, l.event_id, l.created_at,
    CASE WHEN whole.characters <= ${MAX_WHOLE} THEN l.payload ELSE (SELECT summary FROM ${SUMMARY} AS s) END AS payload,
    CASE WHEN whole.characters > ${MAX_WHOLE} THEN jsonb_build_object('characters', whole.characters, 'start', whole.start) END AS cut
  FROM engine.audit_logs l
  CROSS JOIN LATERAL (SELECT length(t) AS characters, left(t, 20000) AS start FROM CAST(l.payload AS text) AS t) AS whole
  WHERE l.event_id = $1`;

/** One investigation: the audit record, the steps of its review so far, and its result. */
export async function GET(request: Request, { params }: { params: Promise<{ id: string }> }) {
  const refused = await refuseUnlessAdmin(request.headers);
  if (refused) return refused;

  const { id } = await params;
  const logs = await pool.query(CASE_FILE, [id]);
  if (!logs.rowCount) return Response.json({ error: "No such record" }, { status: 404, headers: NO_STORE });
  const ofRecord = [id, logs.rows[0].app];
  const [traces, reviews] = await Promise.all([
    pool.query("SELECT id, event_id, agent_role, status, output, created_at FROM auditor.agent_traces "
      + "WHERE event_id = $1 AND app = $2 ORDER BY id", ofRecord),
    pool.query("SELECT outcome, recommendation, reason FROM auditor.reviews WHERE event_id = $1 AND app = $2", ofRecord),
  ]);
  return Response.json({ log: logs.rows[0], traces: traces.rows, review: reviews.rows[0] ?? null }, { headers: NO_STORE });
}
