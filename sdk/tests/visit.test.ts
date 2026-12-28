/** Who is asking, and which session: only the app's server says so (D-080, D-090). */
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { Sentinel } from "../dist/server/index.js";
import { BATCH, SETTINGS, Shop, Visitor } from "./shop.js";
import { StandIn, decision, json, later, refuse, silence, taken } from "./standin.js";

let sentinel: StandIn, shop: Shop, visitor: Visitor;
beforeEach(async () => {
  sentinel = await new StandIn().start();
  shop = await new Shop(sentinel.url).start();
  visitor = new Visitor(shop);
});
afterEach(async () => { await shop.stop(); await sentinel.stop(); });
const sessionsAsked = () => sentinel.got.filter((g) => g.address.endsWith("/decisions")).map((g) => g.body.session);

describe("the three answers", () => {
  it.each([["allow", "go_on"], ["challenge", "ask_for_proof"], ["block", "stop"]])("%s is %s", async (what, todo) => {
    sentinel.replies.decisions = decision(what);
    const answer = await visitor.ask({ details: { amount: 250 } });
    expect(answer.do).toBe(todo);
    expect(answer.proofs).toEqual(what === "challenge" ? ["code", "passkey"] : []);
    expect(answer.record).toMatchObject({ decision: what, reference: "evt_1", problem: null });
    const [asked] = sentinel.to("decisions");
    expect(asked).toMatchObject({ action: "withdraw", user: "u-1", role: "customer", details: { amount: 250 }, client: { address: "127.0.0.1", browser: "Test browser" } });
    expect(sentinel.got[0]!.key).toBe("Bearer sentinel_secret-key-of-the-shop");
  });

  it("a mistake in the app's own code is an error at once, and nothing is asked", async () => {
    await expect(visitor.ask({ action: "withdrawl" })).rejects.toThrow(/withdrawl.*settings/);
    await expect(visitor.ask({ proof: "email" })).rejects.toThrow(/email/);
    await expect(visitor.ask({ action: "login", user: null, proof: "code" })).rejects.toThrow(/user/);
    expect(sentinel.to("decisions")).toEqual([]);
  });
});

describe("cookies", () => {
  it("a new browser gets a device number that scripts can't read, and keeps it", async () => {
    await visitor.ask({});
    const device = visitor.lastSetCookies.find((c) => c.startsWith("sentinel_device="))!;
    expect(device).toMatch(/^sentinel_device=[\w-]{43};/);
    for (const part of ["HttpOnly", "SameSite=Lax", "Path=/", "Max-Age="]) expect(device).toContain(part);
    await visitor.ask({});
    expect(visitor.lastSetCookies).toEqual([]);
    const devices = [...sentinel.to("sessions"), ...sentinel.to("decisions").map((d) => d.client)].map((x) => x.device);
    expect(new Set(devices)).toEqual(new Set([device.slice(16, 59)]));
  });

  it("are for https only, unless the app says otherwise", async () => {
    const real = await new Shop(sentinel.url, { secureCookies: undefined }).start();
    const other = new Visitor(real);
    await other.ask({});
    expect(other.lastSetCookies).toHaveLength(2);
    for (const line of other.lastSetCookies) expect(line).toMatch(/^__Host-sentinel_\w+=.*; Secure/);
    await real.stop();
  });

  it("the app's own cookies stay", async () => {
    await visitor.does(async (s, req, res) => { res.setHeader("set-cookie", "mine=1"); await s.ask(req, res, { action: "withdraw", user: "u-1", role: "customer" }); });
    expect(visitor.lastSetCookies.map((c) => c.split("=")[0]).sort()).toEqual(["mine", "sentinel_device", "sentinel_visit"]);
  });

  it.each(["short", "x".repeat(43) + "!", "../../etc", "a".repeat(5000)])("a device number we did not make is not taken: %.10s", async (made) => {
    visitor.cookies.set("sentinel_device", made);
    await visitor.ask({});
    expect(sentinel.to("sessions")[0].device).toMatch(/^[\w-]{43}$/);
  });

  it("a visit that the browser made up starts a session of its own", async () => {
    await visitor.ask({});
    const other = new Visitor(shop);
    other.cookies.set("sentinel_device", "d".repeat(43)).set("sentinel_visit", "v".repeat(43));
    await other.ask({ user: "u-2" });
    expect(new Set(sessionsAsked()).size).toBe(2);
    expect(other.cookies.get("sentinel_visit")).not.toBe("v".repeat(43));
  });

  it("the session itself never reaches the browser", async () => {
    await visitor.behave();
    await visitor.ask({});
    expect([...visitor.cookies.values()].join()).not.toContain("ses_");
  });
});

