// @vitest-environment jsdom
/** The landing page (issue 61, US10): each number is the one in the file it comes from, and nothing is claimed that wasn't measured. */
import { existsSync, readdirSync, readFileSync } from "node:fs";
import path from "node:path";
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import WelcomePage from "@/app/welcome/page";
import copy from "@/lib/measured.json";

vi.mock("next/font/google", () => ({ Schibsted_Grotesk: () => ({ variable: "", className: "" }) }));
vi.mock("@/lib/database", () => { throw new Error("the landing page reads nothing from the database"); });

const REPO = path.resolve(import.meta.dirname, "../../..");
const read = (file: string) => readFileSync(path.join(REPO, file), "utf8");
const STUDY = "attacks/security/RESULT.md";

/** The rows of the first table below a line of the study. */
const rowsBelow = (line: string) => {
  const [, below] = read(STUDY).split(`\n${line}\n`);
  expect(below, line).toBeDefined();
  const table = below.split("\n").slice(below.split("\n").findIndex((l) => l.startsWith("|")));
  return table.slice(2, table.findIndex((l) => !l.startsWith("|"))).map((row) => row.slice(1, -1).split("|").map((cell) => cell.trim()));
};
const NUMBERS = "## Numbers on the landing page", OPEN = "### In plain words: what is only harder", FAILED = "### In plain words: the tests that failed";
const numbers = () => Object.fromEntries(rowsBelow(NUMBERS).map(([name, number, commit, day, from]) =>
  [name.replaceAll("`", ""), { number, commit: commit.replaceAll("`", ""), day, from: path.posix.join("attacks/security", /\(([^)]+)\)/.exec(from)![1]) }]));

let root: Root;
beforeEach(async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  root = createRoot(document.body.appendChild(document.createElement("div")));
  await act(async () => root.render(<WelcomePage />));
});
afterEach(async () => {
  await act(async () => root.unmount());
  document.body.innerHTML = "";
  vi.unstubAllGlobals();
});
const words = () => document.body.textContent!.replaceAll(/\s+/g, " ");
const links = () => [...document.querySelectorAll("a[href]")].map((a) => a.getAttribute("href")!);

describe("the numbers", () => {
  test("the page's copy is the table in the study", () => {
    // Different? In auditor/dashboard: npx pnpm@10.34.10 run docs
    expect(copy.numbers).toEqual(numbers());
    expect(copy.open).toEqual(rowsBelow(OPEN).map(([hole, says]) => ({ hole, says })));
    expect(copy.failed).toEqual(rowsBelow(FAILED).map(([test, says]) => ({ test: test.replaceAll("`", ""), says })));
  });

  test("each is what its source says", () => {
    const { stranger_first, harmless_questions, stranger_before, stranger_now, owner_now, holes_closed, holes_harder, study_passed, ...more } = numbers();
    expect(more).toEqual({}); // a new number needs a check here

    const accounts = (file: string, line: string) => `${new RegExp(`${line}: (\\d+)`).exec(read(file))![1]} of ${read(file).match(/stranger holds keys/g)!.length}`;
    expect(stranger_first.number).toBe(accounts(stranger_first.from, "stranger challenged straight away"));
    expect(new Set([...read(harmless_questions.from).matchAll(/\d+ of (\d+) pages allowed, then/g)].map(([, n]) => n))).toEqual(new Set([harmless_questions.number]));
    expect(stranger_before.number).toBe(accounts(stranger_before.from, "stranger allowed after the 15 questions"));
    expect(stranger_now.number).toBe(accounts(stranger_now.from, "stranger allowed after the 15 questions"));
    expect(owner_now.number).toBe(accounts(owner_now.from, "owner allowed"));

    const holes = rowsBelow("## After the fixes").map((row) => row[2].replaceAll("*", ""));
    const count = (state: string) => `${holes.filter((hole) => hole === state).length} of ${holes.length}`;
    // PRIV-12 and "PRIV-12, second part" are rows of their own, as in the study's count
    expect(holes_closed.number).toBe(count("closed"));
    expect(holes_harder.number).toBe(count("harder"));

    let ran = 0, failed = 0;
    const names: string[] = [];
    for (const file of readdirSync(path.join(REPO, study_passed.from)).filter((name) => /^test_.*\.txt$/.test(name))) {
      const output = read(path.join(study_passed.from, file));
      ran += Number(/^Ran (\d+) tests? in/m.exec(output)![1]);
      for (const [, n] of (/^FAILED \((.*)\)/m.exec(output)?.[1] ?? "").matchAll(/=(\d+)/g)) failed += Number(n);
      for (const [, name] of output.matchAll(/^(?:FAIL|ERROR): (\w+) /gm)) names.push(name);
    }
    expect(study_passed.number).toBe(`${ran - failed} of ${ran}`);
    // Every test that failed is told in plain words
    expect(copy.failed.map(({ test }) => test).sort()).toEqual(names.sort());
    for (const { says } of copy.failed) expect(words()).toContain(says);
  });

  test("each was measured on the commit and the day it names", () => {
    const study = read(STUDY);
    const [, first, firstDay] = /^# Results: attacking Sentinel at `(\w+)`\n\nRun on ([\d-]+) /.exec(study)!;
    const [, newest, newestDay, outputs] = /\*\*The newest whole run\*\* \(issue \d+, `(\w+)`, ([\d-]+)\)[^\n]*Outputs: `(results\/[^`]+)`/.exec(study)!;
    const [, againDay, again] = /The whole study ran once more on ([\d-]+), on `(\w+)`/.exec(study)!;
    const days: Record<string, string> = { [first]: firstDay, [newest]: newestDay, [again]: againDay };
    const counted = /\| Result on `(\w+)` \|/.exec(study)![1]; // the heading of the table of holes

    for (const [name, { commit, day, from }] of Object.entries(numbers())) {
      const [file, place] = from.split("#");
      const own = file.startsWith(`attacks/security/${outputs}`) ? newest : file === STUDY ? counted : first;
      expect({ name, commit, day }).toEqual({ name, commit: own, day: days[own] });
      if (own === first) expect(path.posix.dirname(file)).toBe("attacks/security/results"); // the first run's outputs have no folder of their own
      if (place) expect(study.toLowerCase()).toContain(`\n## ${place.replaceAll("-", " ")}\n`);
    }
  });

  test("each stands on the page with its commit and a link to its source, and there is no other number", () => {
    for (const [name, { number, commit, from }] of Object.entries(numbers())) {
      const places = [...document.querySelectorAll(`[data-number~="${name}"]`)];
      expect(places.length, name).toBeGreaterThan(0);
      expect(places.some((place) => place.textContent!.includes(number)), name).toBe(true);
      const source = [...document.querySelectorAll(`[data-source~="${name}"]`)];
      expect(source.length, name).toBeGreaterThan(0);
      const leads = source.flatMap((place) => [...place.querySelectorAll("a")].map((a) => a.href));
      expect(leads, name).toContain(`https://github.com/OFF-rtk/sentinel/commit/${commit}`);
      expect(leads.some((href) => new RegExp(`/(blob|tree)/main/${from.replace(/\/$/, "")}`).test(href)), name).toBe(true);
    }
    document.querySelectorAll("[data-number], [data-source], pre").forEach((place) => place.remove());
    expect(words().replaceAll(/\b2022\b/g, "")).not.toMatch(/\d/); // the year of the case, whose sources are one click away
  });
});

