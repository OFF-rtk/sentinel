/** Sentinel for an app's server: the public names. How to use them: docs/quickstart.md, everything: sdk/README.md. */
import { randomUUID } from "node:crypto";
import { readFileSync } from "node:fs";
import type { IncomingMessage, ServerResponse } from "node:http";
import { type Action, type Decision, type Proof, type Role, type Said, type Settings, checkSettings, isAnswer } from "./contract.js";
import { Line, ONE_TRY, type Result } from "./line.js";
import { Reports } from "./reports.js";
import { type Browser, Cookies, KEPT_FOR, Memory, Queue, type Store, type Visit, newVisit } from "./visits.js";

export type { Action, Proof, Role, Settings, WithoutAnswer } from "./contract.js";
export type { Store, Visit } from "./visits.js";

/** What the app does now. Everything but "go_on" means: the action doesn't happen. */
export type Do = "go_on" | "ask_for_proof" | "hold" | "stop";

export interface Answer {
  do: Do;
  /** For "ask_for_proof": any one of them. */
  proofs: Proof[];
  /** For "ask_for_proof" about something harmless: typing this is enough too. Give it to typeSentence() in the page, then ask again. */
  sentence: string | null;
  /** From a test key. */
  test: boolean;
  /** For your own records. Never show it to the user: it would tell an attacker what to change. */
  record: {
    decision: Decision | null; // null: Sentinel gave none, and `do` is the action's own rule
    reasons: string[];
    missing: string[];
    reference: string | null;
    problem: string | null;
  };
}

export interface Question {
  /** Named in your settings. Your code says it, never the page. */
  action: string;
  /** From your own login. null: a login with a name that you don't know. */
  user: string | null;
  role: Role;
  details?: Record<string, unknown>;
  /** Only when they passed this second proof of yours just now, for this action. Never the password. */
  proof?: Proof;
  /** With a test key: the answer you want. */
  testAnswer?: Decision;
}

export interface Options {
  /** Where Sentinel runs, such as http://127.0.0.1:8100. */
  url: string;
  key: string;
  settings: Settings;
  /** The visitor's own address. Needed behind a proxy; without it the address of the connection counts. */
  address?: (req: IncomingMessage) => string | undefined;
  /** Needed when your app runs in several processes. */
  store?: Store;
  /** false: cookies also without https. For your own computer only. */
  secureCookies?: boolean;
  onProblem?: (problem: string) => void;
}

const LOGIN = "login";
const WHOLE = 900; // milliseconds: with a rule to follow, the user waits less than a second (SC-003)
const MOST_WAITING = 5; // batches of one visit
const MOST_BYTES = 1_000_000;
const BLOCK_LASTS = 3_600_000;
const WRONG_SESSION = ["no_session", "login_first", "after_login"]; // a new one helps
const BLOCKED = ["blocked", "still_blocked"];

type Outcome = { said: Said } | { word: string; refused: boolean; blocked?: boolean; where?: string | undefined };

export class Sentinel {
  readonly test: boolean;
  private readonly line: Line;
  private readonly settings: Settings;
  private readonly store: Store;
  private readonly cookies: Cookies;
  private readonly queue = new Queue();
  private readonly reports: Reports;
  private readonly address: (req: IncomingMessage) => string | undefined;
  private readonly tell: (problem: string) => void;
  private readonly told = new Map<string, number>();
  private script: Buffer | undefined;

  constructor(options: Options) {
    if (!options.key) throw new Error("Sentinel: the app's key is missing");
    checkSettings(options.settings);
    this.test = options.key.startsWith("sentinel_test_");
    if (this.test && process.env.NODE_ENV === "production") throw new Error("Sentinel: this is a test key. It protects nothing, so a real app doesn't start with it");
    this.settings = options.settings;
    this.line = new Line(options.url, options.key);
    this.store = options.store ?? new Memory();
    this.tell = options.onProblem ?? ((problem) => console.warn(`Sentinel: ${problem}`));
    this.cookies = new Cookies(options.secureCookies ?? true, (text) => this.problem(text));
    this.reports = new Reports(this.line, (text) => this.problem(text));
    this.address = options.address ?? ((req) => req.socket.remoteAddress);
  }

