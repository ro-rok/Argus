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

test.describe("Investigation Theater historical replay integrity", () => {
  test("scrubbing a completed showcase replay withholds its terminal outcome until returning to the tip", async ({ page }) => {
    const guard = installConsoleGuard(page);
    await page.goto("/incidents/REAL-INC-001");

    const timeline = page.getByRole("list", { name: "Investigation timeline" });
    await expect(timeline.getByRole("listitem")).toHaveCount(19);
    await expect(page.locator("header").getByText("Completed", { exact: true })).toBeVisible();

    await timeline.getByRole("listitem").first().click();
    await expect(page.locator("header").getByText("Historical investigation state")).toBeVisible();
    await expect(page.locator("header").getByText("Starting", { exact: true })).toBeVisible();
    await expect(page.getByText(/Terminal outcome, evaluation, and forensic conclusions are only recorded/i)).toBeVisible();

    await page.getByRole("button", { name: "Jump to latest" }).click();
    await expect(page.locator("header").getByText("Completed", { exact: true })).toBeVisible();
    await expect(page.getByText(/Terminal outcome, evaluation, and forensic conclusions are only recorded/i)).toHaveCount(0);

    guard.assertClean();
  });

  test("the showcase Evidence Graph does not expose a future causal claim before its replay event", async ({ page }) => {
    const guard = installConsoleGuard(page);
    await page.goto("/incidents/REAL-INC-005");

    const timeline = page.getByRole("list", { name: "Investigation timeline" });
    await expect(timeline.getByRole("listitem")).toHaveCount(22);
    await timeline.getByRole("listitem").nth(14).click();
    await page.getByRole("tab", { name: "Evidence Graph" }).click();
    await expect(page.getByText(/No claim-level causal hypothesis was recorded for REAL-INC-005/i)).toBeVisible();

    await page.getByRole("tab", { name: "Investigation" }).click();
    await page.getByRole("button", { name: "Jump to latest" }).click();
    await page.getByRole("tab", { name: "Evidence Graph" }).click();
    await expect(page.getByRole("button", { name: /failure mechanism/i })).toBeVisible();

    guard.assertClean();
  });
});
