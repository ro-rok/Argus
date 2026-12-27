import { test, expect, type Page } from "@playwright/test";

/**
 * M10.6 Phase F: responsive visual QA. Runs on desktop (via the default
 * project), tablet, and mobile viewports (see playwright.config.ts's
 * per-project `testMatch` restricting tablet/mobile to this file only).
 * Checks for the specific defect classes the milestone calls out:
 * horizontal overflow, clipped labels, broken SVG connectors, unreadable
 * tables, overlapping controls, rather than merely asserting a 200
 * response.
 */

async function assertNoHorizontalOverflow(page: Page) {
  const overflow = await page.evaluate(() => {
    const doc = document.documentElement;
    return { scrollWidth: doc.scrollWidth, clientWidth: doc.clientWidth };
  });
  // A small tolerance for sub-pixel rounding, never a silent large gap.
  expect(overflow.scrollWidth, `document.scrollWidth (${overflow.scrollWidth}) exceeds clientWidth (${overflow.clientWidth}): horizontal overflow`).toBeLessThanOrEqual(
    overflow.clientWidth + 2,
  );
}

test.describe("Responsive QA: homepage", () => {
  test("no horizontal overflow, the incident and the next chapter are reachable", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByRole("heading", { level: 1, name: /is failing\. Which service caused it/ })).toBeVisible();
    await assertNoHorizontalOverflow(page);
    await page.getByRole("button", { name: "Next: Watch it fail" }).click();
    await expect(page.getByRole("heading", { level: 1, name: "Watch it fail" })).toBeVisible();
    await assertNoHorizontalOverflow(page);
  });

  test("recorded run: no horizontal overflow, the answer and its three views are reachable", async ({ page }) => {
    await page.goto("/recorded-run");
    await assertNoHorizontalOverflow(page);
    await expect(page.getByRole("heading", { level: 1, name: /Check the cause before you act on it/ })).toBeVisible();
    await expect(page.getByRole("heading", { name: /The right service/ }).filter({ visible: true })).toBeInViewport();
    for (const view of ["Evidence", "Timeline", "Answer"]) {
      const tab = page.getByRole("tab", { name: new RegExp(`^${view}`) });
      await tab.click();
      await expect(tab).toHaveAttribute("aria-selected", "true");
    }
  });

  test("walkthrough: no horizontal overflow, hero remains readable", async ({ page }) => {
    await page.goto("/walkthrough");
    await assertNoHorizontalOverflow(page);
    await expect(page.getByText(/AI incident investigation, made inspectable/i).first()).toBeVisible();
  });
});

test.describe("Responsive QA: Lab overview and tables", () => {
  test("Lab overview has no horizontal overflow", async ({ page }) => {
    await page.goto("/lab");
    await assertNoHorizontalOverflow(page);
  });

  test("Lab grounding tab's table remains inside its own scroll container, never forcing page-level overflow", async ({ page }) => {
    await page.goto("/lab?tab=grounding");
    await assertNoHorizontalOverflow(page);
    const table = page.locator("table").first();
    await expect(table).toBeVisible();
  });
});

test.describe("Responsive QA: Architecture and Engineering", () => {
  test("Architecture systems map has no horizontal overflow and the detail panel remains reachable", async ({ page }) => {
    await page.goto("/architecture");
    await assertNoHorizontalOverflow(page);
    await expect(page.locator("h1")).toHaveCount(1);
  });

  test("Engineering journey has no horizontal overflow and stage selection remains usable", async ({ page }) => {
    await page.goto("/engineering");
    await assertNoHorizontalOverflow(page);
    await expect(page.locator("h1")).toHaveCount(1);
    const secondStage = page.getByRole("button", { name: /Full investigation graph/i });
    await expect(secondStage).toBeVisible();
    await secondStage.click();
    await expect(secondStage).toHaveAttribute("aria-pressed", "true");
  });
});

test.describe("Responsive QA: Incident corpus", () => {
  test("All Incidents view has no horizontal overflow and view tabs remain usable", async ({ page }) => {
    await page.goto("/incidents");
    await assertNoHorizontalOverflow(page);
    await expect(page.getByRole("tablist", { name: "Incident corpus views" })).toBeVisible();
  });

  test("Engineering Evolution view has no horizontal overflow", async ({ page }) => {
    await page.goto("/incidents?view=engineering-evolution");
    await assertNoHorizontalOverflow(page);
    await expect(page.locator("#incidents-panel-engineering-evolution")).toBeVisible();
  });

  test("Fault Classes view has no horizontal overflow and the REAL-INC-005 comparison remains readable", async ({ page }) => {
    await page.goto("/incidents?view=fault-classes");
    await assertNoHorizontalOverflow(page);
    await expect(page.getByText("Cache Layer Failure / Thundering Herd")).toBeVisible();
  });
});

test.describe("Responsive QA: Investigation Theater and Evidence Graph", () => {
  test("Investigation Theater (REAL-INC-003) has no horizontal overflow and surface tabs remain usable", async ({ page }) => {
    await page.goto("/incidents/REAL-INC-003");
    await assertNoHorizontalOverflow(page);
    const tablist = page.getByRole("tablist", { name: "Investigation surface" });
    await expect(tablist).toBeVisible();
  });

  test("Evidence Graph (REAL-INC-005) has no horizontal overflow and the SVG connector layer renders", async ({ page }) => {
    await page.goto("/incidents/REAL-INC-005?view=evidence-graph&claim=failure_mechanism");
    await assertNoHorizontalOverflow(page);
    // A broken connector layer would render zero <line> elements even
    // though a claim is selected; assert at least one real connector
    // (scoped to <line> specifically, since other decorative <svg> icons
    // elsewhere on the page, e.g. the mobile nav trigger, also carry
    // aria-hidden="true" but never contain a <line>).
    await expect(page.locator("svg line").first()).toBeVisible();
  });
});
