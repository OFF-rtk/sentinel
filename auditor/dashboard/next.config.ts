import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  output: "standalone", // the Dockerfile copies this small build
};

export default nextConfig;
