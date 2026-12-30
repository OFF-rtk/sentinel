import { asPerson, filterFor, getPerson, NO_STORE, ofTheirApps } from "@/lib/access";
import { caseIn } from "@/lib/person";
import { MAX_WHOLE, SUMMARY } from "@/lib/records";

// The open page asks every 2 seconds, so a very large record is sent as its summary and its beginning
const CASE_FILE = `
  SELECT l.app, l.event_id, l.created_at,
    CASE WHEN whole.characters <= ${MAX_WHOLE} THEN l.payload ELSE (SELECT summary FROM ${SUMMARY} AS s) END AS payload,
    CASE WHEN whole.characters > ${MAX_WHOLE} THEN jsonb_build_object('characters', whole.characters, 'start', whole.start) END AS cut
  FROM engine.audit_logs l
  CROSS JOIN LATERAL (SELECT length(t) AS characters, left(t, 20000) AS start FROM CAST(l.payload AS text) AS t) AS whole
  WHERE l.event_id = $1 AND ${ofTheirApps("l.app", "$2")}`;

// Its own block, or for a try during a block the one that stopped it
const BLOCK = `
  SELECT b.event_id, b.reason, b.ends_at, b.ends_at <= now() AS ended, b.created_at <= now() - interval '24 hours' AS over,
    CASE WHEN f.event_id IS NOT NULL THEN jsonb_build_object('analyst', f.analyst, 'reason', f.reason, 'at', f.lifted_at) END AS lift
  FROM engine.audit_logs l
  JOIN engine.blocks b ON b.app = l.app AND (b.event_id = l.event_id
    OR (l.payload #>> '{sentinel_analysis,decision}' = 'BLOCK' AND b.session_id = l.payload #>> '{actor,session_id}'
      AND l.created_at BETWEEN b.created_at AND b.ends_at))
  LEFT JOIN dashboard.lifts f ON f.event_id = b.event_id AND f.app = b.app
  WHERE l.event_id = $1 AND l.app = $2
  ORDER BY b.event_id = l.event_id DESC, b.created_at DESC LIMIT 1`;

// The open page asks every 2 seconds: that is one look per half hour, not 900
const LOOK = `
  INSERT INTO dashboard.looks (event_id, app, analyst) SELECT $1, $2, $3
  WHERE NOT EXISTS (SELECT FROM dashboard.looks WHERE event_id = $1 AND app = $2 AND analyst = $3 AND looked_at > now() - interval '30 minutes')`;

/** One investigation: the audit record, the steps of its review so far, its result, and what people did. Nobody gets it without being noted. */
export async function GET(request: Request, { params }: { params: Promise<{ id: string }> }) {
  const person = await getPerson(request.headers);
  if (person instanceof Response) return person;

  const id = await caseIn(params);
  const found = await asPerson(person.token, async (db) => {
    const { rows: [log] } = await db.query(CASE_FILE, [id, filterFor(person)]);
    if (!log) return null;
    const ofRecord = [id, log.app];
    await db.query(LOOK, [...ofRecord, person.email]);
    // The steps are numbered within the case: their own numbers count those of all apps
    const traces = await db.query("SELECT row_number() OVER (ORDER BY id)::text AS id, event_id, agent_role, status, output, created_at FROM auditor.agent_traces "
      + "WHERE event_id = $1 AND app = $2 ORDER BY agent_traces.id", ofRecord);
    const reviews = await db.query("SELECT outcome, recommendation, reason FROM auditor.reviews WHERE event_id = $1 AND app = $2", ofRecord);
    const verdicts = await db.query("SELECT verdict, reason, analyst, judged_at AS at FROM dashboard.verdicts WHERE event_id = $1 AND app = $2", ofRecord);
    const blocks = await db.query(BLOCK, ofRecord);
    const looks = await db.query("SELECT analyst, looked_at AS at FROM dashboard.looks WHERE event_id = $1 AND app = $2 ORDER BY looked_at DESC, id DESC LIMIT 20", ofRecord);
    return { log, traces: traces.rows, review: reviews.rows[0] ?? null, verdict: verdicts.rows[0] ?? null, block: blocks.rows[0] ?? null, looks: looks.rows };
  });
  // The same answer for a record of another app: it says nothing about whether there is one
  return found ? Response.json(found, { headers: NO_STORE }) : Response.json({ error: "No such record" }, { status: 404, headers: NO_STORE });
}