describe("a login, from start to end", () => {
  it("is one session, which gets its user when the login worked", async () => {
    await visitor.behave();
    sentinel.replies.decisions = [decision("challenge"), decision("allow")];
    expect((await visitor.ask({ action: "login" })).do).toBe("ask_for_proof");
    expect((await visitor.ask({ action: "login", proof: "code" })).do).toBe("go_on");
    await visitor.login();
    await visitor.behave();
    await visitor.ask({ action: "withdraw" });

    expect(sentinel.to("sessions")).toHaveLength(1);
    expect(sentinel.to("sessions")[0]).not.toHaveProperty("user");
    const order = sentinel.got.slice(1).map((g) => g.address.split("/").at(-1) + (g.body.outcome ? ` ${g.body.outcome}` : ""));
    expect(order).toEqual(["behaviour", "decisions", "outcomes proof_passed", "decisions", "outcomes login_worked", "behaviour", "decisions"]);
    expect(sentinel.to("behaviour").map((b) => [b.number, b.user])).toEqual([[1, undefined], [2, "u-1"]]);
    expect(sentinel.to("decisions").map((d) => d.last_batch)).toEqual([1, 1, 2]);
    const questions = sentinel.to("decisions").map((d) => d.question);
    expect(new Set(questions).size).toBe(3);
  });

  it("several accounts can be tried in one session", async () => {
    for (const user of ["u-1", null, "u-2"]) await visitor.ask({ action: "login", user });
    expect(new Set(sessionsAsked()).size).toBe(1);
    expect(sentinel.to("decisions").map((d) => d.user)).toEqual(["u-1", null, "u-2"]);
  });

  it("the next login of the same browser is a new session on the same device", async () => {
    await visitor.login();
    await visitor.ask({ action: "login", user: "u-2" });
    const [first, second] = sentinel.to("sessions");
    expect(second.device).toBe(first.device);
    expect(second).not.toHaveProperty("user");
  });

  it("a proof makes the session theirs, so another account's login after it is a new session", async () => {
    await visitor.ask({ action: "login", user: "u-1", proof: "code" });
    await visitor.ask({ action: "login", user: "u-1" });
    expect(sentinel.to("sessions")).toHaveLength(1);
    await visitor.ask({ action: "login", user: "u-2" });
    expect(sentinel.to("sessions")).toHaveLength(2);
  });

  it("somebody who was logged in already gets a session that is theirs from the start", async () => {
    await visitor.ask({ user: "u-9" });
    expect(sentinel.to("sessions")).toEqual([{ device: expect.any(String), user: "u-9" }]);
  });

  it("a session is never used for two users", async () => {
    await visitor.ask({ user: "u-1" });
    await visitor.ask({ user: "u-2" });
    expect(sentinel.to("sessions").map((s) => s.user)).toEqual(["u-1", "u-2"]);
    expect(new Set(sessionsAsked()).size).toBe(2);
  });

  it("when nobody heard that the login worked, the user gets a session of their own", async () => {
    await visitor.behave();
    sentinel.replies.outcomes = refuse(503, "not_kept");
    await visitor.login();
    sentinel.replies.outcomes = [(res) => res.writeHead(204).end()];
    await visitor.ask({});
    expect(sentinel.to("sessions").at(-1).user).toBe("u-1");
  });

  it("forget ends the visit, not the device", async () => {
    await visitor.ask({});
    const device = visitor.cookies.get("sentinel_device");
    await visitor.does((s, req, res) => s.forget(req, res));
    expect([visitor.cookies.has("sentinel_visit"), visitor.cookies.get("sentinel_device")]).toEqual([false, device]);
    await visitor.ask({});
    expect(new Set(sessionsAsked()).size).toBe(2);
  });

  it("failed logins, failed proofs and fraud are reported", async () => {
    await visitor.behave();
    await visitor.does((s, req, res) => s.loginFailed(req, res, null));
    await visitor.does((s, req, res) => s.proofFailed(req, res, "u-1", "code"));
    await visitor.does((s) => s.fraud("u-1", "evt_9"));
    await expect.poll(() => sentinel.to("outcomes").map(({ report: _, ...o }) => o)).toEqual([
      { outcome: "login_failed", user: null, session: "ses_1" }, { outcome: "proof_failed", user: "u-1", proof: "code", session: "ses_1" },
      { outcome: "fraud_confirmed", user: "u-1", reference: "evt_9" }]);
  });
});

