/** The console's route (issue 60): it reaches one address of the engine, with a test key only, and is no way to try out keys. */
import { afterAll, afterEach, beforeAll, beforeEach, expect, test, vi } from "vitest";
import { DISGUISED, REAL_KEY, startEngine, TEST_KEY } from "./engine";
import { request, SITE } from "./helpers";

let engine: Awaited<ReturnType<typeof startEngine>>, POST: (request: Request) => Promise<Response>;
const printed: string[] = [];
beforeAll(async () => { engine = await startEngine(); });
afterAll(() => engine.stop());
beforeEach(async () => {
  vi.resetModules(); // the limits begin again
  vi.stubEnv("SENTINEL_ENGINE_URL", engine.url);
  POST = (await import("@/app/api/console/route")).POST;
  engine.got.length = printed.length = 0;
  for (const level of ["log", "info", "warn", "error", "debug"] as const) vi.spyOn(console, level).mockImplementation((...what) => { printed.push(what.map((w) => w instanceof Error ? `${w.stack} ${w.cause}` : String(w)).join(" ")); });
});
afterEach(() => { vi.useRealTimers(); vi.restoreAllMocks(); vi.unstubAllEnvs(); });

const QUESTION = { session: "ses_test_...", question: "q-1", action: "login", user: "anybody", role: "customer", test_answer: "allow" };
const send = (body: unknown) => POST(request("/api/console", "", { method: "POST", body: typeof body === "string" ? body : JSON.stringify(body) }));
const ask = (key: unknown, question: unknown = QUESTION) => send({ key, question });
const unknownKey = (i: number) => `sentinel_test_${String(i).padStart(43, "x")}`;
async function refused(answer: Response, status: number, error: string) {
  expect([answer.status, await answer.json()]).toEqual([status, { error }]);
}

test("somebody without a login gets the engine's three answers with a test key", async () => {
  for (const test_answer of ["allow", "challenge", "block"]) {
    const answer = await ask(TEST_KEY, { ...QUESTION, test_answer });
    expect(answer.status).toBe(200);
    expect(answer.headers.get("cache-control")).toBe("no-store");
    expect(await answer.json()).toMatchObject({ status: 200, answer: { decision: test_answer, test: true } });
  }
  expect(engine.got.map((r) => [r.method, r.url, r.headers.authorization])).toEqual(Array(3).fill(["POST", "/v1/decisions", `Bearer ${TEST_KEY}`]));
  expect(engine.got[0].body).toEqual(QUESTION); // as it was sent, nothing added
  expect(engine.got[0].headers.cookie).toBeUndefined();
});

test("an error of the engine comes back as it is", async () => {
  expect(await (await ask(TEST_KEY, { ...QUESTION, action: "logn" })).json()).toMatchObject({ status: 422, answer: { error: { word: "unknown_action" } } });
  expect(await (await ask(unknownKey(1))).json()).toMatchObject({ status: 401, answer: { error: { word: "key_needed" } } });
});

test.each([
  ["a real key", REAL_KEY], ["a real key in capitals", REAL_KEY.toUpperCase()], ["the first app's key", "a1".repeat(24)], ["a test key with more behind it", `${TEST_KEY}x`],
  ["two keys", `${TEST_KEY}\r\nx: ${REAL_KEY}`], ["a line end", `${TEST_KEY}\n`], ["nothing", undefined], ["a list", [TEST_KEY]], ["an object", { key: TEST_KEY }],
])("never reaches the engine: %s", async (_, key) => {
  await refused(await ask(key), 422, "no_test_key");
  expect(engine.got).toEqual([]);
});

test.each([
  ["without test_answer", { ...QUESTION, test_answer: undefined }], ["null", { ...QUESTION, test_answer: null }], ["a list", { ...QUESTION, test_answer: [] }], ["no object", "x"],
  ["a list as question", [QUESTION]], ["nothing", undefined],
])("a question that a real key could ask is not passed on: %s", async (_, question) => {
  await refused(await ask(TEST_KEY, question === undefined ? null : question), 422, "no_test_answer");
  expect(engine.got).toEqual([]);
});

