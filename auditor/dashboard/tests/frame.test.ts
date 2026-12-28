// No other page can show the dashboard in a frame: an invisible one would let the admin's own clicks change an app (review of PR 69, P-128).
// @ts-expect-error: Next.js brings it without types. It is what Next.js itself matches the paths with
import { pathToRegexp } from "next/dist/compiled/path-to-regexp";
import { expect, test } from "vitest";
import config from "@/next.config";

test.each(["/", "/login", "/apps", "/apps/shop", "/investigate/evt_1", "/api/logs", "/api/apps/shop/keys/5/revoke", "/api/auth/sign-in/email", "/no/such/page", "/earth.png"])(
  "%s says that nobody may frame it", async (path) => {
    const rules = await config.headers?.() ?? [];
    const sent = rules.filter((rule) => !rule.has && !rule.missing && pathToRegexp(rule.source).test(path)).flatMap((rule) => rule.headers);
    const content = sent.filter(({ key }) => key === "Content-Security-Policy");
    expect(content).toHaveLength(1); // of two with the same name only the last is sent
    expect(content[0].value.split(";").map((part) => part.trim())).toContain("frame-ancestors 'none'");
    expect(sent).toContainEqual({ key: "X-Frame-Options", value: "DENY" });
  });