test("it says what isn't solved: every hole that is only harder, no real users, one laptop", () => {
  const harder = rowsBelow("## After the fixes").filter((row) => row[2].includes("harder")).map((row) => row[0]);
  expect(copy.open.map(({ hole }) => hole)).toEqual(harder);
  for (const { says } of copy.open) expect(words()).toContain(says);
  expect(words()).toMatch(/no real users/i);
  expect(words()).toMatch(/one laptop/i);
  expect(words()).toMatch(/by mistake/i);
});

test("it names everything that Sentinel looks at, and says that the visitor's address goes there", () => {
  const [, table] = read("docs/api/README.md").split("| `reasons` | |\n|---|---|\n");
  const reasons = table.split("\n\n")[0].split("\n").flatMap((row) => [...row.split("|")[1].matchAll(/`(\w+)`/g)].map(([, reason]) => reason));
  const said: Record<string, RegExp> = {
    unknown_device: /proven that this device is theirs/, blocked_before: /blocked before/, unusual_typing: /typing fit the owner/, unusual_mouse: /unlike a hand/,
    fast_travel: /too far from the last place/, robot_mouse: /as no hand does/, too_many_strikes: /too much gone wrong/,
  };
  expect(Object.keys(said).sort()).toEqual(reasons.sort()); // a new reason in the contract needs a word here
  for (const [reason, sentence] of Object.entries(said)) expect(words(), reason).toMatch(sentence);
  expect(words()).toMatch(/sends the visitor.s network address/);
  expect(words()).toMatch(/What somebody types is never sent/);
  // engine/assets/README.md: without the file every place is "unknown"
  expect(words()).toMatch(/Only with the free location file, which a new Sentinel doesn.t have yet/);
});

test("the title is in the main part, where the first link leads", () => {
  expect(document.querySelector("main#content h1")).not.toBeNull();
});

test("the fonts' licence is with them", () => {
  const licence = read("auditor/dashboard/public/font-licences.txt");
  for (const words of ["Schibsted-Grotesk Project Authors", "Geist Project Authors", "SIL OPEN FONT LICENSE Version 1.1"]) expect(licence).toContain(words);
});

test("it claims nothing that wasn't measured, and sells nothing", () => {
  document.querySelector("pre")!.remove(); // the contract's own example, which has a "role": "customer"
  expect(words()).not.toMatch(/\b(stops|detects|prevents|protects|catches|guarantees?|secure|fast|trusted by|customers?|sign up|pricing)\b/i);
  expect(words()).not.toMatch(/draftkings/i); // the case is named where its sources are
  expect(document.querySelectorAll("form, input, textarea, select, blockquote, img").length).toBe(0);
  expect(document.body.innerHTML).not.toMatch(/127\.0\.0\.1|localhost|\b(?:10|192\.168|172\.(?:1[6-9]|2\d|3[01]))\.\d|[\w.]+@[\w-]+\.\w/);
});

test("it leads to how to connect, the console, the login, and files that are there", () => {
  for (const href of ["/connect", "/connect#console", "/login"]) expect(links()).toContain(href);
  for (const href of links()) {
    if (/^(\/connect(#console)?|\/login)$/.test(href)) continue;
    if (href.startsWith("#")) { expect(document.getElementById(href.slice(1)), href).not.toBeNull(); continue; }
    const url = new URL(href);
    expect(url.origin + url.pathname, href).toMatch(/^https:\/\/github\.com\/OFF-rtk\/sentinel(\/|$)/);
    const file = /\/(?:blob|tree)\/main\/(.+)$/.exec(url.pathname)?.[1];
    if (file) expect(existsSync(path.join(REPO, file)), href).toBe(true);
  }
});
