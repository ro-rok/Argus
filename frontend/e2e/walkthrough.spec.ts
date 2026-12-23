import { test, expect } from "@playwright/test";
import { installConsoleGuard } from "./utils/console-guard";

test.describe("Walkthrough", () => {
  test("loads with exactly one h1, the hero, REAL-INC-003 narrative, and the grounding centerpiece, with no console errors", async ({ page }) => {
    const guard = installConsoleGuard(page);

    await page.goto("/walkthrough");

    await expect(page).toHaveTitle(/ARGUS/i);

    const h1s = page.locator("h1");
    await expect(h1s).toHaveCount(1);

    // Hero visible.
    await expect(page.getByText(/AI incident investigation, made inspectable/i).first()).toBeVisible();

    // REAL-INC-003 narrative renders in the hero: the real link out to the
    // full investigation, not a placeholder.
    await expect(page.getByRole("button", { name: /View full investigation/i })).toHaveAttribute(
      "href",
      "/incidents/REAL-INC-003",
    );

    // Grounding centerpiece (REAL-INC-005 case study) visible below the
    // fold. Its structural/semantic verdicts are revealed by explicit,
    // user-paced clicks (never a forced auto-play), so the flow is driven
    // through the same "Show cited evidence" -> "Run structural check (V2)"
    // -> "Run semantic check (V3)" sequence a real visitor would use.
    const claimLabel = page.getByText("Claim", { exact: true }).first();
    await claimLabel.scrollIntoViewIfNeeded();
    await expect(claimLabel).toBeVisible();

    await page.getByRole("button", { name: "Show cited evidence" }).click();
    await expect(page.getByText("Cited evidence")).toBeVisible();

    await page.getByRole("button", { name: "Run structural check (V2)" }).click();
    await expect(page.getByText("Structural grounding (V2)")).toBeVisible();

    await page.getByRole("button", { name: "Run semantic check (V3)" }).click();
    await expect(page.getByText("Semantic grounding (V3)")).toBeVisible();

    guard.assertClean();
  });
});
