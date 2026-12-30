/** A stand-in for the engine: it answers a question as engine/v1 does, and keeps what it got. The real one is tested in engine/tests/v1. */
import { createServer, type IncomingHttpHeaders } from "node:http";
import type { AddressInfo } from "node:net";

export const TEST_KEY = `sentinel_test_${"t".repeat(43)}`, REAL_KEY = `sentinel_${"r".repeat(43)}`;
/** A real key that looks like one for tests. None is made like this, but only the engine can know. */
export const DISGUISED = `sentinel_test_${"d".repeat(43)}`;

export async function startEngine() {
  const got: { method: string; url: string; headers: IncomingHttpHeaders; body: Record<string, unknown> }[] = [];
  let next: { status: number; headers?: Record<string, string>; text: string } | null = null;
  const server = createServer(async (request, response) => {
    let text = "";
    for await (const part of request) text += part;
    const body = JSON.parse(text || "{}");
    got.push({ method: request.method!, url: request.url!, headers: request.headers, body });
    const send = (status: number, answer: unknown) => response.writeHead(status, { "content-type": "application/json" }).end(JSON.stringify(answer));
    const refuse = (status: number, word: string) => send(status, { error: { word, says: `It says ${word}.`, more: `https://github.com/OFF-rtk/sentinel/blob/main/docs/api/errors.md#${word}` } });
    if (next) {
      const { status, headers, text } = next;
      next = null;
      return void response.writeHead(status, headers).end(text);
    }
    const key = request.headers.authorization?.replace("Bearer ", "");
    if (key !== TEST_KEY && key !== DISGUISED) return void refuse(401, "key_needed");
    if (body.action !== "login") return void refuse(422, "unknown_action");
    if (key === DISGUISED) return void refuse(422, "test_only");
    send(200, { decision: body.test_answer, reasons: [], missing: [], proofs: [], sentence: null, reference: "evt_test_1", counts_until: "2026-12-29T10:05:00Z", test: true });
  }).listen(0, "127.0.0.1");
  await new Promise((done) => server.once("listening", done));
  return {
    got,
    url: `http://127.0.0.1:${(server.address() as AddressInfo).port}`,
    /** What it says next time instead. */
    says: (status: number, text: string, headers?: Record<string, string>) => { next = { status, text, headers }; },
    stop: () => new Promise((done) => { server.close(done); server.closeAllConnections(); }),
  };
}
