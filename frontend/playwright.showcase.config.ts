import { defineConfig, devices } from "@playwright/test";

/** The showcase build is checked as a production build: the flag is read at build time. */
export default defineConfig({
  testDir: "./e2e",
  testMatch: /showcase\.spec\.ts/,
  workers: 1,
  reporter: [["list"]],
  timeout: 30_000,
  use: { baseURL: "http://localhost:3101" },
  projects: [{ name: "desktop", use: { ...devices["Desktop Chrome"], viewport: { width: 1440, height: 900 } } }],
  webServer: {
    command: "pnpm build && pnpm start -p 3101",
    url: "http://localhost:3101/experiments",
    env: { NEXT_PUBLIC_ARGUS_SHOWCASE: "true" },
    reuseExistingServer: false,
    timeout: 300_000,
  },
});
