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

  test("Walkthrough: the whole composition renders settled, with no entrance machinery attached at all", async ({
    page,
  }) => {
    await page.goto("/walkthrough");

    // Phase 8 gates every entrance rule behind
    // `prefers reduced motion: no preference`, so a reduced motion reader is
    // never served a rule that could hide content, not even for one frame
    // before hydration. The settled composition is the default and motion is
    // the layer added on top of it, rather than the other way round.
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await expect(page.getByText(/where a human still has to decide/i)).toBeVisible();

    const hidden = await page.evaluate(() => {
      const selectors = [".argus-rise", ".argus-fade", ".argus-lift", ".argus-mark", ".argus-rule-x"];
      const problems: string[] = [];
      for (const selector of selectors) {
        for (const element of Array.from(document.querySelectorAll(selector))) {
          const style = getComputedStyle(element);
          if (style.animationName !== "none") problems.push(`${selector} runs ${style.animationName}`);
          if (Number(style.opacity) < 0.99) problems.push(`${selector} at opacity ${style.opacity}`);
        }
      }
      return problems;
    });
    expect(hidden).toEqual([]);
  });

  test("Walkthrough: the ambient field drift is not attached under reduced motion", async ({ page }) => {
    await page.goto("/walkthrough");
    const drifting = await page.evaluate(() =>
      Array.from(document.querySelectorAll(".argus-field-drift")).map(
        (element) => getComputedStyle(element).animationName,
      ),
    );
    for (const name of drifting) {
      expect(name).toBe("none");
    }
  });

  test("Walkthrough: the grounding case study reaches its real semantic verdict with no motion at all", async ({
    page,
  }) => {
    await page.goto("/walkthrough");

    const claimLabel = page.getByText("Claim", { exact: true }).first();
    await claimLabel.scrollIntoViewIfNeeded();
    await page.getByRole("button", { name: "Show cited evidence" }).click();
    await page.getByRole("button", { name: "Run structural check (V2)" }).click();
    await page.getByRole("button", { name: "Run semantic check (V3)" }).click();

    // The verdict itself, in words, exactly as the accepted artifacts record
    // it. Nothing about it was deferred behind a ring that never drew.
    await expect(page.getByText("Semantic grounding (V3)")).toBeVisible();
    await expect(page.getByText("Unsupported", { exact: true }).first()).toBeVisible();
  });

  test("Lab navigation: switching tabs remains fully functional", async ({ page }) => {
    await page.goto("/lab?tab=grounding");
    const modelsTab = page.getByRole("tab", { name: "Models", exact: true });
    await modelsTab.click();
    await expect(modelsTab).toHaveAttribute("aria-selected", "true");
    await expect(page).toHaveURL(/\?tab=models$/);
  });
});
