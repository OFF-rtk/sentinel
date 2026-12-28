import { NO_STORE, refuseUnlessAdmin } from "@/lib/access";
import { pool } from "@/lib/database";
import { SUMMARY } from "@/lib/records";

const feed = (total: string, place: string, from: string) => `
  SELECT l.id, l.app, l.event_id, l.created_at, s.summary AS payload, ${total} AS total,
    CASE WHEN r.outcome IS NOT NULL THEN jsonb_build_object('outcome', r.outcome, 'recommendation', r.recommendation) END AS review
  FROM (SELECT a.id, a.app, a.event_id, a.created_at, a.payload, ${place} AS place
    FROM ${from} ORDER BY place, a.created_at DESC, a.id DESC LIMIT 25) AS l
  CROSS JOIN LATERAL ${SUMMARY} AS s
  LEFT JOIN auditor.reviews r ON r.event_id = l.event_id AND r.app = l.app
  ORDER BY l.place, l.created_at DESC, l.id DESC`;
const NEWEST = feed("NULL::int", "1", "engine.audit_logs a");
// Blocks first, so that many lighter cases can't push one out of the list
const WAITING = feed("(SELECT count(*)::int FROM auditor.reviews w JOIN engine.audit_logs USING (app, event_id) WHERE w.outcome = 'WAITS_FOR_PERSON')",
  "CASE w.engine_decision WHEN 'BLOCK' THEN 1 WHEN 'CHALLENGE' THEN 2 ELSE 3 END",
  "engine.audit_logs a JOIN auditor.reviews w ON w.event_id = a.event_id AND w.app = a.app AND w.outcome = 'WAITS_FOR_PERSON'");

/** The live feed: summaries of the newest 25 audit records. With ?waiting=1: the first 25 that wait for a
 *  person, the engine's blocks first, each with the total. */
export async function GET(request: Request) {
  const refused = await refuseUnlessAdmin(request.headers);
  if (refused) return refused;

  const waiting = new URL(request.url).searchParams.has("waiting");
  const { rows } = await pool.query(waiting ? WAITING : NEWEST);
  return Response.json(rows, { headers: NO_STORE });
}
