import { test, expect } from "@playwright/test";
import { installConsoleGuard } from "./utils/console-guard";

test.describe("Evidence Graph: REAL-INC-005", () => {
  test("?view=evidence-graph&claim=failure_mechanism selects the claim and shows zero-match evidence, V2 structural, V3 unsupported, and the judge reason", async ({ page }) => {
    const guard = installConsoleGuard(page);
    await page.goto("/incidents/REAL-INC-005?view=evidence-graph&claim=failure_mechanism");

    const claimButton = page.getByRole("button", { name: /failure mechanism/i }).first();
    await expect(claimButton).toHaveAttribute("aria-pressed", "true");

    // Zero-match evidence visible in the cited-evidence detail section.
    const citesSection = page.locator('section[aria-label^="Cited evidence"]');
    await expect(citesSection.getByText(/0\s*matches/)).toBeVisible();

    // V2 structural result visible.
    const structuralSection = page.locator('section[aria-label^="Structural grounding"]');
    await expect(structuralSection.getByText("Structurally grounded")).toBeVisible();

    // V3 unsupported visible, with the judge reason.
    const semanticSection = page.locator('section[aria-label^="Semantic grounding"]');
    await expect(semanticSection.getByText("Unsupported")).toBeVisible();
    await expect(semanticSection.getByText(/does not establish that a cache layer failure/i)).toBeVisible();

    guard.assertClean();
  });

  test("an invalid ?claim= deep link clears itself and renders the empty-state prompt instead of a misleading selection", async ({ page }) => {
    const guard = installConsoleGuard(page);
    await page.goto("/incidents/REAL-INC-005?view=evidence-graph&claim=not_a_real_claim");

    await expect(page.getByText(/Select a claim to inspect its evidence chain/i)).toBeVisible();

    // The stale, invalid claim param is stripped from the address bar.
    await expect(page).not.toHaveURL(/claim=not_a_real_claim/);
    await expect(page).toHaveURL(/view=evidence-graph/);

    guard.assertClean();
  });
});
