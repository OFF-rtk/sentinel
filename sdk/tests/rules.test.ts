/** Without a clear yes there is no "go_on", unless the app chose that for this action (US2.2, US2.5, FR-012, SC-003). */
import { createServer } from "node:net";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { Shop, Visitor } from "./shop.js";
import { StandIn, decision, json, later, refuse, silence, taken } from "./standin.js";

let sentinel: StandIn, shop: Shop, visitor: Visitor;
beforeEach(async () => {
  sentinel = await new StandIn().start();
  shop = await new Shop(sentinel.url).start();
  visitor = new Visitor(shop);
});
afterEach(async () => { await shop.stop(); await sentinel.stop(); });

const RULES = [["login", "ask_for_proof"], ["withdraw", "hold"], ["change language", "go_on"]] as const;

async function timed(question: object) {
  const from = performance.now();
  const answer = await visitor.ask(question);
  return { answer, took: performance.now() - from };
}

describe.each(RULES)("%s without an answer", (action, rule) => {
  const AWAY: Record<string, () => unknown> = {
    "stopped": () => sentinel.stop(),
    "silent at the question": () => { sentinel.replies.decisions = silence; },
    "silent at the start of a session": () => { sentinel.replies.sessions = silence; },
    "silent in the middle of the answer": () => { sentinel.replies.decisions = (res) => { res.writeHead(200, { "content-type": "application/json" }); res.write('{"decision": "allow"'); }; },
    "away behind a proxy (502)": () => { sentinel.replies.decisions = json(502, "Bad gateway"); },
    "without storage (503)": () => { sentinel.replies.decisions = refuse(503, "not_kept"); },
    "without its keys (503)": () => { sentinel.replies.sessions = refuse(503, "keys_away"); },
    "cut off": () => { sentinel.replies.decisions = (res) => { res.destroy(); }; },
  };
  it.each(Object.keys(AWAY))("Sentinel is %s", async (how) => {
    await AWAY[how]!();
    const { answer, took } = await timed({ action });
    expect(answer.do).toBe(rule);
    expect(answer.record.decision).toBeNull();
    expect(answer.record.problem).toBeTruthy();
    expect(took).toBeLessThan(1000);
    if (how === "stopped") sentinel = await new StandIn().start(); // for afterEach
  });
});

it("a host that swallows every connection is slow, not an error that hangs", async () => {
  const hole = createServer(() => {});
  await new Promise<void>((done) => hole.listen(0, "127.0.0.1", done));
  const other = await new Shop(`http://127.0.0.1:${(hole.address() as any).port}`).start();
  visitor = new Visitor(other);
  const { answer, took } = await timed({ action: "withdraw" });
  expect([answer.do, took < 1000]).toEqual(["hold", true]);
  await other.stop();
  hole.close();
});

it("behaviour that hangs does not make the question wait longer", async () => {
  await visitor.behave();
  sentinel.replies.behaviour = silence;
  sentinel.replies.decisions = silence;
  const hanging = visitor.behave();
  await new Promise((done) => setTimeout(done, 50));
  const { answer, took } = await timed({ action: "withdraw" });
  expect([answer.do, took < 1000]).toEqual(["hold", true]);
  await hanging;
});

it("a storage of the app that hangs is no answer either", async () => {
  const never = new Promise<never>(() => {});
  const other = await new Shop(sentinel.url, { store: { get: () => never, set: () => never, delete: () => never } }).start();
  visitor = new Visitor(other);
  const { answer, took } = await timed({ action: "withdraw" });
  expect([answer.do, took < 1000]).toEqual(["hold", true]);
  await other.stop();
});

