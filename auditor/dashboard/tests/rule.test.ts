// The rule that every page brings (issue 67): only the dashboard's own files, and only scripts that carry this page's number.
import { NextRequest } from "next/server";
import { expect, test } from "vitest";
import { proxy } from "@/proxy";
import config from "@/next.config";
import { analyst, login, SITE } from "./helpers";

const parts = (rule: string | null) => Object.fromEntries((rule ?? "").split(";").map((part) => part.trim().split(/\s+/)).map(([name, ...values]) => [name, values]));
const ask = (path: string, headers: Record<string, string> = {}) => proxy(new NextRequest(SITE + path, { headers }));
const ruleOf = (answer: Response) => parts(answer.headers.get("content-security-policy"));
const numbers = (rule: Record<string, string[]>) => rule["script-src"].filter((value) => value.startsWith("'nonce-"));

test("every path has the rule, also those that proxy.ts never sees", async () => {
  const [{ headers }] = await config.headers!();
  const rule = parts(headers.find(({ key }) => key === "Content-Security-Policy")!.value);
  expect(rule["default-src"]).toEqual(["'self'"]);
  expect(rule["script-src"]).toEqual(["'self'"]);
  expect(rule["frame-ancestors"]).toEqual(["'none'"]);
  expect(rule["object-src"]).toEqual(["'none'"]);
  expect(rule["base-uri"]).toEqual(["'none'"]); // default-src doesn't stand in for this one and the next
  expect(rule["form-action"]).toEqual(["'self'"]);
  expect(JSON.stringify(rule)).not.toMatch(/https?:|\*|unsafe-eval/);
});

test("each page gets a number of its own, which Next.js finds in the request", async () => {
  const cookie = await login("rule@example.com", await analyst("rule@example.com", "admin"));
  const seen = new Set<string>();
  for (const [path, headers] of [["/login", {}], ["/login", {}], ["/invitation", {}], ["/", { cookie }], ["/no/such/page", { cookie }]] as [string, Record<string, string>][]) {
    const answer = await ask(path, headers);
    const [number, ...more] = numbers(ruleOf(answer));
    expect(number, path).toMatch(/^'nonce-[A-Za-z0-9+/=]{22,}'$/);
    expect(more).toEqual([]);
    expect(answer.headers.get("x-middleware-request-content-security-policy")).toBe(answer.headers.get("content-security-policy"));
    seen.add(number);
  }
  expect(seen.size).toBe(5);
});

test("no script runs only because it stands in the page, and a visitor can't choose the number", async () => {
  const answer = await ask("/login", { "content-security-policy": "script-src 'nonce-chosen' 'unsafe-inline'" });
  const rule = ruleOf(answer);
  expect(rule["script-src"].filter((value) => value.startsWith("'unsafe"))).toEqual([]);
  expect(answer.headers.get("x-middleware-request-content-security-policy")).not.toContain("chosen");
  expect({ ...rule, "script-src": [] }).toEqual({ ...parts((await config.headers!())[0].headers[0].value), "script-src": [] }); // one rule, not two that drift apart
});

test("how to connect is open to everybody, with a number, and nothing beside it is", async () => {
  for (const path of ["/connect", "/connect/contract", "/connect/errors"]) {
    const answer = await ask(path);
    expect(answer.status).toBe(200);
    expect(numbers(ruleOf(answer))).toHaveLength(1);
  }
  for (const path of ["/connected", "/Connect", "/apps/connect"]) expect((await ask(path)).headers.get("location")).toBe(`${SITE}/login`);
});

test("the landing page is open to everybody, with a number, and nothing beside it is (issue 61)", async () => {
  const answer = await ask("/welcome");
  expect(answer.status).toBe(200);
  expect(answer.headers.get("location")).toBeNull();
  expect(numbers(ruleOf(answer))).toHaveLength(1);
  for (const path of ["/welcomes", "/Welcome", "/welcome/x", "/"]) expect((await ask(path)).headers.get("location"), path).toBe(`${SITE}/login`);
});

test("the start page of somebody who is logged in stays, and the landing page opens for them too (issue 61)", async () => {
  const cookie = await login("rule@example.com", await analyst("rule@example.com", "admin"));
  for (const path of ["/", "/welcome"]) expect((await ask(path, { cookie })).headers.get("location"), path).toBeNull();
});

test("the fonts' licence is open to everybody, as the fonts are, and only that one path (issue 61)", async () => {
  const answer = await ask("/font-licences.txt");
  expect([answer.status, answer.headers.get("location")]).toEqual([200, null]);
  for (const path of ["/Font-licences.txt", "/font-licences.txt/x", "/font-licences.txt.bak", "/x/font-licences.txt", "/font-licences", "/licences.txt", "/font-licences.txt/../apps", "/apps", "/people", "/"]) {
    expect((await ask(path)).headers.get("location"), path).toBe(`${SITE}/login`);
  }
});
