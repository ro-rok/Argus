import { test, expect } from "@playwright/test";
import { installConsoleGuard } from "./utils/console-guard";

const OVERVIEW_ENTRIES: Array<{ question: string; tab: string; label: string }> = [
  { question: "When is a citation actually evidence?", tab: "grounding", label: "Grounding" },
  { question: "Same evidence. Different behavior.", tab: "models", label: "Models" },
  { question: "Why hybrid retrieval survived evaluation.", tab: "retrieval", label: "Retrieval" },
  { question: "How ARGUS measures correctness.", tab: "evaluation", label: "Evaluation" },
  { question: "When plausible context becomes the wrong answer.", tab: "failure-analysis", label: "Failure Analysis" },
];

test.describe("Lab overview", () => {
  test("loads the editorial overview with five entries, no console errors", async ({ page }) => {
    const guard = installConsoleGuard(page);
    await page.goto("/lab");

    await expect(page.locator("h1")).toHaveCount(1);
    for (const entry of OVERVIEW_ENTRIES) {
      await expect(page.getByRole("link", { name: new RegExp(entry.question.replace(/[.]/g, "\\.")) })).toBeVisible();
    }
    guard.assertClean();
  });

  for (const entry of OVERVIEW_ENTRIES) {
    test(`the "${entry.label}" entry opens the ${entry.tab} technical tab`, async ({ page }) => {
      await page.goto("/lab");
      await page.getByRole("link", { name: new RegExp(entry.question.replace(/[.]/g, "\\.")) }).click();
      await expect(page).toHaveURL(new RegExp(`\\?tab=${entry.tab}$`));
      const tab = page.getByRole("tab", { name: entry.label, exact: true });
      await expect(tab).toHaveAttribute("aria-selected", "true");
    });
  }
});

test.describe("Lab technical tabs: openable through URL state", () => {
  const tabs = ["grounding", "models", "retrieval", "evaluation", "failure-analysis"] as const;

  for (const tab of tabs) {
    test(`?tab=${tab} opens directly with no console errors`, async ({ page }) => {
      const guard = installConsoleGuard(page);
      await page.goto(`/lab?tab=${tab}`);

      await expect(page.getByRole("tablist", { name: /argus lab sections/i })).toBeVisible();
      const activeTab = page.getByRole("tab", { selected: true });
      const panelId = await page.getByRole("tabpanel").getAttribute("id");
      expect(panelId).not.toBeNull();
      await expect(activeTab).toHaveAttribute("aria-controls", panelId as string);
      guard.assertClean();
    });
  }
});
