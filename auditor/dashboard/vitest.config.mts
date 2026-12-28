import { fileURLToPath } from "node:url";
import { defineConfig } from "vitest/config";

/** `--mode browser`: the built dashboard in Firefox and Chromium instead (`pnpm run test:browser`, which builds it first). */
export default defineConfig(({ mode }) => ({
  resolve: {
    alias: {
      "@": fileURLToPath(new URL(".", import.meta.url)),
      "next/dynamic": "next/dist/shared/lib/app-dynamic.js", // what the build uses for pages in app/
    },
  },
  test: {
    include: mode === "browser" ? ["tests/browser/*.browser.ts"] : ["tests/**/*.test.{ts,tsx}"],
    ...(mode === "browser" && { testTimeout: 60_000, hookTimeout: 60_000 }),
    globalSetup: "tests/database.ts",
    fileParallelism: false, // they share one test database
  },
}));
