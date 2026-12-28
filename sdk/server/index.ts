/** Sentinel for an app's server: the public names. How to use them: docs/quickstart.md, everything: sdk/README.md. */
import { randomUUID } from "node:crypto";
import { readFileSync } from "node:fs";
import type { IncomingMessage, ServerResponse } from "node:http";
import { isIP } from "node:net";
import { type Action, type Decision, type Proof, type Role, type Said, type Settings, checkSettings, isAnswer } from "./contract.js";
import { Line, ONE_TRY, type Result } from "./line.js";
import { Reports } from "./reports.js";
import { type Browser, Cookies, InTime, KEPT_FOR, Memory, Queue, type Store, type Visit, newVisit } from "./visits.js";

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
const MOST_KEYS = 500; // in one batch: what browser/index.ts sends at most
const MOST_POINTS = 1_000;
const MOST_BYTES = 200_000;
const UNDER_WAY = 3_600; // of one address at once: two of the largest batches, or nine ordinary ones. More of them slow down everybody's questions
const ALL_UNDER_WAY = 5_400; // of the whole app: three of the largest, or 14 ordinary ones
const COST = 300; // of a batch, beside one for each key and point
const NEW_VISITS = 20; // of one address in NEW_VISITS_IN, through the route. Everybody can call it, and an app has only so many new sessions a second
const NEW_VISITS_IN = 10_000;
const BLOCK_LASTS = 3_600_000;
const WRONG_SESSION = ["no_session", "login_first", "after_login"]; // a new one helps
const BLOCKED = ["blocked", "still_blocked"];
const PAGES_NUMBER = /^[a-z0-9]{8,32}$/;
const KEPT_NUMBERS = 10;

/**
 * Why there is no answer. Only what the visitor can't cause is an outage, because a rule may say "go_on" then (D-103):
 * "content": something in this request, or too many requests of this visitor before it. "refused": the app's side, or both at once: many before it, and each one slow.
 */
