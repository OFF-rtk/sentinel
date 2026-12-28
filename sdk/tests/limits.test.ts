/** What a real browser can't be made to do on a 60 Hz screen: faster mice, uneven frames, and events that a script made. */
import { afterEach, beforeEach, expect, it, vi } from "vitest";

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
