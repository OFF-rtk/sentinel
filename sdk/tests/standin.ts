/** A stand-in for Sentinel that keeps what it gets and answers as the test wants. The real one is asked in tests/engine. */
import { createServer, type IncomingMessage, type Server, type ServerResponse } from "node:http";
import type { AddressInfo } from "node:net";

export interface Got { address: string; body: any; key: string | undefined }
type Reply = (res: ServerResponse, got: Got) => void;

export const json = (status: number, body: unknown): Reply => (res) => {
  res.writeHead(status, { "content-type": "application/json" }).end(JSON.stringify(body));
};
export const refuse = (status: number, word: string): Reply => json(status, { error: { word, says: "x", more: "x" } });
export const decision = (what: string, more: object = {}): Reply => json(200, {
  decision: what, reasons: what === "allow" ? [] : ["unknown_device"], missing: [], proofs: what === "challenge" ? ["code", "passkey"] : [],
  reference: "evt_1", counts_until: new Date(Date.now() + (what === "block" ? 3600_000 : 300_000)).toISOString(), test: false, ...more,
});
export const silence: Reply = () => {};
export const later = (wait: number, reply: Reply): Reply => (res, got) => { setTimeout(() => reply(res, got), wait); };
export const taken: Reply = (res) => { res.writeHead(204).end(); };

export class StandIn {
  got: Got[] = [];
  /** By the last part of the address: sessions, behaviour, decisions, outcomes. A list is used up one by one, its last one stays. */
  replies: Record<string, Reply | Reply[]> = {};
  private sessions = 0;
  private server!: Server;
  url = "";

  async start(port = 0): Promise<this> {
    this.server = createServer((req, res) => void this.answer(req, res));
    await new Promise<void>((done) => this.server.listen(port, "127.0.0.1", done));
    this.url = `http://127.0.0.1:${(this.server.address() as AddressInfo).port}`;
    return this;
  }

  async stop(): Promise<void> {
    this.server.closeAllConnections();
    await new Promise((done) => this.server.close(done));
  }

  to(what: string): any[] {
    return this.got.filter((g) => g.address.endsWith(`/${what}`)).map((g) => g.body);
  }

  private async answer(req: IncomingMessage, res: ServerResponse): Promise<void> {
    let text = "";
    for await (const part of req) text += part;
    const got = { address: req.url!, body: JSON.parse(text), key: req.headers.authorization };
    this.got.push(got);
    const what = got.address.split("/").at(-1)!;
    const wanted = this.replies[what];
    const reply = Array.isArray(wanted) ? (wanted.length > 1 ? wanted.shift()! : wanted[0]!) : wanted;
    if (reply) return reply(res, got);
    if (what === "sessions") return json(201, { session: `ses_${++this.sessions}`, test: false })(res, got);
    if (what === "decisions") return decision("allow")(res, got);
    res.writeHead(204).end();
  }
}