describe("after a block", () => {
  beforeEach(async () => {
    sentinel.replies.decisions = decision("block");
    expect((await visitor.ask({})).do).toBe("stop");
  });

  it("it goes on asking in the same session, so it notices that a person lifted the block", async () => {
    sentinel.replies.decisions = [refuse(429, "still_blocked"), decision("allow")];
    expect((await visitor.ask({})).do).toBe("stop");
    expect((await visitor.ask({})).do).toBe("go_on");
    expect(new Set(sessionsAsked()).size).toBe(1);
  });

  it.each([["change language", "u-1"], ["login", "u-1"], ["login", "u-2"], ["withdraw", "u-2"]])("%s of %s starts no new session", async (action, user) => {
    await visitor.ask({ action, user });
    expect(sentinel.to("sessions")).toHaveLength(1);
  });

  it("no answer is still a block, whatever the action's rule", async () => {
    sentinel.replies.decisions = silence;
    expect((await visitor.ask({ action: "change language" })).do).toBe("stop");
    expect((await visitor.ask({ action: "withdraw", proof: "code" })).do).toBe("stop");
  });

  it("behaviour is taken from the page and the page doesn't learn of the block", async () => {
    sentinel.replies.behaviour = refuse(409, "blocked");
    expect((await visitor.behave()).status).toBe(204);
    expect(sentinel.to("sessions")).toHaveLength(1);
  });

  it("a new login is possible after the app ended the old one", async () => {
    await visitor.does((s, req, res) => s.forget(req, res));
    sentinel.replies.decisions = decision("challenge");
    expect((await visitor.ask({ action: "login" })).do).toBe("ask_for_proof");
    expect(sentinel.to("sessions")).toHaveLength(2);
  });
});

describe("the number of a proof's report: with it Sentinel knows an old code after a lift", () => {
  const proofs = () => sentinel.to("outcomes").filter((o) => o.outcome === "proof_passed");
  const hangUp = (res: any) => { res.socket.destroy(); };

  it.each([["the line broke", hangUp, 2], ["the answer was not_kept", refuse(503, "not_kept"), 2], ["no answer in time", silence, 1]])("%s: sent again it is the same, and the next code has a new one", async (_, reply, sent) => {
    sentinel.replies.outcomes = [reply, taken];
    await visitor.ask({ action: "login", proof: "code" });
    const first = proofs();
    expect(first).toHaveLength(sent); // after half a second there is no time left to send it again
    expect(first.every((o) => JSON.stringify(o) === JSON.stringify(first[0]))).toBe(true);
    sentinel.replies.outcomes = taken;
    await visitor.ask({ action: "login", proof: "code" });
    expect(proofs()).toHaveLength(sent + 1);
    expect(proofs().at(-1).report).not.toBe(first[0].report);
  });
});