test("test_answer that only seems to be there doesn't count", async () => {
  await refused(await send(`{"key":"${TEST_KEY}","question":{"__proto__":{"test_answer":"allow"},"action":"login"}}`), 422, "no_test_answer");
  await refused(await send(`{"key":"${TEST_KEY}","question":{"test_answer":"allow","test_answer":null}}`), 422, "no_test_answer");
  expect(engine.got).toEqual([]);
});

test("a real key that looks like a test key: the engine says so, and nothing of its answer is shown", async () => {
  await refused(await ask(DISGUISED), 422, "no_test_key");
  engine.says(200, JSON.stringify({ decision: "allow", test: false }));
  await refused(await ask(DISGUISED), 422, "no_test_key");
});

test("only our own pages may send", async () => {
  for (const origin of ["https://elsewhere.example", ""]) {
    const answer = await POST(new Request(`${SITE}/api/console`, { method: "POST", headers: { ...(origin && { origin }), "content-type": "application/json" }, body: JSON.stringify({ key: TEST_KEY, question: QUESTION }) }));
    await refused(answer, 403, "other_page");
  }
  expect(engine.got).toEqual([]);
});

test("strangers share 10 tries at a key in 10 seconds, and a key that worked has 20 of its own", async () => {
  vi.useFakeTimers({ toFake: ["Date"] });
  expect((await ask(TEST_KEY)).status).toBe(200); // the first of the 10
  for (let i = 0; i < 9; i++) expect((await ask(unknownKey(i))).status).toBe(200);
  await refused(await ask(unknownKey(99)), 429, "too_many_tries");
  expect(engine.got).toHaveLength(10);
  for (let i = 0; i < 20; i++) expect((await ask(TEST_KEY)).status).toBe(200); // strangers can't shut out who is at work
  await refused(await ask(TEST_KEY), 429, "too_many_tries");
  vi.setSystemTime(Date.now() + 10_001);
  expect((await ask(unknownKey(99))).status).toBe(200);
  expect((await ask(TEST_KEY)).status).toBe(200);
});

test("a key that was revoked is a stranger's again", async () => {
  vi.useFakeTimers({ toFake: ["Date"] });
  await ask(TEST_KEY);
  engine.says(401, JSON.stringify({ error: { word: "key_needed" } }));
  await ask(TEST_KEY);
  for (let i = 0; i < 9; i++) await ask(unknownKey(i));
  await refused(await ask(TEST_KEY), 429, "too_many_tries");
});

test("without an answer it says so, and follows the engine nowhere else", async () => {
  const other = await startEngine();
  engine.says(307, "", { location: `${other.url}/v1/decisions` });
  await refused(await ask(TEST_KEY), 502, "engine_away");
  expect(other.got).toEqual([]);
  await other.stop();
  engine.says(200, "<html>");
  await refused(await ask(TEST_KEY), 502, "engine_away");
  for (const address of ["http://127.0.0.1:1", "", "nowhere"]) {
    vi.stubEnv("SENTINEL_ENGINE_URL", address);
    await refused(await ask(TEST_KEY), 502, "engine_away");
  }
});

test("too large, or nested too deep, is a clear no", async () => {
  await refused(await ask(TEST_KEY, { ...QUESTION, user: "x".repeat(100_001) }), 422, "too_large");
  const deep = `${'{"a":'.repeat(16_000)}1${"}".repeat(16_000)}`;
  await refused(await send(`{"key":"${TEST_KEY}","question":{"test_answer":"allow","details":${deep}}}`), 422, "too_large");
  expect(engine.got).toEqual([]);
});

test("the key is in no log and no answer, whatever happens", async () => {
  const answers = [];
  for (const key of [TEST_KEY, REAL_KEY, DISGUISED, unknownKey(1), `${TEST_KEY}\n`]) answers.push(await (await ask(key)).text());
  for (const [status, text] of [[500, "oops"], [200, "<html>"]] as const) {
    engine.says(status, text);
    answers.push(await (await ask(TEST_KEY)).text());
  }
  vi.stubEnv("SENTINEL_ENGINE_URL", "http://127.0.0.1:1");
  answers.push(await (await ask(TEST_KEY)).text());
  expect(printed.length).toBeGreaterThan(0); // something was written down, so this test sees the log
  expect([...answers, ...printed].join()).not.toMatch(/sentinel_|x{20}|t{20}|r{20}|d{20}/);
});