  /** May this action happen now? It answers within a second, whatever Sentinel does. Call it before you send your own answer. */
  async ask(req: IncomingMessage, res: ServerResponse, question: Question): Promise<Answer> {
    const action = this.check(question);
    const until = performance.now() + WHOLE;
    let blocked = false; // known here, also when Sentinel gives no answer
    const work = async (): Promise<Outcome> => {
      const browser = await this.browser(req, res);
      blocked = isBlocked(await this.store.get(browser.visit));
      return this.queue.run(browser.visit, async () => {
        const visit = await this.load(browser);
        blocked = isBlocked(visit);
        const outcome = await this.decide(req, browser, visit, question, until);
        await this.save(browser, visit).catch((error) => this.problem(`your own storage failed: ${nameOf(error)}`)); // the answer counts all the same
        return outcome;
      });
    };
    const outcome = await inTime(work(), until);
    if ("said" in outcome) {
      const { decision, reasons, missing, proofs, sentence, reference } = outcome.said;
      void this.reports.send();
      const what: Do = decision === "allow" ? "go_on" : decision === "challenge" ? "ask_for_proof" : "stop";
      return { do: what, proofs: what === "ask_for_proof" ? proofs : [], sentence: (what === "ask_for_proof" && sentence) || null, test: this.test, record: { decision, reasons, missing, reference, problem: null } };
    }
    if (!outcome.blocked) this.problem(`no answer about "${question.action}": ${outcome.word}${outcome.where ? ` (${outcome.where})` : ""}`);
    return this.withoutAnswer(action, question, outcome, blocked || outcome.blocked === true);
  }

  /** The action's own rule. A refusal means that Sentinel works and said no to this request, so it never becomes a "go_on" by rule. */
  private withoutAnswer(action: Action, question: Question, outcome: { word: string; refused: boolean }, blocked: boolean): Answer {
    const record = { decision: blocked ? ("block" as const) : null, reasons: [], missing: [], reference: null, problem: outcome.word };
    const answer = (what: Do): Answer => ({ do: what, proofs: what === "ask_for_proof" ? action.proofs : [], sentence: null, test: this.test, record });
    if (blocked || outcome.word === "other_user" || outcome.word === "other_device") return answer("stop"); // somebody took the session along
    const rule = action.without_answer === "go_on" && outcome.refused ? "hold" : action.without_answer;
    if (question.user !== null) {
      const did = { ask_for_proof: "asked_for_proof", hold: "held", go_on: "went_on" }[rule];
      this.reports.add({ outcome: "went_on_without_answer", user: question.user, action: question.action, did }, false);
    }
    return answer(rule === "ask_for_proof" && question.proof ? "go_on" : rule); // the proof that the rule asks for was passed
  }

  /** The password was right and the user is logged in. From here on the session is theirs and nobody else's. */
  async loggedIn(req: IncomingMessage, res: ServerResponse, user: string): Promise<void> {
    await this.inVisit(req, res, async (browser, visit, until) => {
      if (visit.loggedIn && visit.user === user) return;
      if (visit.session && !visit.loggedIn) {
        const result = await this.twice("outcomes", { report: randomUUID(), outcome: "login_worked", session: visit.session, user }, until);
        if (result.kind === "ok") return void Object.assign(visit, { user, loggedIn: true });
        this.problem(`the login was not reported: ${result.word}`);
        if (isBlocked(visit) || (result.kind === "refused" && BLOCKED.includes(result.word))) return;
      }
      if (!isBlocked(visit)) await this.startSession(browser, visit, user, until); // when this fails too, the next request does it
    });
  }

  async loginFailed(req: IncomingMessage, res: ServerResponse, user: string | null): Promise<void> {
    await this.inVisit(req, res, async (_, { session }) => { if (session) this.reports.add({ outcome: "login_failed", user, session }, true); });
  }

  async proofFailed(req: IncomingMessage, res: ServerResponse, user: string | null, proof: Proof): Promise<void> {
    await this.inVisit(req, res, async (_, { session }) => { if (session) this.reports.add({ outcome: "proof_failed", user, session, proof }, true); });
  }

  /** Also weeks later. `reference`: from the record of the answer that let it happen. */
  async fraud(user: string, reference: string): Promise<void> {
    this.reports.add({ outcome: "fraud_confirmed", user, reference }, true);
  }

  /** They logged out, or you ended their login after a "stop". The next login is a new session on the same device. */
  async forget(req: IncomingMessage, res: ServerResponse): Promise<void> {
    await this.inVisit(req, res, async (browser) => {
      await this.store.delete(browser.visit);
      this.cookies.forget(req, res);
      return "gone";
    });
  }

