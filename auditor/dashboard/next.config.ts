import type { NextConfig } from "next";
import { contentRule } from "./lib/rule";

const nextConfig: NextConfig = {
  output: "standalone", // the Dockerfile copies this small build
  // Every path that we answer (not Next.js's own redirects, such as /login/ to /login), so that a new page can't be forgotten: only our own files (lib/rule.ts), and nobody may show the dashboard in a frame. An
  // invisible one would let the admin's own clicks change an app (P-128). X-Frame-Options is for browsers that don't know the rule
  headers: async () => [{
    source: "/:path*",
    headers: [{ key: "Content-Security-Policy", value: contentRule() }, { key: "X-Frame-Options", value: "DENY" }],
  }],
};

export default nextConfig;
