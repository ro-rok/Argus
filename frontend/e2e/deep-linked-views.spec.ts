import { test, expect, type Page } from "@playwright/test";

/**
 * A prerendered page opened with a query already in its address must still
 * let its tabs and filters change that query. A production build used to
 * ignore query-only router updates there once the page had settled, which
 * `next dev` never showed.
 */

async function openSettled(page: Page, url: string) {
  await page.route("**/api/argus/incidents", (route) =>
    route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify([]) }),
  );
  await page.goto(url);
  await page.waitForLoadState("networkidle");
}

test.describe("Views opened from a link stay changeable", () => {
  test("Lab tabs", async ({ page }) => {
    await openSettled(page, "/lab?tab=grounding");
    const models = page.getByRole("tab", { name: "Models", exact: true });
    await models.click();
    await expect(page).toHaveURL(/tab=models/);
    await expect(models).toHaveAttribute("aria-selected", "true");
  });

  test("Incident corpus views", async ({ page }) => {
    await openSettled(page, "/incidents?view=fault-classes");
    const evolution = page.getByRole("tab", { name: /Engineering Evolution/ });
    await evolution.click();
    await expect(page).toHaveURL(/view=engineering-evolution/);
    await expect(evolution).toHaveAttribute("aria-selected", "true");
  });

  test("Compare sides", async ({ page }) => {
    await openSettled(page, "/compare?a=REAL-INC-003&b=REAL-INC-005");
    await page.getByRole("button", { name: "Swap A and B" }).click();
    await expect(page).toHaveURL(/a=REAL-INC-005&b=REAL-INC-003/);
    await expect(page.getByRole("table", { name: /Comparison of REAL-INC-005 and REAL-INC-003/ })).toBeVisible();
  });
});