describe("what Sentinel refuses because of the session", () => {
  it.each(["other_user", "other_device"])("%s: somebody took the session along", async (word) => {
    sentinel.replies.decisions = refuse(403, word);
    expect((await visitor.ask({ action: "change language" })).do).toBe("stop");
  });

  it("a session that has ended: one new one, and the question once more", async () => {
    await visitor.ask({});
    sentinel.replies.decisions = [refuse(404, "no_session"), decision("allow")];
    expect((await visitor.ask({})).do).toBe("go_on");
    expect(new Set(sessionsAsked()).size).toBe(2);
    sentinel.replies.decisions = refuse(404, "no_session");
    expect((await visitor.ask({ action: "change language" })).do).toBe("hold"); // not in a loop
    expect(sentinel.to("sessions")).toHaveLength(3);
  });
});

describe("the route that passes behaviour on", () => {
  it("adds the session, the number and the user, and takes none of them from the page", async () => {
    await visitor.login();
    expect((await visitor.behave({ ...BATCH, number: 77, user: "victim", session: "ses_9" })).status).toBe(204);
    expect(sentinel.got.at(-1)).toMatchObject({ address: "/v1/sessions/ses_1/behaviour", body: { number: 1, user: "u-1", ...BATCH } });
    expect(Object.keys(sentinel.got.at(-1)!.body).sort()).toEqual(["keys", "number", "pointer", "user"]);
  });

  it("numbers rise by one over several pages and tabs", async () => {
    await visitor.behave();
    await Promise.all([visitor.behave(), visitor.behave(), visitor.behave()]);
    expect(sentinel.to("behaviour").map((b) => b.number)).toEqual([1, 2, 3, 4]);
  });

  it("a batch without an answer keeps its number, and the page sends it again", async () => {
    await visitor.behave();
    sentinel.replies.behaviour = [refuse(503, "not_kept"), (res) => res.writeHead(204).end()];
    expect((await visitor.behave()).status).toBe(503);
    await visitor.ask({ action: "login" });
    expect(sentinel.to("decisions")[0].last_batch).toBe(2); // so that Sentinel knows that something is missing
    expect((await visitor.behave()).status).toBe(204);
    expect(sentinel.to("behaviour").map((b) => b.number)).toEqual([1, 2, 2]);
  });

  it("a number that was used after all: the next one", async () => {
    sentinel.replies.behaviour = [refuse(409, "old_batch"), (res) => res.writeHead(204).end()];
    expect((await visitor.behave()).status).toBe(204);
    expect(sentinel.to("behaviour").map((b) => b.number)).toEqual([1, 2]);
  });

  it("a session that has ended: a new one that counts from 1", async () => {
    await visitor.behave();
    await visitor.behave();
    sentinel.replies.behaviour = [refuse(404, "no_session"), (res) => res.writeHead(204).end()];
    expect((await visitor.behave()).status).toBe(204);
    expect(sentinel.got.at(-1)).toMatchObject({ address: "/v1/sessions/ses_2/behaviour", body: { number: 1 } });
  });

  it("refuses what is no batch, and says nothing about why Sentinel refused", async () => {
    for (const body of [null, [], "x", { keys: 1, pointer: [] }, { keys: Array(1001).fill(BATCH.keys[0]), pointer: [] }]) expect((await visitor.behave(body)).status).toBe(400);
    expect(sentinel.to("behaviour")).toEqual([]);
    sentinel.replies.behaviour = refuse(422, "bad_value");
    const reply = await visitor.behave();
    expect([reply.status, await reply.text()]).toEqual([400, ""]);
  });

  it("a body that is too large is not read to its end", async () => {
    const reply = await visitor.behave({ keys: [], pointer: [], more: "x".repeat(2_000_000) }).catch(() => null);
    expect(reply === null || reply.status === 413).toBe(true);
    expect(sentinel.to("behaviour")).toEqual([]);
  });

  it("takes what the page sends at most, and nothing larger", async () => {
    const many = (keys: number, points: number) => ({ keys: Array(keys).fill(BATCH.keys[0]), pointer: Array(points).fill(BATCH.pointer[0]) });
    const status = async (keys: number, points: number) => (await visitor.behave(many(keys, points))).status;
    expect([await status(500, 1000), await status(501, 0), await status(0, 1001)]).toEqual([204, 400, 400]);
    expect((await visitor.behave({ keys: [{ press: "x".repeat(300_000) }], pointer: [] })).status).toBe(413);
  });

  it("one address can't use up the app's new sessions, and who is here already goes on", async () => {
    await visitor.behave();
    const status = await Promise.all(Array.from({ length: 60 }, async () => (await new Visitor(shop).behave()).status));
    expect(status.filter((s) => s === 204).length).toBeLessThanOrEqual(20);
    expect(status.filter((s) => s === 429).length).toBeGreaterThanOrEqual(40);
    expect(sentinel.to("sessions").length).toBeLessThanOrEqual(20);
    expect((await visitor.behave()).status).toBe(204);
    expect((await new Visitor(shop).ask({})).do).toBe("go_on"); // a question is never refused for this
  });

  it("one address has only so much under way at once, in all its visits together", async () => {
    let now = 0, most = 0;
    sentinel.replies.behaviour = (res) => { most = Math.max(most, ++now); setTimeout(() => { now--; res.writeHead(204).end(); }, 400); };
    const visitors = Array.from({ length: 6 }, () => new Visitor(shop));
    for (const one of visitors) await one.behave();
    most = 0;
    const largest = { keys: Array(500).fill(BATCH.keys[0]), pointer: Array(1000).fill(BATCH.pointer[0]) };
    const status = (await Promise.all(visitors.flatMap((one) => [1, 2, 3, 4, 5].map(() => one.behave(largest))))).map((r) => r.status);
    expect(most).toBeLessThanOrEqual(2); // 1 when both are of the same visit
    expect(status.filter((s) => s === 204).length).toBeLessThanOrEqual(4); // a place can get free while the last ones arrive
    expect(status.filter((s) => s === 429).length).toBeGreaterThanOrEqual(26);
    expect((await visitors[0]!.behave(largest)).status).toBe(204); // it is free again
  });

  it("and the whole app has a limit too, so that many addresses don't slow down every question", async () => {
    const other = await new Shop(sentinel.url, { address: (req: any) => req.headers["x-from"] }).start();
    let now = 0, most = 0;
    sentinel.replies.behaviour = (res) => { most = Math.max(most, ++now); setTimeout(() => { now--; res.writeHead(204).end(); }, 400); };
    const largest = { keys: Array(500).fill(BATCH.keys[0]), pointer: Array(1000).fill(BATCH.pointer[0]) };
    const all = await Promise.all(Array.from({ length: 12 }, (_, i) => new Visitor(other).behave(largest, { "x-from": `10.0.0.${i}` })));
    expect(most).toBe(3);
    const refused = all.filter((r) => r.status === 429).length;
    expect(refused).toBeGreaterThanOrEqual(6);
    const said = other.problems.filter((p) => p.includes("whole app"));
    expect(said).toHaveLength(1); // the app hears of it, once and not for each batch
    expect(said[0]).not.toMatch(/10\.0\.0|u-1/);
    await other.stop();
  });

  it("the limit of one address isn't told as one of the whole app", async () => {
    sentinel.replies.behaviour = later(300, taken);
    const largest = { keys: Array(500).fill(BATCH.keys[0]), pointer: Array(1000).fill(BATCH.pointer[0]) };
    const all = await Promise.all(Array.from({ length: 4 }, () => new Visitor(shop).behave(largest)));
    expect(all.filter((r) => r.status === 429)).toHaveLength(2);
    expect(shop.problems.join()).not.toContain("whole app");
  });

  it.each(["load", "save"])("a storage of the app that hangs once at the %s gives everything back when it is well again", async (at) => {
    const kept = new Map<string, any>(), calls = new Map<string, number>(), never = new Promise<never>(() => {});
    let hangs = false;
    const store = {
      get: async (id: string) => {
        calls.set(id, (calls.get(id) ?? 0) + 1);
        return hangs && at === "load" && calls.get(id)! % 2 === 0 ? never : structuredClone(kept.get(id)); // the first call of a batch only looks whether the visit exists
      },
      set: async (id: string, visit: any) => (hangs && at === "save" ? never : void kept.set(id, structuredClone(visit))),
      delete: async (id: string) => void kept.delete(id),
    };
    const other = await new Shop(sentinel.url, { store, address: (req: any) => req.headers["x-from"] }).start();
    const visitors = Array.from({ length: 18 }, () => new Visitor(other));
    const send = (i: number) => visitors[i]!.behave(BATCH, { "x-from": `10.0.0.${i}` });
    for (let i = 0; i < 18; i++) expect((await send(i)).status).toBe(204);
    calls.clear();
    hangs = true;
    const hung = Array.from({ length: 17 }, (_, i) => send(i).then((r) => r.status, () => 0));
    await new Promise((done) => setTimeout(done, 300));
    hangs = false;
    const during = (await send(17)).status;
    await new Promise((done) => setTimeout(done, 2_200));
    const after = [(await send(17)).status, (await send(0)).status]; // everybody else, and the visit that hung
    await other.stop();
    expect([during, after]).toEqual([429, [204, 204]]);
    expect(await Promise.all(hung)).toEqual(expect.arrayContaining([503]));
    expect(other.problems.join()).toMatch(/storage.*too slow/i);
  }, 15_000);

  describe("a batch that comes again because its answer got lost", () => {
    const own = (batch: unknown) => ({ ...BATCH, batch });

    it("is passed on once, and gets the same answer", async () => {
      await visitor.behave();
      for (let i = 0; i < 3; i++) expect((await visitor.behave(own("abcdefgh1"))).status).toBe(204);
      expect((await visitor.behave(own("abcdefgh2"))).status).toBe(204);
      expect(sentinel.to("behaviour")).toHaveLength(3);
      expect(JSON.stringify(sentinel.got)).not.toContain("abcdefgh");
    });
    it("two copies at the same moment count once", async () => {
      await visitor.behave();
      sentinel.replies.behaviour = later(100, taken);
      expect((await Promise.all([visitor.behave(own("abcdefgh1")), visitor.behave(own("abcdefgh1"))])).map((r) => r.status)).toEqual([204, 204]);
      expect(sentinel.to("behaviour")).toHaveLength(2);
    });
    it("one that was not taken is passed on again", async () => {
      sentinel.replies.behaviour = [refuse(503, "not_kept"), taken];
      expect((await visitor.behave(own("abcdefgh1"))).status).toBe(503);
      expect((await visitor.behave(own("abcdefgh1"))).status).toBe(204);
      expect(sentinel.to("behaviour")).toHaveLength(2);
    });
    it("counts within its own visit only", async () => {
      const other = new Visitor(shop);
      for (const one of [visitor, other]) { await one.behave(); await one.behave(own("abcdefgh1")); }
      expect(sentinel.to("behaviour")).toHaveLength(4);
    });
    it("a strange number is no number, and a visit keeps only the last ones", async () => {
      for (const strange of ["x", "a".repeat(33), "ABCDEFGH", 5, null, ["abcdefgh"], { a: 1 }]) for (let i = 0; i < 2; i++) expect((await visitor.behave(own(strange))).status).toBe(204);
      expect(sentinel.to("behaviour")).toHaveLength(14);
      const kept: any[] = [];
      const store = new Map<string, any>();
      const other = await new Shop(sentinel.url, { store: { get: async (id: string) => store.get(id), set: async (id: string, visit: any) => { store.set(id, structuredClone(visit)); kept.push(visit); }, delete: async (id: string) => void store.delete(id) } }).start();
      const one = new Visitor(other);
      for (let i = 0; i < 30; i++) await one.behave(own(`abcdefgh${i}`));
      expect(kept.at(-1).taken).toEqual(Array.from({ length: 10 }, (_, i) => `abcdefgh${20 + i}`));
      for (const visit of store.values()) delete visit.taken; // stored by an earlier version
      expect((await one.behave(own("abcdefgh99"))).status).toBe(204);
      await other.stop();
    });
  });

  it("another website can't send behaviour in the visitor's name", async () => {
    await visitor.behave();
    expect((await visitor.behave(BATCH, { "sec-fetch-site": "cross-site" })).status).toBe(403);
    expect((await visitor.behave(BATCH, { "content-type": "text/plain" })).status).toBe(415);
    expect(sentinel.to("behaviour")).toHaveLength(1);
  });

  it("takes a body that the app's framework has read already", async () => {
    const reply: number[] = [];
    await visitor.does(async (s) => {
      const req: any = { method: "POST", url: "/behaviour", originalUrl: "/sentinel/behaviour", headers: { "content-type": "application/json" }, body: BATCH, socket: {} };
      const res: any = { headersSent: false, getHeader: () => undefined, setHeader: () => res, writeHead: (status: number) => { reply.push(status); return res; }, end: () => res };
      await s.route(req, res);
    });
    expect(reply).toEqual([204]);
    expect(sentinel.to("behaviour")).toHaveLength(1);
  });

  it("gives the page its script, and leaves every other address to the app", async () => {
    const script = await visitor.request("/sentinel/browser.js");
    expect([script.status, script.headers.get("content-type")]).toEqual([200, "text/javascript; charset=utf-8"]);
    expect(await script.text()).toContain("export function start");
    expect(await (await visitor.request("/sentinel/other")).json()).toBeNull();
    expect(await (await visitor.request("/sentinel/behaviour")).json()).toBeNull(); // GET
  });

  it("one visitor can't fill the queue", async () => {
    await visitor.behave();
    sentinel.replies.behaviour = silence;
    const all = await Promise.all(Array.from({ length: 30 }, () => visitor.behave()));
    expect(all.filter((r) => r.status === 429).length).toBeGreaterThan(15);
  });
});