type Cause = "outage" | "refused" | "content";
type Outcome = { said: Said } | { word: string; cause: Cause; blocked?: boolean; where?: string | undefined };
const causeOf = (result: Result): Cause => (result.kind !== "refused" ? "outage" : result.content ? "content" : "refused");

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
  private readonly newVisits = new Map<string, number>();
  private newVisitsUntil = 0;
  private readonly underWay = new Map<string, number>();
  private allUnderWay = 0;

  constructor(options: Options) {
    if (!options.key) throw new Error("Sentinel: the app's key is missing");
    checkSettings(options.settings);
    this.test = options.key.startsWith("sentinel_test_");
    if (this.test && process.env.NODE_ENV === "production") throw new Error("Sentinel: this is a test key. It protects nothing, so a real app doesn't start with it");
    this.settings = options.settings;
    this.line = new Line(options.url, options.key);
    this.store = options.store ? new InTime(options.store) : new Memory();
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
    let queued = Infinity, began = Infinity;
    const work = async (): Promise<Outcome> => {
      const browser = await this.browser(req, res);
      blocked = isBlocked(await this.store.get(browser.visit));
      queued = performance.now();
      return this.queue.run(browser.visit, async () => {
        began = performance.now();
        const visit = await this.load(browser);
        blocked = isBlocked(visit);
        const outcome = await this.decide(req, browser, visit, question, until);
        await this.save(browser, visit).catch((error) => this.problem(`your own storage failed: ${nameOf(error)}`)); // the answer counts all the same
        return outcome;
      });
    };
    const outcome = await inTime(work(), until);
    // It stood behind the visitor's own requests until there was no time for one whole try. They can do that on purpose, to get around a block with a
    // stolen code. When each request is slow it isn't their doing: then their proof is still enough
    if ("word" in outcome && outcome.cause === "outage" && Math.min(began, performance.now()) - queued > WHOLE - ONE_TRY) {
      Object.assign(outcome, { cause: this.line.isSlow(queued) ? "refused" : "content", word: `${outcome.word}, behind the visitor's own requests` });
    }
    if ("said" in outcome) {
      const { decision, reasons, missing, proofs, sentence, reference } = outcome.said;
      void this.reports.send();
      const what: Do = decision === "allow" ? "go_on" : decision === "challenge" ? "ask_for_proof" : "stop";
      return { do: what, proofs: what === "ask_for_proof" ? proofs : [], sentence: (what === "ask_for_proof" && sentence) || null, test: this.test, record: { decision, reasons, missing, reference, problem: null } };
    }
    if (!outcome.blocked) this.problem(`no answer about "${question.action}": ${outcome.word}${outcome.where ? ` (${outcome.where})` : ""}`);
    return this.withoutAnswer(action, question, outcome, blocked || outcome.blocked === true);
  }

  /** The action's own rule. Its "go_on" is for an outage only, and what this request caused itself is always held. */
  private withoutAnswer(action: Action, question: Question, outcome: { word: string; cause: Cause }, blocked: boolean): Answer {
    const record = { decision: blocked ? ("block" as const) : null, reasons: [], missing: [], reference: null, problem: outcome.word };
    const answer = (what: Do): Answer => ({ do: what, proofs: what === "ask_for_proof" ? action.proofs : [], sentence: null, test: this.test, record });
    if (blocked || outcome.word === "other_user" || outcome.word === "other_device") return answer("stop"); // somebody took the session along
    const rule = outcome.cause === "content" || (outcome.cause === "refused" && action.without_answer === "go_on") ? "hold" : action.without_answer;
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
    const { batch, keys, pointer } = (body ?? {}) as { batch?: unknown; keys?: unknown; pointer?: unknown };
    if (!Array.isArray(keys) || !Array.isArray(pointer) || keys.length > MOST_KEYS || pointer.length > MOST_POINTS) return 400;
    const browser = await this.browser(req, res);
    const cost = COST + keys.length + pointer.length;
    if (!this.hasRoom(req, browser, cost) || (browser.isNew && !this.mayStart(homeOf(this.addressOf(req))))) return 429; // the page sends it again
    const number = typeof batch === "string" && PAGES_NUMBER.test(batch) ? batch : undefined; // from the page: it counts in this visit only, and goes nowhere
    return this.withRoom(req, browser, cost, async () => {
      const visit = await this.load(browser);
      if (number && visit.taken?.includes(number)) return 204; // only our answer got lost
      const status = await this.passOn(browser, visit, { keys, pointer });
      if (number && status === 204) visit.taken = [...(visit.taken ?? []), number].slice(-KEPT_NUMBERS);
      await this.save(browser, visit);
      return status;
    });
  }

  /** What pages send, behaviour and sentences, has a share for each address and one for the whole app: more would slow down everybody's questions. */
  private hasRoom(req: IncomingMessage, browser: Browser, cost: number): boolean {
    if ((this.underWay.get(homeOf(this.addressOf(req))) ?? 0) + cost > UNDER_WAY) return false;
    if (this.allUnderWay + cost > ALL_UNDER_WAY) {
      this.problem("the whole app has too much behaviour under way, so some of it waits and more users are asked for a proof. A flood, or has your app grown?");
      return false;
    }
    return this.queue.length(browser.visit) < MOST_WAITING;
  }

  /** Right after hasRoom(), without waiting in between. The room is given back however the work ends. */
  private withRoom<T>(req: IncomingMessage, browser: Browser, cost: number, work: () => Promise<T>): Promise<T> {
    const home = homeOf(this.addressOf(req));
    this.underWay.set(home, (this.underWay.get(home) ?? 0) + cost);
    this.allUnderWay += cost;
    return this.queue.run(browser.visit, work).finally(() => {
      const left = this.underWay.get(home)! - cost;
      this.allUnderWay -= cost;
      if (left > 0) this.underWay.set(home, left); else this.underWay.delete(home);
    });
  }

  /** What was typed goes on to Sentinel and is kept nowhere here. A refusal says only that no try is left, never why. 503: the page may send it again. */
  private async sentence(req: IncomingMessage, res: ServerResponse): Promise<number | { passed: boolean; tries_left: number }> {
    const body = await fromOurPage(req);
    if (typeof body === "number") return body;
    const typed = (body as { typed?: unknown } | null)?.typed;
    if (!Array.isArray(typed) || typed.length > 200 || !typed.every(isTyped)) return 400;
    const browser = await this.browser(req, res);
    const cost = COST + typed.length;
    if (!this.hasRoom(req, browser, cost)) return 429;
    return this.withRoom(req, browser, cost, async () => {
      const visit = await this.load(browser);
      const { session, user } = visit;
      if (!session || user === null) return { passed: false, tries_left: 0 };
      const result = await this.twice(`sessions/${session}/sentence`, { attempt: randomUUID(), user, typed: typed.map(({ character, at }) => ({ character, at })) }, performance.now() + WHOLE);
      if (result.kind === "refused" && result.word === "too_many") return 503;
      if (result.kind === "refused") {
        if (BLOCKED.includes(result.word) && !isBlocked(visit)) { // the next question knows it, also when Sentinel is away then
          visit.blockedUntil = Date.now() + BLOCK_LASTS;
          await this.save(browser, visit);
        }
        if (result.word !== "no_sentence") this.problem(`a typed sentence was refused: ${result.word}`);
        return { passed: false, tries_left: 0 };
      }
      const { passed, tries_left } = ((result.kind === "ok" && result.body) || {}) as { passed?: unknown; tries_left?: unknown };
      if (typeof passed === "boolean" && Number.isInteger(tries_left)) return { passed, tries_left: tries_left as number };
      this.problem(`a typed sentence got no answer: ${result.kind === "none" ? result.word : "one that can't be read"}`);
      return 503;
    });
  }

  /** The visitor's address. When the app gives none, or not one address, that is its mistake and no visitor's: the connection's counts. */
  private addressOf(req: IncomingMessage): string {
    const [given, own] = [this.address(req), req.socket?.remoteAddress].map((a) => String(a ?? "").replace(/%.*$/, "")); // fe80::1%eth0: with the network card
    if (isIP(given!)) return given!;
    this.problem("your option `address` gave no single address, so the one of the connection counts");
    return own!;
  }

  private mayStart(home: string): boolean {
    if (performance.now() > this.newVisitsUntil) {
      this.newVisits.clear();
      this.newVisitsUntil = performance.now() + NEW_VISITS_IN;
    }
    const count = this.newVisits.get(home) ?? 0;
    if (count < NEW_VISITS) this.newVisits.set(home, count + 1);
    else this.problem("many new visits from one address. Is your app behind a proxy? Then give the option `address`");
    return count < NEW_VISITS;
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
        if (result.kind === "refused" && !/^(too_many|internal|HTTP 5\d\d)$/.test(word)) return 400;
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
        if (started.kind !== "ok") return { word: started.word, cause: causeOf(started) };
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
        client: { device: browser.device, address: this.addressOf(req), browser: (req.headers["user-agent"] ?? "").replace(/[\x00-\x1f\x7f-\x9f]/g, " ").slice(0, 2048) },
        ...(visit.batch || visit.open ? { last_batch: visit.batch + (visit.open ? 1 : 0) } : {}),
        ...(question.testAnswer ? { test_answer: question.testAnswer } : {}),
      }, until);
      if (result.kind === "none") return { word: result.word, cause: "outage" };
      if (result.kind === "ok") {
        if (!isAnswer(result.body, this.test)) return { word: "an answer that can't be read", cause: "refused" };
        const said = result.body;
        visit.blockedUntil = said.decision === "block" ? Date.parse(said.counts_until) : 0;
        // Sentinel's storage is away: it asks for a proof, and could not keep the one that was just passed. Else they type codes for ever
        if (proof && !proofKept && said.decision === "challenge" && said.missing.includes("sentinel_fault")) return { word: "sentinel_fault", cause: "outage" };
        return { said };
      }
      if (BLOCKED.includes(result.word)) {
        if (!isBlocked(visit)) visit.blockedUntil = Date.now() + BLOCK_LASTS;
        return { word: result.word, cause: "refused", blocked: true };
      }
      if (!WRONG_SESSION.includes(result.word) || renewed) return { word: result.word, cause: causeOf(result), where: result.where };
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
    if (typeof session !== "string" || !/^[\w-]{1,100}$/.test(session) || test !== this.test) return { kind: "refused", word: "an answer that can't be read", content: false };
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
        return { word: "", cause: "outage" };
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
/** Who shares this address: a home has a whole /64 of IPv6. The first four groups of it, written in one way. */
function homeOf(address: string): string {
  if (isIP(address) !== 6 || /^::ffff:/i.test(address)) return address;
  const [left = "", right] = new URL(`http://[${address}]`).hostname.slice(1, -1).split("::");
  const [first, last] = [left, right ?? ""].map((part) => part.split(":").filter(Boolean)) as [string[], string[]];
  return [...first, ...Array(8 - first.length - last.length).fill("0"), ...last].slice(0, 4).join(":");
}
const nameOf = (error: unknown): string => (error instanceof Error ? error.name : "unknown");

/** The result, or after `until` that there is none. What still runs then sends nothing any more, because it has no time left. */
async function inTime(work: Promise<Outcome>, until: number): Promise<Outcome> {
  let timer: NodeJS.Timeout | undefined;
  const late = new Promise<Outcome>((done) => { timer = setTimeout(() => done({ word: "too slow", cause: "outage" }), until - performance.now()); });
  const failed = (error: unknown): Outcome => ({ word: `your own storage failed: ${nameOf(error)}`, cause: "outage" });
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
