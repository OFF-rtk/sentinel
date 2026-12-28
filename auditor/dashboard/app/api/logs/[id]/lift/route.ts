import { caseIn, done, liftBlock, readAction, refuse } from "@/lib/person";

const STATUS: Record<string, number> = { no_login: 401, no_reason: 422, no_block: 404, lifted_before: 409, over: 409 };

/** Lift the block that began with this record. Its session goes on at its next question. */
export async function POST(request: Request, { params }: { params: Promise<{ id: string }> }) {
  const action = await readAction(request);
  if (action instanceof Response) return action;
  const result = await liftBlock(action.token, await caseIn(params), action.reason);
  return result === "lifted" ? done(result) : refuse(result, STATUS[result] ?? 500);
}
