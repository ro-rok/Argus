import { test, expect } from "@playwright/test";
import { installConsoleGuard } from "./utils/console-guard";

test.describe("Investigation Theater: REAL-INC-003", () => {
  test("loads with the Investigation view visible, Evidence Graph tab visible, and switching surfaces works", async ({ page }) => {
    const guard = installConsoleGuard(page);
    await page.goto("/incidents/REAL-INC-003");

    await expect(page.locator("h1")).toHaveCount(1);

    const tablist = page.getByRole("tablist", { name: "Investigation surface" });
    await expect(tablist).toBeVisible();

    const investigationTab = page.getByRole("tab", { name: "Investigation" });
    const evidenceGraphTab = page.getByRole("tab", { name: "Evidence Graph" });
    await expect(investigationTab).toBeVisible();
    await expect(evidenceGraphTab).toBeVisible();
    await expect(investigationTab).toHaveAttribute("aria-selected", "true");

    await evidenceGraphTab.click();
    await expect(evidenceGraphTab).toHaveAttribute("aria-selected", "true");
    await expect(investigationTab).toHaveAttribute("aria-selected", "false");
    await expect(page.locator("#theater-tabpanel-evidence_graph")).toBeVisible();

    await investigationTab.click();
    await expect(investigationTab).toHaveAttribute("aria-selected", "true");
    await expect(page.locator("#theater-tabpanel-investigation")).toBeVisible();

    guard.assertClean();
  });
});
