/** A small app that uses the server code, and somebody who visits it with a browser that keeps cookies. */
import { createServer, type IncomingMessage, type Server, type ServerResponse } from "node:http";
import type { AddressInfo } from "node:net";
import { Sentinel } from "../dist/server/index.js";

export const SETTINGS = { actions: {
  "login": { strictness: "normal", without_answer: "ask_for_proof", proofs: ["code", "passkey"] },
  "withdraw": { strictness: "strict", without_answer: "hold", proofs: ["code", "passkey"] },
  "change language": { strictness: "relaxed", without_answer: "go_on", proofs: ["code", "email", "passkey"], sentence: true },
} } as const;

export type Handler = (sentinel: Sentinel, req: IncomingMessage, res: ServerResponse) => Promise<unknown>;

export class Shop {
  problems: string[] = [];
  sentinel: Sentinel;
  private server!: Server;
  url = "";
  handler: Handler = async () => null;

  constructor(sentinelUrl: string, options: object = {}) {
    this.sentinel = new Sentinel({ url: sentinelUrl, key: "sentinel_secret-key-of-the-shop", settings: SETTINGS, secureCookies: false,
      onProblem: (problem: string) => this.problems.push(problem), ...options } as any);
  }

  async start(): Promise<this> {
    this.server = createServer(async (req, res) => {
      try {
        if (await this.sentinel.route(req, res)) return;
        const result = await this.handler(this.sentinel, req, res);
        if (res.writableEnded) return;
        res.setHeader("content-type", "application/json");
        res.end(JSON.stringify(result ?? null));
      } catch (error) {
        res.writeHead(500).end(String(error));
      }
    });
    await new Promise<void>((done) => this.server.listen(0, "127.0.0.1", done));
    this.url = `http://127.0.0.1:${(this.server.address() as AddressInfo).port}`;
    return this;
  }

  async stop(): Promise<void> {
    this.server.closeAllConnections();
    await new Promise((done) => this.server.close(done));
  }
}

export class Visitor {
  cookies = new Map<string, string>();
  lastSetCookies: string[] = [];
  constructor(private shop: Shop) {}

  async request(path: string, init: RequestInit = {}): Promise<Response> {
    const cookie = [...this.cookies].map(([k, v]) => `${k}=${v}`).join("; ");
    const reply = await fetch(this.shop.url + path, { ...init, headers: { "user-agent": "Test browser", ...(cookie ? { cookie } : {}), ...init.headers } });
    this.lastSetCookies = reply.headers.getSetCookie();
    for (const line of this.lastSetCookies) {
      const [name, value] = line.split(";")[0]!.split("=") as [string, string];
      if (/Max-Age=0/i.test(line)) this.cookies.delete(name); else this.cookies.set(name, value);
    }
    return reply;
  }

  /** One request to the app in which the handler runs. */
  async does(handler: Handler): Promise<any> {
    this.shop.handler = handler;
    const reply = await this.request("/do");
    if (!reply.ok) throw new Error(await reply.text());
    return reply.json();
  }

  ask(question: object): Promise<any> {
    return this.does((s, req, res) => s.ask(req, res, { action: "withdraw", user: "u-1", role: "customer", ...question } as any));
  }

  login(user = "u-1"): Promise<any> {
    return this.does((s, req, res) => s.loggedIn(req, res, user));
  }

  behave(body: unknown = BATCH, headers: Record<string, string> = {}): Promise<Response> {
    return this.request("/sentinel/behaviour", { method: "POST", headers: { "content-type": "application/json", ...headers }, body: JSON.stringify(body) });
  }
}

export const BATCH = { keys: [{ press: 5, kind: "letter", down: 1000.5, up: 1080 }], pointer: [{ kind: "move", x: 1, y: 2, at: 1100 }] };
