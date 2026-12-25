import { defineConfig, devices } from "@playwright/test";

/**
 * M10.6 Phase F: real browser testing for ARGUS. Deliberately narrow:
 * high-value critical flows only, not a large end-to-end suite. Every spec
 * runs against `next dev` (no real backend process) so the app must render
 * its own honest degraded states; a handful of specs explicitly intercept
 * `/api/health` to exercise the Connected/Unavailable states as well. No
 * spec fabricates live investigation data.
 *
 * M10.10: `live-real-infra-*.spec.ts` are the exception to the paragraph
 * above on purpose: they are the real, unmocked release-gate proof
 * (LIVE-E2E-001/002) and require an already-running real FastAPI backend
 * plus ARQ worker, real MongoDB Atlas, real cloud Redis, and real Groq/
 * OpenAI credentials. They are excluded here so the default deterministic
 * suite (and CI, which never has that live infrastructure available) never
 * picks them up by accident; run them explicitly with `npx playwright test
 * e2e/live-real-infra-success.spec.ts` (see the M10.10 report for exact
 * invocation and results).
 */
const LIVE_INFRA_SPEC_PATTERN = /live-real-infra-.*\.spec\.ts/;

/**
 * Phase 7: the `phaseN-capture.spec.ts` files are visual-documentation
 * harnesses. They write PNG files straight into
 * `docs/frontend-revamp/phaseN-screenshots/` and assert almost nothing about
 * application truth. Before Phase 7 they lived in `testDir` with no filter,
 * so a plain `npx playwright test` ran them and silently rewrote historical
 * screenshot archives from earlier phases. They are excluded from the
 * default release gate here and are now run intentionally through
 * `playwright.capture.config.ts` (`npm run test:e2e:capture`), which is the
 * only Playwright config that matches them. Do not delete the capture specs
 * and do not remove this exclusion.
 */
const CAPTURE_SPEC_PATTERN = /-capture\.spec\.ts$/;

export default defineConfig({
  testDir: "./e2e",
  // showcase.spec.ts needs its own build: see playwright.showcase.config.ts.
  testIgnore: [LIVE_INFRA_SPEC_PATTERN, CAPTURE_SPEC_PATTERN, /showcase\.spec\.ts/],
  // The local Next dev server compiles cold replay routes on demand. Multiple
  // simultaneous browser workers can starve those compilations, yielding empty
  // pages within the assertion window even though each route succeeds alone.
  // Keep release-gate browser verification deterministic without inflating
  // application or assertion timeouts.
  fullyParallel: false,
  workers: 1,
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
    {
      // M10.10 correction pass: one focused 4K desktop smoke pass, scoped
      // to its own file (see e2e/responsive-4k.spec.ts), not a duplicate of
      // the full desktop/tablet/mobile matrix above.
      name: "4k",
      use: { ...devices["Desktop Chrome"], viewport: { width: 3840, height: 2160 } },
      testMatch: /responsive-4k\.spec\.ts/,
    },
  ],
  webServer: {
    command: "npx next dev -p 3100",
    url: "http://localhost:3100",
    reuseExistingServer: !process.env.CI,
    timeout: 120_000,
  },
});
