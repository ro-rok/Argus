import path from "node:path";
import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["./tests/setup.ts"],
    include: ["tests/**/*.test.{ts,tsx}"],
    // The jsdom suite exercises dynamic imports and browser-global mocks.
    // Concurrent files exhaust the local runner and cause timeouts that leave
    // late continuations to pollute a subsequent file. Keep the release gate
    // deterministic; component-level tests remain independently parallel-safe.
    fileParallelism: false,
    maxWorkers: 1,
  },
  resolve: {
    alias: {
      "@": path.resolve(__dirname, "."),
    },
  },
});
