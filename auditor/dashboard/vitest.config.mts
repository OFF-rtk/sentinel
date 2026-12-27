import { fileURLToPath } from "node:url";
import { defineConfig } from "vitest/config";

export default defineConfig({
  resolve: {
    alias: {
      "@": fileURLToPath(new URL(".", import.meta.url)),
      "next/dynamic": "next/dist/shared/lib/app-dynamic.js", // what the build uses for pages in app/
    },
  },
  test: {
    include: ["tests/**/*.test.{ts,tsx}"],
    globalSetup: "tests/database.ts",
    fileParallelism: false, // they share one test database
  },
});