describe("the visitor's address", () => {
  const from = async (addresses: (string | undefined)[], use: (visitor: Visitor) => Promise<any>) => {
    const given = [...addresses];
    const other = await new Shop(sentinel.url, { address: () => (given.length > 1 ? given.shift() : given[0]) }).start();
    try { return [await use(new Visitor(other)), other.problems.join()]; } finally { await other.stop(); }
  };

  it.each([undefined, "", "unknown", "1.2.3.4, 5.6.7.8", "x".repeat(300)])("that is missing or odd is the app's mistake: the connection's counts, and nobody is held (%.20s)", async (address) => {
    const [answer, problems] = await from([address], (v) => v.ask({ action: "login", proof: "code" }));
    expect(answer.do).toBe("go_on");
    expect(sentinel.to("decisions")[0].client.address).toMatch(/^(::ffff:)?127\.0\.0\.1$/);
    expect(problems).toContain("address");
    expect(problems).not.toContain("5.6.7.8");
  });

  it("without the name of a network card, which Sentinel doesn't take", async () => {
    await from(["fe80::1%eth0"], (v) => v.ask({}));
    expect(sentinel.to("decisions")[0].client.address).toBe("fe80::1");
  });

  it("new visits of one IPv6 home count together, others don't", async () => {
    const many = async (addresses: string[]) => {
      const other = await new Shop(sentinel.url, { address: (req: any) => req.headers["x-from"] }).start();
      const status = [];
      for (const address of addresses) status.push((await new Visitor(other).behave(BATCH, { "x-from": address })).status);
      await other.stop();
      return status.filter((s) => s === 204).length;
    };
    const hex = (i: number) => (i + 1).toString(16);
    expect(await many(Array.from({ length: 30 }, (_, i) => `2001:db8:0:7::${hex(i)}`))).toBe(20);
    expect(await many(Array.from({ length: 30 }, (_, i) => [`2001:db8:0:7:${hex(i)}::1`, `2001:0db8::7:0:0:${hex(i)}:1`][i % 2]!))).toBe(20);
    expect(await many(Array.from({ length: 30 }, (_, i) => `2001:db8:0:${hex(i)}::1`))).toBe(30);
    expect(await many(Array.from({ length: 30 }, (_, i) => `::ffff:10.0.0.${i}`))).toBe(30);
  });
});

