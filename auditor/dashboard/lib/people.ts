import { createHash, randomBytes } from "node:crypto";
import { hashPassword } from "better-auth/crypto";
import { ask } from "./apps";
import { readFromAnybody, readFromAdmin, refuse } from "./person";

/** `invited_until`: the end of their link, null when there is none. It may be over */
export type Person = { id: string; email: string; role: string; apps: string[]; invited_until: string | null; can_log_in: boolean };
export type People = { people: Person[]; apps: string[] };

export const SHORTEST = 12, LONGEST = 128; // characters of a password. The login library takes no longer one

const hashOf = (token: string) => createHash("sha256").update(token).digest();

/** Makes a link here. The database gets its hash, and this answer is the only place where the link is ever shown. */
export async function changeWithLink(request: Request, call: "invite" | "new_link", values: (body: Record<string, unknown>) => unknown[]) {
  const sent = await readFromAdmin(request);
  if (sent instanceof Response) return sent;
  const token = randomBytes(32).toString("base64url");
  // After the "#", so a browser doesn't send it with the address, and no server writes it down
  return ask(call, sent.token, [...values(sent.body), hashOf(token)], { link: `${new URL("/invitation", process.env.BETTER_AUTH_URL)}#${token}` });
}

/** For whoever has a link: without a password it says for whom it is, with one it lets them in. */
export async function answerInvitation(request: Request) {
  const body = await readFromAnybody(request);
  if (body instanceof Response) return body;
  const { token, password } = body;
  if (typeof token !== "string") return refuse("no_invitation", 404);
  const hash = hashOf(token);
  const invitation = await ask("open_invitation", hash, []); // first, so that a stranger can't keep us busy with passwords
  if (!invitation.ok || password === undefined) return invitation;
  if (typeof password !== "string" || password.length < SHORTEST || password.length > LONGEST) return refuse("bad_password", 422);
  return ask("accept_invitation", hash, [await hashPassword(password)]);
}
