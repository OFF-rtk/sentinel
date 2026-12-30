import { asPerson, filterFor, getPerson, NO_STORE, ofTheirApps } from "@/lib/access";

// The reason is the one that engine.end_waiting() writes (db/migrations/0020_data_has_an_end.sql). A flood of one user has another reason: it is a
// case of its own, and waits for a person
const NEVER = `SELECT count(*)::int AS count FROM auditor.reviews r
  WHERE r.outcome = 'NOT_REVIEWED' AND r.engine_decision = 'ALLOW' AND r.created_at > now() - interval '7 days'
    AND r.reason LIKE 'There was no review within 24 hours%' AND ${ofTheirApps("r.app", "$1")}`;

/** How many allowed actions of the last 7 days ended without a review, in the apps of whoever asks. */
export async function GET(request: Request) {
  const person = await getPerson(request.headers);
  if (person instanceof Response) return person;
  const { rows } = await asPerson(person.token, (db) => db.query(NEVER, [filterFor(person)]));
  return Response.json(rows[0], { headers: NO_STORE });
}