  /**
   * Three addresses for the page: GET /sentinel/browser.js, POST /sentinel/behaviour and POST /sentinel/sentence. True: it was one of them and is answered.
   * It fits into plain Node.js, `if (await sentinel.route(req, res)) return;`, and into Express, `app.use(sentinel.route)`.
   */
  readonly route = async (req: IncomingMessage, res: ServerResponse, next?: () => void): Promise<boolean> => {
    const path = ((req as { originalUrl?: string }).originalUrl ?? req.url ?? "").split("?")[0];
    if (req.method === "GET" && path === "/sentinel/browser.js") {
      this.script ??= readFileSync(new URL("../browser/index.js", import.meta.url));
      res.writeHead(200, { "content-type": "text/javascript; charset=utf-8", "cache-control": "max-age=300", "x-content-type-options": "nosniff" }).end(this.script);
      return true;
    }
    if (req.method === "POST" && path === "/sentinel/behaviour") {
      const status = await this.behaviour(req, res).catch((error) => { this.problem(`a batch failed: ${nameOf(error)}`); return 503; });
      if (status === 413) res.setHeader("connection", "close"); // the rest of it isn't read
      res.writeHead(status).end(); // never why: that is nobody's business in the page
      return true;
    }
    if (req.method === "POST" && path === "/sentinel/sentence") {
      const result = await this.sentence(req, res).catch((error) => { this.problem(`a typed sentence failed: ${nameOf(error)}`); return 503; });
      if (result === 413) res.setHeader("connection", "close");
      if (typeof result === "number") res.writeHead(result).end();
      else res.writeHead(200, { "content-type": "application/json", "cache-control": "no-store" }).end(JSON.stringify(result));
      return true;
    }
    next?.();
    return false;
  };

  private async behaviour(req: IncomingMessage, res: ServerResponse): Promise<number> {
    const body = await fromOurPage(req);
    if (typeof body === "number") return body;
    const batch = body as { keys?: unknown; pointer?: unknown } | null;
    const { keys, pointer } = batch ?? {};
    if (!Array.isArray(keys) || !Array.isArray(pointer) || keys.length > 1_000 || pointer.length > 5_000) return 400;
    const browser = await this.browser(req, res);
    if (this.queue.length(browser.visit) >= MOST_WAITING) return 429;
    return this.queue.run(browser.visit, async () => {
      const visit = await this.load(browser);
      const status = await this.passOn(browser, visit, { keys, pointer });
      await this.save(browser, visit);
      return status;
    });
  }

  /** What was typed goes on to Sentinel and is kept nowhere here. A refusal says only that no try is left, never why. 503: the page may send it again. */
  private async sentence(req: IncomingMessage, res: ServerResponse): Promise<number | { passed: boolean; tries_left: number }> {
    const body = await fromOurPage(req);
    if (typeof body === "number") return body;
    const typed = (body as { typed?: unknown } | null)?.typed;
    if (!Array.isArray(typed) || typed.length > 200 || !typed.every(isTyped)) return 400;
    const browser = await this.browser(req, res);
    if (this.queue.length(browser.visit) >= MOST_WAITING) return 429;
    return this.queue.run(browser.visit, async () => {
      const { session, user } = await this.load(browser);
      if (!session || user === null) return { passed: false, tries_left: 0 };
      const result = await this.twice(`sessions/${session}/sentence`, { user, typed: typed.map(({ character, at }) => ({ character, at })) }, performance.now() + WHOLE);
      if (result.kind === "refused" && result.word === "too_many") return 503;
      if (result.kind === "refused") {
        if (result.word !== "no_sentence") this.problem(`a typed sentence was refused: ${result.word}`);
        return { passed: false, tries_left: 0 };
      }
      const { passed, tries_left } = ((result.kind === "ok" && result.body) || {}) as { passed?: unknown; tries_left?: unknown };
      if (typeof passed === "boolean" && Number.isInteger(tries_left)) return { passed, tries_left: tries_left as number };
      this.problem(`a typed sentence got no answer: ${result.kind === "none" ? result.word : "one that can't be read"}`);
      return 503;
    });
  }

