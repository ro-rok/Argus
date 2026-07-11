import { defineConfig, devices } from "@playwright/test";

/**
 * M10.6 Phase F: real browser testing for ARGUS. Deliberately narrow:
 * high-value critical flows only, not a large end-to-end suite. Every spec
 * runs against `next dev` (no real backend process) so the app must render
 * its own honest degraded states; a handful of specs explicitly intercept
 * `/api/health` to exercise the Connected/Unavailable states as well. No
 * spec fabricates live investigation data.
 */
export default defineConfig({
  testDir: "./e2e",
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  reporter: [["list"]],
  timeout: 30_000,
  use: {
    baseURL: "http://localhost:3100",
    trace: "off",
    screenshot: "off",
  },
  projects: [
    {
      name: "desktop",
      use: { ...devices["Desktop Chrome"], viewport: { width: 1440, height: 900 } },
    },
    {
      // Chromium-engine emulation (viewport/touch only) rather than the
      // WebKit-backed iPad preset; keeps this suite to a single installed
      // browser engine (chromium) instead of requiring a second ~100MB+
      // WebKit download for viewport-level responsive QA.
      name: "tablet",
      use: { ...devices["Desktop Chrome"], viewport: { width: 820, height: 1180 }, hasTouch: true },
      testMatch: /responsive\.spec\.ts/,
    },
    {
      name: "mobile",
      use: { ...devices["Desktop Chrome"], viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true },
      testMatch: /responsive\.spec\.ts/,
    },
  ],
  webServer: {
    command: "npx next dev -p 3100",
    url: "http://localhost:3100",
    reuseExistingServer: !process.env.CI,
    timeout: 120_000,
  },
});
