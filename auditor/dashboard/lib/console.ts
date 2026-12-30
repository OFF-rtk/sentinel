import { createHash } from "node:crypto";
import { NO_STORE } from "./access";
import { limitOf } from "./limit";
import { readFromAnybody, refuse } from "./person";
import { looksLikeTestKey } from "./testKey";

/** Strangers share one limit, because nothing tells their addresses apart reliably. A key that worked has its own, so they can't shut out whoever is at work. */
const strangerMay = limitOf(10), keyMay = limitOf(20);
const worked = new Set<string>(); // hashes of test keys that the engine took. The admin makes them, so they are few

type Answer = { test?: unknown; error?: { word?: unknown } } | null;

/**
 * The console's one way to the engine (D-141): always POST /v1/decisions, always a key that looks like one for tests, always with a `test_answer`.
 * Only the engine knows whether a key is for tests. It refuses a `test_answer` from a real key before it judges anything, so even a real key that got here could do nothing.
 * The key goes into this one request. It is never written down.
 */
export async function askEngine(request: Request): Promise<Response> {
  const sent = await readFromAnybody(request);
  if (sent instanceof Response) return sent;
  const { key } = sent, question = sent.question as { test_answer?: unknown } | null | undefined;
  if (typeof key !== "string" || !looksLikeTestKey(key)) return refuse("no_test_key", 422);
  if (typeof question?.test_answer !== "string") return refuse("no_test_answer", 422);
  let body: string;
  try {
    body = JSON.stringify(question);
  } catch {
    return refuse("too_large", 422); // nested too deep to be written as text again
  }

  const hash = createHash("sha256").update(key).digest("hex");
  if (!(worked.has(hash) ? keyMay(hash) : strangerMay("all"))) return refuse("too_many_tries", 429);

  let status: number, answer: Answer;
  try {
    const reply = await fetch(new URL("/v1/decisions", process.env.SENTINEL_ENGINE_URL), {
      method: "POST", headers: { Authorization: `Bearer ${key}`, "Content-Type": "application/json" }, body,
      redirect: "error", cache: "no-store", signal: AbortSignal.timeout(5000),
    });
    status = reply.status;
    answer = await reply.json();
  } catch (error) {
    console.error("The console got no answer from the engine:", (error as Error).name); // not its text: nobody knows what is in it
    return refuse("engine_away", 502);
  }
  if (status === 401) worked.delete(hash);
  if (answer?.test === true) worked.add(hash);
  else if (status < 400 || answer?.error?.word === "test_only") return refuse("no_test_key", 422);
  return Response.json({ status, answer }, { headers: NO_STORE });
}
