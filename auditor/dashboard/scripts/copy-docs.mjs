// Copies the docs that "How to connect" shows into lib/docs.json, line by line. The image is built from this folder alone, so it can't read docs/ itself.
// And the numbers of the landing page, from three tables in the attack study, into lib/measured.json.
// A test fails when a copy is old (tests/connect.test.tsx, tests/welcome.test.tsx): npx pnpm@10.34.10 run docs
import { readFileSync, writeFileSync } from "node:fs";
import path from "node:path";

const FILES = ["docs/quickstart.md", "docs/api/README.md", "docs/api/errors.md", "docs/api/settings.md"];
const copies = Object.fromEntries(FILES.map((file) => [file, readFileSync(new URL(`../../../${file}`, import.meta.url), "utf8").split("\n")]));
writeFileSync(new URL("../lib/docs.json", import.meta.url), `${JSON.stringify(copies, null, 2)}\n`);

const STUDY = "attacks/security/RESULT.md";
const study = readFileSync(new URL(`../../../${STUDY}`, import.meta.url), "utf8");
/** The rows of the first table below a heading. */
function rowsBelow(heading) {
  const table = study.split(`\n${heading}\n`)[1]?.match(/^\|.*\|$(?:\n\|.*\|$)*/m)?.[0];
  if (!table) throw new Error(`${STUDY} has no table below "${heading}"`);
  return table.split("\n").slice(2).map((row) => row.slice(1, -1).split("|").map((cell) => cell.trim().replaceAll("`", "")));
}
const measured = {
  numbers: Object.fromEntries(rowsBelow("## Numbers on the landing page").map(([name, number, commit, day, from]) =>
    [name, { number, commit, day, from: path.posix.join(path.posix.dirname(STUDY), from.match(/\(([^)]+)\)/)[1]) }])),
  open: rowsBelow("### In plain words: what is only harder").map(([hole, says]) => ({ hole, says })),
  failed: rowsBelow("### In plain words: the tests that failed").map(([test, says]) => ({ test, says })),
};
writeFileSync(new URL("../lib/measured.json", import.meta.url), `${JSON.stringify(measured, null, 2)}\n`);