describe("a refusal is never a go_on, also when the action's rule says so", () => {
  const OF_THE_APP = [[401, "key_needed"], [404, "no_such_address"], [422, "unknown_action"], [302, "moved"]] as const;
  it.each(OF_THE_APP)("%i %s comes from the app's side: the rule counts, and the proof it asks for is enough", async (status, word) => {
    sentinel.replies.decisions = refuse(status, word);
    expect((await visitor.ask({ action: "change language" })).do).toBe("hold");
    expect((await visitor.ask({ action: "login" })).do).toBe("ask_for_proof");
    expect((await visitor.ask({ action: "login", proof: "code" })).do).toBe("go_on"); // a revoked key locks nobody out
    expect((await visitor.ask({ action: "withdraw", proof: "code" })).do).toBe("hold");
  });

  const OF_THIS_REQUEST = [[403, "something_new"], [409, "question_used"], [413, "too_large"], [422, "bad_value"], [422, "unreadable"], [500, "internal"]] as const;
  it.each(OF_THIS_REQUEST)("%i %s comes from what is in this request: hold, for a login and with a proof too", async (status, word) => {
    sentinel.replies.decisions = refuse(status, word);
    for (const action of ["change language", "login", "withdraw"]) {
      expect((await visitor.ask({ action })).do).toBe("hold");
      expect((await visitor.ask({ action, proof: "code" })).do).toBe("hold");
    }
  });

  it.each([refuse(429, "too_many"), json(429, "slow down")])("too many questions: anybody can cause that, so it is hold, also with a proof. A moment later it works", async (reply) => {
    sentinel.replies.decisions = [reply, reply, decision("allow")];
    expect((await visitor.ask({ action: "login" })).do).toBe("hold");
    expect((await visitor.ask({ action: "login", proof: "code" })).do).toBe("hold");
    expect((await visitor.ask({ action: "login", proof: "code" })).do).toBe("go_on");
  });

  it("an error 500 that says nothing", async () => {
    sentinel.replies.decisions = json(500, "oh");
    expect((await visitor.ask({ action: "change language" })).do).toBe("hold");
  });

  it("details that can't be written as text are not sent, and not an outage", async () => {
    // Somebody puts 10,000 lists in each other into a field of the page, and the app passes it on
    const deep = (s: any, req: any, res: any) => s.ask(req, res, { action: "change language", user: "u-1", role: "customer", details: { amount: JSON.parse("[".repeat(100_000) + "]".repeat(100_000)) } });
    expect((await visitor.does(deep)).do).toBe("hold");
    expect(sentinel.to("decisions")).toEqual([]);
  });

  const NONSENSE: Record<string, unknown> = {
    "a list": [], "null": null, "a text": "allow", "nothing in it": {}, "an unknown decision": { decision: "ALLOW" }, "a decision in a list": { decision: ["allow"] },
    "a decision alone": { decision: "allow" }, "somebody else's form": { decision: "allow", risk: 0.1, mode: "NORMAL" },
  };
  it.each(Object.keys(NONSENSE))("an answer that is %s", async (name) => {
    sentinel.replies.decisions = json(200, NONSENSE[name]);
    expect((await visitor.ask({ action: "change language" })).do).toBe("hold");
  });

  it("a web page of a proxy", async () => {
    sentinel.replies.decisions = (res) => { res.writeHead(200, { "content-type": "text/html" }).end("<h1>allow</h1>"); };
    expect((await visitor.ask({ action: "change language" })).do).toBe("hold");
  });

  it("an answer of a test key, when ours is a real one", async () => {
    sentinel.replies.decisions = decision("allow", { test: true });
    expect((await visitor.ask({ action: "change language" })).do).toBe("hold");
  });
});

