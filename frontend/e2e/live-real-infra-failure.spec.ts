import { test, expect } from "@playwright/test";

/**
 * M10.10 LIVE-E2E-002: real browser to backend failure path. Zero network
 * mocks, same real infrastructure as `live-real-infra-success.spec.ts`
 * (real Mongo Atlas, real cloud Redis, real backend/worker processes). The
 * only deliberately controlled input is a fixed sentinel string inside
 * `alert_text` that the backend's `InvestigationService.
 * _should_inject_e2e_failure()` recognizes ONLY when the operator has also
 * explicitly set ARGUS_E2E_FAILURE_INJECTION_ENABLED=true and the
 * deployment environment is not production (see
 * `backend/app/services/investigation.py`). Everything downstream of that
 * decision (mark_failed, the real investigation.failed event, real SSE
 * delivery, real durable persistence) is the same, unmodified production
 * failure path a genuine provider/graph exception would also take.
 */
test.describe("Real live infra failure path", () => {
  test.setTimeout(2 * 60 * 1000);

  test("a sentinel-triggered failure reaches the browser through real SSE with a bounded reason, and survives reload", async ({ page }) => {
    const incidentId = `INC-M10-10-LIVE-FAIL-${Date.now()}`;

    const consoleErrors: string[] = [];
    page.on("console", (message) => {
      if (message.type() === "error") consoleErrors.push(message.text());
    });

    await page.goto("/investigate");
    await page.getByLabel(/Service/).fill("checkout-service");
    await page.getByLabel(/Alert text/).fill(
      "PagerDuty P1: checkout-service failing. ARGUS_E2E_FORCE_FAILURE_V1 (M10.10 real live E2E failure proof)",
    );
    await page.getByText("Advanced (optional)").click();
    await page.getByPlaceholder("INC-2026-0711-01").fill(incidentId);

    await page.getByRole("button", { name: "Start investigation", exact: true }).click();
    await page.waitForURL(`**/investigate/${incidentId}`, { timeout: 30_000 });

    await expect(page.locator("header").getByText("Failed", { exact: true })).toBeVisible({ timeout: 30_000 });
    await expect(page.getByText("Why it stopped")).toBeVisible({ timeout: 10_000 });
    await expect(page.getByText("e2e_forced_failure").first()).toBeVisible({ timeout: 10_000 });

    // Bounded, safe: no stack trace, no secret material, no raw exception text.
    const bodyText = await page.locator("body").innerText();
    expect(bodyText).not.toContain("Traceback");
    expect(bodyText.toLowerCase()).not.toContain("mongodb+srv://");
    expect(bodyText.toLowerCase()).not.toContain("redis://");

    await page.reload();
    await expect(page.locator("header").getByText("Failed", { exact: true })).toBeVisible({ timeout: 30_000 });
    await expect(page.getByText("e2e_forced_failure").first()).toBeVisible({ timeout: 10_000 });

    const seriousConsoleErrors = consoleErrors.filter((text) => !text.includes("Failed to load resource"));
    expect(seriousConsoleErrors, `Unexpected console errors: ${seriousConsoleErrors.join("; ")}`).toEqual([]);
  });
});
