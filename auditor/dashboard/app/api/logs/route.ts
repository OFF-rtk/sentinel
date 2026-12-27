import { NO_STORE, refuseUnlessAdmin } from "@/lib/access";
import { pool } from "@/lib/database";
import { SUMMARY } from "@/lib/records";

const feed = (which: string) => `
  SELECT l.id, l.event_id, l.created_at, s.summary AS payload,
    CASE WHEN r.outcome IS NOT NULL THEN jsonb_build_object('outcome', r.outcome, 'recommendation', r.recommendation) END AS review
  FROM (SELECT id, event_id, created_at, payload FROM engine.audit_logs ${which} ORDER BY created_at DESC, id DESC LIMIT 25) AS l
  CROSS JOIN LATERAL ${SUMMARY} AS s
  LEFT JOIN auditor.reviews r ON r.event_id = l.event_id
  ORDER BY l.created_at DESC, l.id DESC`;
const NEWEST = feed("");
const WAITING = feed("WHERE event_id IN (SELECT event_id FROM auditor.reviews WHERE outcome = 'WAITS_FOR_PERSON')");

/** The live feed: summaries of the newest 25 audit records. With ?waiting=1, of those that wait for a person. */
export async function GET(request: Request) {
  const refused = await refuseUnlessAdmin(request.headers);
  if (refused) return refused;

  const waiting = new URL(request.url).searchParams.has("waiting");
  const { rows } = await pool.query(waiting ? WAITING : NEWEST);
  return Response.json(rows, { headers: NO_STORE });
}
