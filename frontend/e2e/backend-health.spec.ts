import { test, expect } from "@playwright/test";
import { installConsoleGuard } from "./utils/console-guard";

/**
 * The backend health badge (`components/shell/backend-health-badge.tsx`)
 * renders one of the honest vocabulary states from `/api/health`. This spec
 * never requires a real backend process; the default state with no
 * backend configured is "unknown", and the "live"/"unavailable" states are
 * exercised by intercepting the same-origin `/api/health` route directly
 * rather than fabricating a live investigation.
 */
test.describe("Backend health indicator", () => {
  test("renders the honest default state with no backend configured", async ({ page }) => {
    const guard = installConsoleGuard(page);
    await page.goto("/");
    // Dev mode defaults NEXT_PUBLIC_ARGUS_API_BASE_URL to localhost:8000
    // (lib/env/client.ts), so the probe is attempted and resolves to
    // "Unavailable" once nothing answers there; "Checking" may still be
    // showing at the moment of assertion. Any one of the honest vocabulary
    // states is acceptable here; this spec only proves the indicator
    // never fabricates a "Live" state with no real backend running.
    const badge = page.getByText(/Backend\s*(Checking|Unknown|Unavailable|Waking)/i).first();
    await expect(badge).toBeVisible({ timeout: 10_000 });
    await expect(page.getByText(/Backend\s*Live/i)).toHaveCount(0);
    guard.assertClean();
  });

  test("renders a connected/live state when the backend probe succeeds", async ({ page }) => {
    await page.route("**/api/health", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({ status: "live", checkedAt: new Date().toISOString() }),
      });
    });
    const guard = installConsoleGuard(page);
    await page.goto("/");
    await expect(page.getByText(/Backend\s*Live/i).first()).toBeVisible();
    guard.assertClean();
  });

  test("renders an unavailable state when the backend probe fails", async ({ page }) => {
    await page.route("**/api/health", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({ status: "unavailable", checkedAt: new Date().toISOString() }),
      });
    });
    const guard = installConsoleGuard(page);
    await page.goto("/");
    await expect(page.getByText(/Backend\s*Unavailable/i).first()).toBeVisible();
    guard.assertClean();
  });

  test("never renders low-level transport commentary (no backend call count / zero dependency wording)", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByText(/backend call/i)).toHaveCount(0);
    await expect(page.getByText(/zero dependency/i)).toHaveCount(0);
    await expect(page.getByText(/did not contact the backend/i)).toHaveCount(0);
  });
});
