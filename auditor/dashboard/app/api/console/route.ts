import { askEngine } from "@/lib/console";

/** A question to the engine with a test key, for everybody who has one. Needs no login. */
export const POST = (request: Request) => askEngine(request);
