/** The quickstart shows the files that the example runs, so what a reader copies is what is tested (FR-011). */
import { readFileSync } from "node:fs";
import { expect, it } from "vitest";
import { Sentinel } from "../dist/server/index.js";

const read = (path: string) => readFileSync(new URL(path, import.meta.url), "utf8");
const quickstart = read("../../docs/quickstart.md");

it.each([["settings.json", "json"], ["server.mjs", "js"], ["page.html", "html"]])("%s", (file, language) => {
  const [, shown] = quickstart.match(new RegExp(`^\\*\\*\`${file}\`\\*\\*[^]*?^\`\`\`${language}\\n([^]*?)^\`\`\`$`, "m"))!;
  expect(shown).toBe(read(`../example/${file}`));
});

it("the words of its tables are the ones the example says", () => {
  const server = read("../example/server.mjs");
  for (const [, says] of quickstart.matchAll(/^\| (?:allow|challenge|block) \| (.*) \|$/gm)) expect(server.replace("${form.amount}", "250")).toContain(says);
});

it("every call that the README names exists", () => {
  const readme = read("../README.md");
  const names = [...readme.matchAll(/(?:sentinel\.|`|, `)(route|ask|loggedIn|forget|loginFailed|proofFailed|fraud)\(/g)].map((m) => m[1]!);
  const sentinel = new Sentinel({ url: "http://127.0.0.1:1", key: "k", settings: JSON.parse(read("../example/settings.json")) });
  expect(new Set(names)).toEqual(new Set(["route", "ask", "loggedIn", "forget", "loginFailed", "proofFailed", "fraud"]));
  for (const name of names) expect(typeof (sentinel as any)[name]).toBe("function");
});
