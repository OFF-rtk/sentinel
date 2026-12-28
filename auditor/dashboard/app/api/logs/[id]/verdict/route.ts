import { asPerson, filterFor, ofTheirApps } from "@/lib/access";
import { caseIn, done, readAction, refuse } from "@/lib/person";

/** A person's own judgement of a case. It is kept beside the AI's recommendation and changes nothing else. The first one stays. */
export async function POST(request: Request, { params }: { params: Promise<{ id: string }> }) {
  const action = await readAction(request);
  if (action instanceof Response) return action;
  const { verdict } = action.body;
  if (verdict !== "ALLOW" && verdict !== "BLOCK") return refuse("no_verdict", 422);

  const id = await caseIn(params);
  return asPerson(action.token, async (db) => {
    const saved = await db.query("INSERT INTO dashboard.verdicts (event_id, app, verdict, reason, analyst) SELECT event_id, app, $2, $3, $4 FROM engine.audit_logs "
      + `WHERE event_id = $1 AND ${ofTheirApps("app", "$5")} ON CONFLICT DO NOTHING`, [id, verdict, action.reason, action.email, filterFor(action)]);
    if (saved.rowCount) return done("saved");
    const judged = await db.query(`SELECT FROM dashboard.verdicts WHERE event_id = $1 AND ${ofTheirApps("app", "$2")}`, [id, filterFor(action)]);
    return judged.rowCount ? refuse("judged_before", 409) : refuse("no_record", 404);
  });
}
