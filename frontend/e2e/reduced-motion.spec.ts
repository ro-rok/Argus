import { test, expect } from "@playwright/test";

/**
 * M10.6 Phase F/J: reduced motion must remove the transition, never the
 * information. Covers the Evidence Graph (the most motion-dependent
 * surface: claim/evidence connector lines) and Lab tab navigation.
 */
test.describe("Reduced motion", () => {
  test.beforeEach(async ({ page }) => {
    await page.emulateMedia({ reducedMotion: "reduce" });
  });

  test("Evidence Graph (REAL-INC-005): claim selection, cited evidence, and the connector line all remain visible and understandable", async ({ page }) => {
    await page.goto("/incidents/REAL-INC-005?view=evidence-graph&claim=failure_mechanism");

    const claimButton = page.getByRole("button", { name: /failure mechanism/i }).first();
    await expect(claimButton).toHaveAttribute("aria-pressed", "true");

    const structuralSection = page.locator('section[aria-label^="Structural grounding"]');
    await expect(structuralSection.getByText("Structurally grounded")).toBeVisible();

    const semanticSection = page.locator('section[aria-label^="Semantic grounding"]');
    await expect(semanticSection.getByText("Unsupported")).toBeVisible();

    // The connector line is present immediately, not deferred behind an
    // animation that reduced motion would otherwise skip past.
    const line = page.locator("svg line").first();
    await expect(line).toBeVisible();
  });

  test("Lab navigation: switching tabs remains fully functional", async ({ page }) => {
    await page.goto("/lab?tab=grounding");
    const modelsTab = page.getByRole("tab", { name: "Models", exact: true });
    await modelsTab.click();
    await expect(modelsTab).toHaveAttribute("aria-selected", "true");
    await expect(page).toHaveURL(/\?tab=models$/);
  });
});