describe("time that went by behind the visitor's own batches is no outage", () => {
  beforeEach(async () => { await visitor.behave(); }); // the visit exists

  async function behind(batches: number, each: number, question: object) {
    sentinel.replies.behaviour = later(each, taken);
    const sent = Array.from({ length: batches }, () => visitor.behave());
    await new Promise((done) => setTimeout(done, 50));
    const { answer, took } = await timed(question);
    expect(took).toBeLessThan(1000);
    await Promise.all(sent);
    return answer.do;
  }

  it("the question never began", async () => { expect(await behind(5, 300, { action: "change language" })).toBe("hold"); });
  it("it began too late for one whole try", async () => {
    sentinel.replies.decisions = later(450, decision("allow"));
    expect(await behind(3, 200, { action: "change language" })).toBe("hold");
  });
  it("behind the visitor's own questions too", async () => {
    sentinel.replies.decisions = silence;
    const first = visitor.ask({ action: "change language" });
    await new Promise((done) => setTimeout(done, 20));
    expect((await visitor.ask({ action: "change language" })).do).toBe("hold");
    expect((await first).do).toBe("go_on");
  });
  it("quick answers, but too many before it: hold, also with a proof. A moment later it works", async () => {
    const question = { action: "login", user: "u-1", proof: "code" }; // a stolen code must not get around a block by being slow
    expect(await behind(5, 195, question)).toBe("hold");
    sentinel.replies.behaviour = taken;
    expect((await visitor.ask(question)).do).toBe("go_on");
  });
  it("a passed proof is enough when each answer is slow, so a slow Sentinel locks nobody out", async () => {
    expect(await behind(5, 300, { action: "login", user: "u-1", proof: "code" })).toBe("go_on");
  });
  it("a short wait changes nothing: Sentinel is away, and the rule counts", async () => {
    sentinel.replies.decisions = silence;
    expect(await behind(1, 150, { action: "change language" })).toBe("go_on");
  });
});

describe("the app's own proof, while Sentinel is away", () => {
  beforeEach(() => { sentinel.replies.decisions = silence; sentinel.replies.outcomes = refuse(503, "not_kept"); });

  it("is enough where the rule asks for it", async () => {
    expect((await visitor.ask({ action: "login" })).do).toBe("ask_for_proof");
    expect((await visitor.ask({ action: "login", proof: "code" })).do).toBe("go_on");
  });

  it("does not end a hold", async () => {
    expect((await visitor.ask({ action: "withdraw", proof: "code" })).do).toBe("hold");
  });

  it("also when Sentinel answers, but could not keep the proof", async () => {
    sentinel.replies.decisions = decision("challenge", { reasons: [], missing: ["sentinel_fault"] });
    expect((await visitor.ask({ action: "login", proof: "code" })).do).toBe("go_on");
    expect((await visitor.ask({ action: "withdraw", proof: "code" })).do).toBe("hold");
    expect((await visitor.ask({ action: "login" })).do).toBe("ask_for_proof");
  });
});

describe("a question that got no answer", () => {
  it("is asked once more with the same number, and that answer counts", async () => {
    sentinel.replies.decisions = [silence, decision("allow")];
    const { answer, took } = await timed({ action: "withdraw" });
    expect([answer.do, took < 1000]).toEqual(["go_on", true]);
    const [first, second] = sentinel.to("decisions");
    expect(second).toEqual(first);
    expect(first.question).toMatch(/^[\w-]{20,100}$/);
  });

  it("is reported when Sentinel is back, with what the app did", async () => {
    sentinel.replies.decisions = refuse(503, "not_kept");
    for (const [action] of RULES) await visitor.ask({ action });
    sentinel.replies.decisions = decision("allow");
    await visitor.ask({ action: "withdraw" });
    await expect.poll(() => sentinel.to("outcomes").filter((o) => o.outcome === "went_on_without_answer").map((o) => [o.action, o.did, o.user]))
      .toEqual([["login", "asked_for_proof", "u-1"], ["withdraw", "held", "u-1"], ["change language", "went_on", "u-1"]]);
  });

  it("the report is sent again, with the same number, until it arrives", async () => {
    sentinel.replies.decisions = [refuse(503, "not_kept"), refuse(503, "not_kept"), decision("allow")];
    sentinel.replies.outcomes = [refuse(503, "not_kept"), (res) => res.writeHead(204).end()];
    await visitor.ask({});
    await visitor.ask({});
    await visitor.ask({});
    await expect.poll(() => sentinel.to("outcomes").length, { timeout: 15_000 }).toBe(2);
    const [first, second] = sentinel.to("outcomes");
    expect(second).toEqual(first);
  });
});

it("problems name what happened, never the key or the user", async () => {
  sentinel.replies.decisions = refuse(422, "bad_value");
  await visitor.ask({ user: "u-with-a-name" });
  const text = shop.problems.join("\n");
  expect(text).toContain("bad_value");
  expect(text).not.toMatch(/sentinel_secret|u-with-a-name/);
});
