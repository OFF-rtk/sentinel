/** Which browser is this, and which session of Sentinel belongs to it. The browser gets two random numbers, never the session (D-080, D-090). */
import { randomBytes } from "node:crypto";
import type { IncomingMessage, ServerResponse } from "node:http";

export interface Visit {
  session: string | null; // Sentinel's
  user: string | null; // whose the session is, once it has a user
  loggedIn: boolean;
  batch: number; // the last one Sentinel has
  open: boolean; // the next one was sent, and nobody knows whether it arrived
  blockedUntil: number; // 0: not blocked. Kept here too, so that an outage doesn't end a block
  taken?: string[]; // the page's own numbers of the last batches that Sentinel took. A visit stored by an earlier version has none
}
export const newVisit = (): Visit => ({ session: null, user: null, loggedIn: false, batch: 0, open: false, blockedUntil: 0 });

/** Where visits are kept. An app with several processes gives its own, such as Redis. `seconds`: how long it has to be kept. */
export interface Store {
  get(id: string): Promise<Visit | undefined>;
  set(id: string, visit: Visit, seconds: number): Promise<void>;
  delete(id: string): Promise<void>;
}
export const KEPT_FOR = 2 * 3600; // longer than a session without use (30 minutes) and a block (1 hour)

/**
 * The app's own storage, with an end to each call. One that hangs would else hold up its visit, and its share of what may be under way, until a restart.
 * A `set` that was given up can still arrive later and bring back an older visit. Sentinel itself knows the block and the last batch.
 */
export class InTime implements Store {
  constructor(private readonly store: Store, private readonly most = 2_000) {}

  get(id: string): Promise<Visit | undefined> { return this.ends(async () => this.store.get(id)); }
  set(id: string, visit: Visit, seconds: number): Promise<void> { return this.ends(async () => this.store.set(id, visit, seconds)); }
  delete(id: string): Promise<void> { return this.ends(async () => this.store.delete(id)); }

  private async ends<T>(call: () => Promise<T>): Promise<T> {
    let timer: NodeJS.Timeout | undefined;
    const late = new Promise<never>((_, fail) => { timer = setTimeout(() => fail(Object.assign(new Error(), { name: "your own storage was too slow" })), this.most); });
    try { return await Promise.race([call(), late]); } finally { clearTimeout(timer); }
  }
}

export class Memory implements Store {
  private readonly visits = new Map<string, { visit: Visit; ends: number }>(); // the one used last is last
  constructor(private readonly most = 100_000) {}

  async get(id: string): Promise<Visit | undefined> {
    const kept = this.visits.get(id);
    return kept && kept.ends > Date.now() ? { ...kept.visit } : undefined;
  }

  async set(id: string, visit: Visit, seconds: number): Promise<void> {
    this.visits.delete(id);
    this.visits.set(id, { visit: { ...visit }, ends: Date.now() + seconds * 1000 });
    for (const [oldest, { ends }] of this.visits) {
      if (ends > Date.now() && this.visits.size <= this.most) break;
      this.visits.delete(oldest);
    }
  }

  async delete(id: string): Promise<void> { this.visits.delete(id); }
}

/** One thing after the other for each visit, so that the batches stay in order and a question comes after the behaviour before it. */
export class Queue {
  private readonly waiting = new Map<string, { last: Promise<unknown>; length: number }>();

  length(id: string): number { return this.waiting.get(id)?.length ?? 0; }

  run<T>(id: string, work: () => Promise<T>): Promise<T> {
    const line = this.waiting.get(id) ?? { last: Promise.resolve(), length: 0 };
    this.waiting.set(id, line);
    line.length++;
    const result = line.last.then(work);
    line.last = result.catch(() => {}).then(() => { if (--line.length === 0) this.waiting.delete(id); });
    return result;
  }
}

export interface Browser { device: string; visit: string; isNew: boolean }
const OURS = /^[\w-]{43}$/;
const number = () => randomBytes(32).toString("base64url");

export class Cookies {
  private readonly known = new WeakMap<IncomingMessage, Browser>(); // so that two calls in one request mean the same new browser
  private readonly forgotten = new WeakSet<IncomingMessage>();
  private readonly prefix: string;
  constructor(private readonly secure: boolean, private readonly problem: (text: string) => void) {
    this.prefix = secure ? "__Host-sentinel_" : "sentinel_"; // with __Host- no other site of the same domain can set it
  }

  /** `exists`: does our storage know this visit? A number that somebody made up is never taken over. */
  async read(req: IncomingMessage, res: ServerResponse, exists: (visit: string) => Promise<boolean>): Promise<Browser> {
    const earlier = this.known.get(req);
    if (earlier) return earlier;
    const sent = new Map((req.headers.cookie ?? "").split(";").map((c) => c.trim().split("=", 2) as [string, string]));
    const [device, visit] = ["device", "visit"].map((name) => sent.get(this.prefix + name) ?? "") as [string, string];
    const now = { device: OURS.test(device) ? device : number(), visit, isNew: false };
    // A visit without its device was taken from somewhere else, or its other cookie is gone: either way a new one
    if (now.device !== device || !OURS.test(visit) || this.forgotten.has(req) || !(await exists(visit))) Object.assign(now, { visit: number(), isNew: true });
    const parallel = this.known.get(req); // another call of the same request was faster
    if (parallel) return parallel;
    this.known.set(req, now);
    if (now.device !== device) this.write(res, "device", now.device, 400 * 86_400); // as long as browsers allow
    if (now.visit !== visit) this.write(res, "visit", now.visit);
    return now;
  }

  forget(req: IncomingMessage, res: ServerResponse): void {
    this.known.delete(req);
    this.forgotten.add(req); // what this request still asks is a new visit
    this.write(res, "visit", "", 0);
  }

  private write(res: ServerResponse, name: string, value: string, seconds?: number): void {
    if (res.headersSent) return this.problem("the answer has begun already, so the browser gets no cookie. Ask before you answer");
    const line = `${this.prefix}${name}=${value}; Path=/${seconds === undefined ? "" : `; Max-Age=${seconds}`}${this.secure ? "; Secure" : ""}; HttpOnly; SameSite=Lax`;
    const others = [res.getHeader("set-cookie") ?? []].flat().map(String).filter((c) => !c.startsWith(`${this.prefix}${name}=`));
    res.setHeader("set-cookie", [...others, line]);
  }
}
