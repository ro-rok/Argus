import { defineConfig, devices } from "@playwright/test";

/**
 * Phase 7 visual-capture configuration. This is the ONLY Playwright config
 * that runs the `phaseN-capture.spec.ts` documentation harnesses. It is not
 * auto-discovered (Playwright only auto-loads `playwright.config.ts`), so it
 * never participates in `npx playwright test` / the release gate; run it
 * deliberately:
 *
 *   npm run test:e2e:capture
 *   # or a single phase:
 *   npx playwright test --config=playwright.capture.config.ts e2e/phase7-capture.spec.ts
 *
 * The capture specs each drive their own viewports and write PNGs directly
 * into `docs/frontend-revamp/phaseN-screenshots/`. They assert only "this
 * composed at this viewport without horizontal document overflow"; they are
 * documentation, not release verification. Re-running an earlier phase's
 * capture spec will overwrite that phase's archived screenshots on purpose
 * (that is what the command is for) — the point of splitting it out is that
 * the normal release run can no longer do so by accident.
 */

const CAPTURE_SPEC_PATTERN = /-capture\.spec\.ts$/;

export default defineConfig({
  testDir: "./e2e",
  testMatch: CAPTURE_SPEC_PATTERN,
  fullyParallel: false,
  workers: 1,
  forbidOnly: !!process.env.CI,
  retries: 0,
  reporter: [["list"]],
  timeout: 60_000,
  outputDir: "./test-results/capture",
  use: {
    baseURL: "http://localhost:3100",
    trace: "off",
    screenshot: "off",
  },
  projects: [
    {
      name: "capture",
      use: { ...devices["Desktop Chrome"], viewport: { width: 1440, height: 900 } },
    },
  ],
  webServer: {
    command: "npx next dev -p 3100",
    url: "http://localhost:3100",
    reuseExistingServer: !process.env.CI,
    timeout: 120_000,
  },
});
