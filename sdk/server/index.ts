/** Sentinel for an app's server: the public names. How to use them: docs/quickstart.md, everything: sdk/README.md. */
import type { IncomingMessage, ServerResponse } from "node:http";

export type Do = "go_on" | "ask_for_proof" | "hold" | "stop";
export type Proof = "code" | "email" | "passkey";
export interface Answer { do: Do; proofs: Proof[]; test: boolean; record: { decision: string | null; reasons: string[]; missing: string[]; reference: string | null; problem: string | null } }

const later = (): never => { throw new Error("not built yet"); };

export class Sentinel {
  readonly test = false;
  constructor(readonly options: any) {}
  async route(_req: IncomingMessage, _res: ServerResponse, _next?: () => void): Promise<boolean> { return later(); }
  async ask(_req: IncomingMessage, _res: ServerResponse, _question: any): Promise<Answer> { return later(); }
  async loggedIn(_req: IncomingMessage, _res: ServerResponse, _user: string): Promise<void> { later(); }
  async loginFailed(_req: IncomingMessage, _res: ServerResponse, _user: string | null): Promise<void> { later(); }
  async proofFailed(_req: IncomingMessage, _res: ServerResponse, _user: string | null, _proof: Proof): Promise<void> { later(); }
  async fraud(_user: string, _reference: string): Promise<void> { later(); }
  async forget(_req: IncomingMessage, _res: ServerResponse): Promise<void> { later(); }
}
