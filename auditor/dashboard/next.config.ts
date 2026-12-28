import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  output: "standalone", // the Dockerfile copies this small build
  // Nobody may show the dashboard in a frame: an invisible one would let the admin's own clicks change an app (P-128).
  // Every path, so that a new page can't be forgotten. The older header is for browsers that don't know the first
  headers: async () => [{
    source: "/:path*",
    headers: [{ key: "Content-Security-Policy", value: "frame-ancestors 'none'" }, { key: "X-Frame-Options", value: "DENY" }],
  }],
};

export default nextConfig;
