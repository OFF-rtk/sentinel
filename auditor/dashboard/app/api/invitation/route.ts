import { answerInvitation } from "@/lib/people";

/** The only route besides the login that needs no login: the link is the proof. */
export const POST = (request: Request) => answerInvitation(request);