  /** Session, number and user come from here, never from the page (D-080). 503: the page sends the same batch again. */
  private async passOn(browser: Browser, visit: Visit, batch: { keys: unknown[]; pointer: unknown[] }): Promise<number> {
    let renewed = false;
    for (let tries = 0; tries < 3; tries++) {
      if (!visit.session) {
        if (isBlocked(visit)) return 204;
        const started = await this.startSession(browser, visit, visit.user, performance.now() + ONE_TRY);
        if (started.kind !== "ok") return 503;
      }
      const number = visit.batch + 1;
      const result = await this.line.send(`sessions/${visit.session}/behaviour`, { number, ...(visit.user ? { user: visit.user } : {}), ...batch }, performance.now() + ONE_TRY);
      if (result.kind === "ok" && result.body === undefined) {
        Object.assign(visit, { batch: number, open: false });
        return 204;
      }
      const word = result.kind === "ok" ? "an answer that can't be read" : result.word;
      if (word === "old_batch") visit.batch = number; // it did arrive, only its answer got lost
      else if (WRONG_SESSION.includes(word) && !renewed && !isBlocked(visit)) {
        renewed = true;
        visit.session = null;
      } else if (BLOCKED.includes(word)) {
        if (!isBlocked(visit)) visit.blockedUntil = Date.now() + BLOCK_LASTS;
        return 204;
      } else {
        this.problem(`a batch was not taken: ${word}`);
        if (result.kind === "refused" && word !== "too_many") return 400;
        visit.open = true; // the next question says so, and Sentinel sees that something is missing
        return 503;
      }
    }
    return 503;
  }

  private async decide(req: IncomingMessage, browser: Browser, visit: Visit, question: Question, until: number): Promise<Outcome> {
    const { action, user, proof } = question;
    const login = action === LOGIN;
    const fits = login ? !visit.loggedIn && (visit.user === null || visit.user === user) : visit.loggedIn && visit.user === user;
    if (!fits && !isBlocked(visit)) visit.session = null; // a blocked one stays: a new session would get around the block

    const number = randomUUID();
    let proofKept = false;
    for (let renewed = false; ; renewed = true) {
      if (!visit.session) {
        const started = await this.startSession(browser, visit, login ? null : user, until);
        if (started.kind !== "ok") return { word: started.word, refused: started.kind === "refused" };
      }
      if (proof && !proofKept) {
        const report = { report: randomUUID(), outcome: "proof_passed", session: visit.session, user, proof };
        const kept = await this.twice("outcomes", report, Math.min(until, performance.now() + ONE_TRY)); // at once or not at all
        proofKept = kept.kind === "ok";
        if (proofKept) visit.user = user;
        else if (kept.kind !== "ok") this.problem(`the proof was not reported: ${kept.word}`);
      }
      const result = await this.twice("decisions", {
        session: visit.session, question: number, action, user, role: question.role, details: question.details ?? {},
        client: { device: browser.device, address: this.address(req) ?? "", browser: (req.headers["user-agent"] ?? "").replace(/[\x00-\x1f\x7f-\x9f]/g, " ").slice(0, 2048) },
        ...(visit.batch || visit.open ? { last_batch: visit.batch + (visit.open ? 1 : 0) } : {}),
        ...(question.testAnswer ? { test_answer: question.testAnswer } : {}),
      }, until);
      if (result.kind === "none") return { word: result.word, refused: false };
      if (result.kind === "ok") {
        if (!isAnswer(result.body, this.test)) return { word: "an answer that can't be read", refused: true };
        const said = result.body;
        visit.blockedUntil = said.decision === "block" ? Date.parse(said.counts_until) : 0;
        // Sentinel's storage is away: it asks for a proof, and could not keep the one that was just passed. Else they type codes for ever
        if (proof && !proofKept && said.decision === "challenge" && said.missing.includes("sentinel_fault")) return { word: "sentinel_fault", refused: false };
        return { said };
      }
      if (BLOCKED.includes(result.word)) {
        if (!isBlocked(visit)) visit.blockedUntil = Date.now() + BLOCK_LASTS;
        return { word: result.word, refused: true, blocked: true };
      }
      if (!WRONG_SESSION.includes(result.word) || renewed) return { word: result.word, refused: true, where: result.where };
      visit.session = null; // once more in a new one. When a blocked session is gone, so is its block: until then Sentinel says "blocked"
      visit.blockedUntil = 0;
      proofKept = false;
    }
  }

  private async startSession(browser: Browser, visit: Visit, user: string | null, until: number): Promise<Result> {
    const result = await this.twice("sessions", { device: browser.device, ...(user === null ? {} : { user }) }, until);
    Object.assign(visit, newVisit());
    if (result.kind !== "ok") return result;
    const { session, test } = (result.body ?? {}) as { session?: unknown; test?: unknown };
    if (typeof session !== "string" || !/^[\w-]{1,100}$/.test(session) || test !== this.test) return { kind: "refused", word: "an answer that can't be read" };
    Object.assign(visit, { session, user, loggedIn: user !== null });
    return result;
  }