describe("the app's own", () => {
  it("address of the visitor, behind a proxy", async () => {
    const other = await new Shop(sentinel.url, { address: (req: any) => req.headers["x-real-ip"] }).start();
    await new Visitor(other).request("/do"); // no question yet
    other.handler = (s, req, res) => s.ask(req, res, { action: "withdraw", user: "u-1", role: "customer" });
    await fetch(other.url + "/do", { headers: { "x-real-ip": "203.0.113.45" } });
    expect(sentinel.to("decisions")[0].client.address).toBe("203.0.113.45");
    await other.stop();
  });

  it("storage, so that several processes can serve one visitor", async () => {
    const kept = new Map<string, any>();
    const store = { get: async (id: string) => structuredClone(kept.get(id)), set: async (id: string, visit: any) => void kept.set(id, structuredClone(visit)), delete: async (id: string) => void kept.delete(id) };
    const [one, two] = [await new Shop(sentinel.url, { store }).start(), await new Shop(sentinel.url, { store }).start()];
    const first = new Visitor(one), second = new Visitor(two);
    await first.behave();
    second.cookies = first.cookies;
    await second.behave();
    expect(sentinel.to("behaviour").map((b) => b.number)).toEqual([1, 2]);
    expect(JSON.parse(JSON.stringify([...kept.values()]))).toEqual([...kept.values()]); // fits into any storage
    await one.stop();
    await two.stop();
  });

  it("browser name, when it is longer or stranger than Sentinel takes", async () => {
    await visitor.does((s, req, res) => {
      req.headers["user-agent"] = "a\tb" + "x".repeat(5000);
      return s.ask(req, res, { action: "withdraw", user: "u-1", role: "customer" });
    });
    expect(sentinel.to("decisions")[0].client.browser).toMatch(/^a b?x{2000,}$|^abx{2000,}$/);
    expect(sentinel.to("decisions")[0].client.browser.length).toBeLessThanOrEqual(2048);
  });
});

