/** The example is copied by others, so it must not fall over (quickstart). */
import { type ChildProcess, spawn } from "node:child_process";
import { fileURLToPath } from "node:url";
import { afterEach, beforeEach, expect, it } from "vitest";
import { StandIn } from "./standin.js";

let sentinel: StandIn, app: ChildProcess, url: string;
beforeEach(async () => {
  sentinel = await new StandIn().start();
  app = spawn(process.execPath, [fileURLToPath(new URL("../example/server.mjs", import.meta.url))],
    { env: { PATH: process.env.PATH, SENTINEL_URL: sentinel.url, SENTINEL_KEY: "sentinel_x", PORT: "0" }, stdio: ["ignore", "pipe", "inherit"] });
  url = await new Promise((done) => app.stdout!.on("data", (text) => { const found = String(text).match(/http:\S+/); if (found) done(found[0]); }));
});
afterEach(async () => { app.kill(); await sentinel.stop(); });
const withdraw = (body: string) => fetch(url + "/withdraw", { method: "POST", body });

const DEEP = `{"amount": ${"[".repeat(3000)}${"]".repeat(3000)}}`;
it.each(["x", "", DEEP, "null", "5", '{"amount": [[1]]}', '{"amount": "x"}', '{"amount": -1}', "{}"])("a body that makes no sense gets 400, and the server goes on: %.30s", async (body) => {
  expect((await withdraw(body)).status).toBe(400);
  expect((await withdraw('{"amount": "250"}')).status).toBe(200);
  expect(sentinel.to("decisions").map((d) => d.details)).toEqual([{ amount: 250 }]);
});
