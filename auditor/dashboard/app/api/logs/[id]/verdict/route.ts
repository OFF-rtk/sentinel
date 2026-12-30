import { pool } from "@/lib/database";
import { done, readAction, refuse } from "@/lib/person";

/** A person's own judgement of a case. It is kept beside the AI's recommendation and changes nothing else. The first one stays. */
export async function POST(request: Request, { params }: { params: Promise<{ id: string }> }) {
  const action = await readAction(request);
  if (action instanceof Response) return action;
  const { verdict } = action.body;
  if (verdict !== "ALLOW" && verdict !== "BLOCK") return refuse("no_verdict", 422);

  const { id } = await params;
  const saved = await pool.query("INSERT INTO dashboard.verdicts (event_id, app, verdict, reason, analyst) "
    + "SELECT event_id, app, $2, $3, $4 FROM engine.audit_logs WHERE event_id = $1 ON CONFLICT DO NOTHING", [id, verdict, action.reason, action.email]);
  if (saved.rowCount) return done("saved");
  const judged = await pool.query("SELECT FROM dashboard.verdicts WHERE event_id = $1", [id]);
  return judged.rowCount ? refuse("judged_before", 409) : refuse("no_record", 404);
}
