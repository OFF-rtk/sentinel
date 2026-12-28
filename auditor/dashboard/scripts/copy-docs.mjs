// Copies the docs that "How to connect" shows into lib/docs.json, line by line. The image is built from this folder alone, so it can't read docs/ itself.
// A test fails when the copy is old (tests/connect.test.tsx): npx pnpm@10.34.10 run docs
import { readFileSync, writeFileSync } from "node:fs";

const FILES = ["docs/quickstart.md", "docs/api/README.md", "docs/api/errors.md", "docs/api/settings.md"];
const copies = Object.fromEntries(FILES.map((file) => [file, readFileSync(new URL(`../../../${file}`, import.meta.url), "utf8").split("\n")]));
writeFileSync(new URL("../lib/docs.json", import.meta.url), `${JSON.stringify(copies, null, 2)}\n`);
