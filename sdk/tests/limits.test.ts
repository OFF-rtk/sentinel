/** What a real browser can't be made to do on a 60 Hz screen: faster mice, uneven frames, and events that a script made. */
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

let send: (event: object) => void, sent: any[], collector: { flush(): Promise<void>; stop(): void };
beforeEach(async () => {
  const listeners: Record<string, (event: object) => void> = {};
  const on = (type: string, listener: (event: object) => void) => { listeners[type] = listener; };
  sent = [];
  vi.stubGlobal("addEventListener", on);
  vi.stubGlobal("document", { addEventListener: on, querySelectorAll: () => [] });
  vi.stubGlobal("fetch", async (_: string, init: { body: string }) => { sent.push(JSON.parse(init.body)); return { status: 204 }; });
  vi.stubGlobal("HTMLElement", class {});
  send = (event: any) => listeners[event.type]!({ isTrusted: true, clientX: 1, clientY: 1, detail: 1, composedPath: () => [], ...event });
  collector = (await import("../dist/browser/index.js")).start();
});
afterEach(() => { collector.stop(); vi.unstubAllGlobals(); });
const points = async () => { await collector.flush(); await collector.flush(); return sent.flatMap((b) => b.pointer); };

it.each([125, 144, 240, 1000])("a mouse that moves %i times a second is sent at most 60 times", async (rate) => {
  for (let i = 0; i < rate; i++) send({ type: "mousemove", timeStamp: 1000 + (i * 1000) / rate });
  const { length } = await points();
  expect(length).toBeLessThanOrEqual(61);
  expect(length).toBeGreaterThan(45);
});

it("on a screen with 60 frames a second nearly every one is sent, also when they are uneven", async () => {
  for (let i = 0; i < 60; i++) send({ type: "mousemove", timeStamp: 1000 + i * 16.6 + (i % 3) * 0.4 });
  expect((await points()).length).toBeGreaterThanOrEqual(57);
});

it("events that a script made are not sent", async () => {
  send({ type: "mousemove", timeStamp: 1000, isTrusted: false });
  send({ type: "click", timeStamp: 1100, isTrusted: false });
  send({ type: "keydown", timeStamp: 1200, isTrusted: false, key: "a", code: "KeyA" });
  await collector.flush();
  expect(sent).toEqual([]);
});

it("flush sends what is there, also when it is more than one batch, and then stops while the mouse goes on", async () => {
  let at = 1000;
  for (let i = 0; i < 1500; i++) send({ type: "mousemove", timeStamp: (at += 20) });
  const fetched = vi.fn(async (_: string, init: { body: string }) => { sent.push(JSON.parse(init.body)); send({ type: "mousemove", timeStamp: (at += 20) }); return { status: 204 }; });
  vi.stubGlobal("fetch", fetched);
  await collector.flush();
  await new Promise((done) => setTimeout(done, 100));
  expect(sent.map((b) => b.pointer.length)).toEqual([1000, 501]);
});

describe("flush always ends, and never fails", () => {
  const WAYS: Record<string, () => unknown> = {
    "a request that never answers": () => new Promise(() => {}),
    "a send that fails": async () => { throw new TypeError("network"); },
    "a send that fails at once": () => { throw new TypeError("blocked"); },
    "a refusal": async () => ({ status: 503 }),
  };
  it.each(Object.keys(WAYS))("%s", async (way) => {
    vi.stubGlobal("fetch", WAYS[way]);
    for (let i = 0; i < 3; i++) { // the second and third find a batch that is still under way
      send({ type: "mousemove", timeStamp: 1000 + i * 100 });
      const from = performance.now();
      await collector.flush();
      expect(performance.now() - from).toBeLessThan(700);
    }
  });

  it("a request that never answers doesn't hold up the batches after it for ever", async () => {
    vi.useFakeTimers();
    vi.spyOn(AbortSignal, "timeout").mockImplementation((ms) => { const end = new AbortController(); setTimeout(() => end.abort(), ms); return end.signal; }); // the real one doesn't follow the made-up clock
    try {
      const given: AbortSignal[] = [];
      vi.stubGlobal("fetch", (_: string, init: { signal: AbortSignal; body: string }) => {
        if (given.push(init.signal) > 1) { sent.push(JSON.parse(init.body)); return Promise.resolve({ status: 204 }); }
        return new Promise((_, fail) => init.signal?.addEventListener("abort", () => fail(new Error("too slow"))));
      });
      send({ type: "mousemove", timeStamp: 1000 });
      await vi.advanceTimersByTimeAsync(30_000);
      expect(sent).toHaveLength(1);
    } finally { vi.restoreAllMocks(); vi.useRealTimers(); }
  });
});
