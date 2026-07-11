import { test, expect } from "@playwright/test";
import { installConsoleGuard } from "./utils/console-guard";

test.describe("Architecture", () => {
  test("loads with one h1, a keyboard-accessible component selection, and no console errors", async ({ page }) => {
    const guard = installConsoleGuard(page);
    await page.goto("/architecture");

    await expect(page.locator("h1")).toHaveCount(1);

    const flowStep = page.getByRole("button", { name: /LangGraph investigation/i }).first();
    await expect(flowStep).toBeVisible();
    await flowStep.focus();
    await expect(flowStep).toBeFocused();
    await page.keyboard.press("Enter");

    await expect(page.getByText(/Future work: not implemented/i)).toBeVisible();
    await expect(page.getByText(/PagerDuty/i)).toBeVisible();

    guard.assertClean();
  });

  test("Engineering mode reveals implementation paths that Story mode does not", async ({ page }) => {
    await page.goto("/architecture");
    const firstComponent = page.getByRole("button", { name: /Alert ingestion/i });
    await firstComponent.click();

    await expect(page.getByText("backend/app/api/routes/alerts.py")).toHaveCount(0);

    const modeToggle = page.getByRole("switch").first();
    await modeToggle.click();
    // Two honest locations now render the same real path (the "Implementation"
    // field and the Evidence list); .first() is sufficient to prove
    // Engineering mode reveals it at all, which Story mode did not.
    await expect(page.getByText("backend/app/api/routes/alerts.py").first()).toBeVisible();
  });
});

test.describe("Engineering journey", () => {
  test("loads with one h1, stage navigation is keyboard accessible, and no console errors", async ({ page }) => {
    const guard = installConsoleGuard(page);
    await page.goto("/engineering");

    await expect(page.locator("h1")).toHaveCount(1);

    const firstStage = page.getByRole("button", { name: /Prototype retrieval/i });
    await expect(firstStage).toHaveAttribute("aria-pressed", "true");

    const secondStage = page.getByRole("button", { name: /Full investigation graph/i });
    await secondStage.focus();
    await expect(secondStage).toBeFocused();
    await page.keyboard.press("Enter");
    await expect(secondStage).toHaveAttribute("aria-pressed", "true");

    await expect(page.getByText("What became measurable afterward")).toBeVisible();

    guard.assertClean();
  });
});