  /** Once more when there was no answer. It is the same request, so Sentinel counts it once. */
  private async twice(path: string, body: object, until: number): Promise<Result> {
    const first = await this.line.send(path, body, until);
    return first.kind === "none" && until - performance.now() > 50 ? this.line.send(path, body, until) : first;
  }

  /** Something for this visit that must not stop the app: in time, and without an error. */
  private async inVisit(req: IncomingMessage, res: ServerResponse, work: (browser: Browser, visit: Visit, until: number) => Promise<unknown>): Promise<void> {
    const until = performance.now() + WHOLE;
    const all = async (): Promise<Outcome> => {
      const browser = await this.browser(req, res);
      return this.queue.run(browser.visit, async () => {
        const visit = await this.load(browser);
        if ((await work(browser, visit, until)) !== "gone") await this.save(browser, visit);
        return { word: "", refused: false };
      });
    };
    const outcome = await inTime(all(), until);
    if ("word" in outcome && outcome.word) this.problem(outcome.word);
  }

  private browser(req: IncomingMessage, res: ServerResponse): Promise<Browser> {
    return this.cookies.read(req, res, async (visit) => (await this.store.get(visit)) !== undefined);
  }
  private async load(browser: Browser): Promise<Visit> { return (await this.store.get(browser.visit)) ?? newVisit(); }
  private save(browser: Browser, visit: Visit): Promise<void> { return this.store.set(browser.visit, visit, KEPT_FOR); }

  /** Mistakes in the app's own code: an error at once, so that nobody finds them in an outage. */
  private check(question: Question): Action {
    const action = Object.hasOwn(this.settings.actions, question.action) ? this.settings.actions[question.action] : undefined;
    if (!action) throw new Error(`Sentinel: the action "${question.action}" is not in your settings`);
    if (question.proof && !action.proofs.includes(question.proof)) throw new Error(`Sentinel: the action "${question.action}" doesn't take the proof "${question.proof}"`);
    if (!question.user && (question.user !== null || question.action !== LOGIN || question.proof)) throw new Error("Sentinel: this question needs its user. Only a login without a proof can do without");
    return action;
  }

  /** The same problem at most once in 10 seconds: an outage doesn't fill the log. */
  private problem(text: string): void {
    if ((this.told.get(text) ?? -Infinity) > performance.now() - 10_000) return;
    if (this.told.size > 100) this.told.clear();
    this.told.set(text, performance.now());
    this.tell(text);
  }
}

const isBlocked = (visit: Visit | undefined): boolean => (visit?.blockedUntil ?? 0) > Date.now();
const isTyped = (one: any): one is { character: string | null; at: number } =>
  Number.isFinite(one?.at) && (one.character === null || (typeof one.character === "string" && [...one.character].length === 1));
const nameOf = (error: unknown): string => (error instanceof Error ? error.name : "unknown");

/** The result, or after `until` that there is none. What still runs then sends nothing any more, because it has no time left. */
async function inTime(work: Promise<Outcome>, until: number): Promise<Outcome> {
  let timer: NodeJS.Timeout | undefined;
  const late = new Promise<Outcome>((done) => { timer = setTimeout(() => done({ word: "too slow", refused: false }), until - performance.now()); });
  const failed = (error: unknown): Outcome => ({ word: `your own storage failed: ${nameOf(error)}`, refused: false });
  try { return await Promise.race([work.catch(failed), late]); } finally { clearTimeout(timer); }
}

/** The body of a request that our script in the app's own page sent, or the status that refuses it. */
async function fromOurPage(req: IncomingMessage): Promise<unknown> {
  if (![undefined, "same-origin"].includes(req.headers["sec-fetch-site"] as string | undefined)) return 403; // another website
  if (!/^application\/json\b/i.test(req.headers["content-type"] ?? "")) return 415;
  const body = await bodyOf(req);
  if (body === "too large") return 413;
  return typeof body === "number" ? 400 : body;
}

async function bodyOf(req: IncomingMessage): Promise<unknown> {
  const read = (req as { body?: unknown }).body; // the app's framework was faster
  if (read !== undefined) return read;
  const parts: Buffer[] = [];
  let size = 0;
  for await (const part of req as AsyncIterable<Buffer>) {
    size += part.length;
    if (size > MOST_BYTES) return "too large";
    parts.push(part);
  }
  try { return JSON.parse(Buffer.concat(parts).toString("utf8")); } catch { return null; }
}