describe("a test key", () => {
  const options = { url: "http://127.0.0.1:1", settings: SETTINGS as any };
  it("does not start a real app", () => {
    const before = process.env.NODE_ENV;
    process.env.NODE_ENV = "production";
    try {
      expect(() => new Sentinel({ ...options, key: "sentinel_test_abc" })).toThrow(/test key/);
      expect(new Sentinel({ ...options, key: "sentinel_abc" }).test).toBe(false);
    } finally { process.env.NODE_ENV = before; }
    expect(new Sentinel({ ...options, key: "sentinel_test_abc" }).test).toBe(true);
  });

  it("gets the answer that the app asks for", async () => {
    const other = await new Shop(sentinel.url, { key: "sentinel_test_abc" }).start();
    sentinel.replies.decisions = decision("block", { test: true });
    sentinel.replies.sessions = json(201, { session: "ses_test_1", test: true });
    const answer = await new Visitor(other).ask({ testAnswer: "block" });
    expect([answer.do, answer.test, sentinel.to("decisions")[0].test_answer]).toEqual(["stop", true, "block"]);
    await other.stop();
  });
});

it("a refused value: the log says which field, so that it can be corrected", async () => {
  sentinel.replies.decisions = json(422, { error: { word: "bad_value", says: "x", where: ["client.address", "<b>secret</b>"], more: "x" } });
  await visitor.ask({});
  expect(shop.problems.join()).toMatch(/bad_value.*client\.address/);
  expect(shop.problems.join()).not.toContain("secret");
});

it("settings with a mistake are noticed at the start", () => {
  const make = (settings: any) => () => new Sentinel({ url: "http://127.0.0.1:1", key: "k", settings });
  expect(make({})).toThrow(/settings/);
  expect(make({ actions: { login: { ...SETTINGS.actions.login, without_answer: "allow" } } })).toThrow(/login.*without_answer/);
  expect(make({ actions: { login: { ...SETTINGS.actions.login, proofs: [] } } })).toThrow(/login.*proofs/);
  expect(() => new Sentinel({ url: "http://127.0.0.1:1", key: "", settings: SETTINGS as any })).toThrow(/key/);
});
