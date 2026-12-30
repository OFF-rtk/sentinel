import { defineConfig } from "vitest/config";

export default defineConfig({
  test: {
    include: ["tests/**/*.test.ts"],
    fileParallelism: false, // one browser at a time, and nothing beside the tests that measure time
    testTimeout: 30_000,
    hookTimeout: 60_000,
  },
});
