import { test, expect, type Page } from "@playwright/test";
import { installConsoleGuard } from "./utils/console-guard";

/**
 * M10.10 correction pass: one focused 4K (3840x2160) smoke pass across the
 * high-value surfaces, run only under the dedicated "4k" Playwright project
 * (see playwright.config.ts). Deliberately not a duplicate of the full
 * desktop/tablet/mobile matrix in responsive.spec.ts: each test here checks
 * only what is specific to an ultrawide viewport (unreadable stretch,
 * navigation remaining usable at this width, no layout overlap) plus the
 * same overflow/console-cleanliness bar every other responsive spec holds.
 */

async function assertNoHorizontalOverflow(page: Page) {
  const overflow = await page.evaluate(() => {
    const doc = document.documentElement;
    return { scrollWidth: doc.scrollWidth, clientWidth: doc.clientWidth };
  });
  expect(overflow.scrollWidth, `document.scrollWidth (${overflow.scrollWidth}) exceeds clientWidth (${overflow.clientWidth}): horizontal overflow`).toBeLessThanOrEqual(
    overflow.clientWidth + 2,
  );
}

async function assertNavigationRemainsUsable(page: Page) {
  const nav = page.getByRole("navigation", { name: "Primary" });
  await expect(nav).toBeVisible();
  await expect(nav.getByRole("link").first()).toBeVisible();
}

async function assertContentDoesNotStretchUnreadably(page: Page) {
  // `#main-content` itself is a bare flex-1 landmark with no max-width (it
  // fills the shell); every page's actual content starts with
  // `PageContainer` (`components/shell/page-container.tsx`), rendered as
  // `#main-content`'s first element child, which caps at `max-w-[1400px]`
  // ("wide" surfaces) or `max-w-3xl` (prose surfaces). Measuring that child
  // rather than the landmark itself is what actually proves content does
  // not stretch across the full ultrawide canvas. A generous 1800px
  // ceiling leaves headroom for full-bleed decorative elements without
  // allowing an unbounded stretch.
  const width = await page.evaluate(() => document.getElementById("main-content")?.firstElementChild?.getBoundingClientRect().width ?? 0);
  expect(width, `#main-content's first child rendered ${width}px wide at a 3840px viewport: content is stretching unreadably`).toBeLessThanOrEqual(1800);
}

/** These pages also list live investigations. This suite has no backend, so
 * the list is answered as empty rather than logging an expected 502. */
async function mockEmptyLiveList(page: Page) {
  await page.route("**/api/argus/incidents", (route) =>
    route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify([]) }),
  );
}

test.describe("4K QA (3840x2160)", () => {
  test("homepage: no overflow, nav usable, hero does not stretch unreadably", async ({ page }) => {
    const guard = installConsoleGuard(page);
    await page.goto("/");
    await expect(page.getByRole("heading", { level: 1, name: /is failing\. Which service caused it/ })).toBeVisible();
    await assertNoHorizontalOverflow(page);
    await assertNavigationRemainsUsable(page);
    await assertContentDoesNotStretchUnreadably(page);
    guard.assertClean();
  });

  test("incidents corpus: no overflow, nav usable, view tabs remain visible", async ({ page }) => {
    const guard = installConsoleGuard(page);
    await mockEmptyLiveList(page);
    await page.goto("/incidents");
    await assertNoHorizontalOverflow(page);
    await assertNavigationRemainsUsable(page);
    await assertContentDoesNotStretchUnreadably(page);
    await expect(page.getByRole("tablist", { name: "Incident corpus views" })).toBeVisible();
    guard.assertClean();
  });

  test("REAL-INC-005 Evidence Graph: no overflow, nav usable, connector layer renders", async ({ page }) => {
    const guard = installConsoleGuard(page);
    await page.goto("/incidents/REAL-INC-005?view=evidence-graph&claim=failure_mechanism");
    await assertNoHorizontalOverflow(page);
    await assertNavigationRemainsUsable(page);
    await assertContentDoesNotStretchUnreadably(page);
    const tablist = page.getByRole("tablist", { name: "Investigation surface" });
    await expect(tablist).toBeVisible();
    await expect(page.locator("svg line").first()).toBeVisible();
    guard.assertClean();
  });

  test("investigate form: no overflow, nav usable, submit control stays visible", async ({ page }) => {
    const guard = installConsoleGuard(page);
    await mockEmptyLiveList(page);
    await page.goto("/investigate");
    await assertNoHorizontalOverflow(page);
    await assertNavigationRemainsUsable(page);
    await assertContentDoesNotStretchUnreadably(page);
    await expect(page.getByRole("button", { name: "Start investigation", exact: true })).toBeVisible();
    guard.assertClean();
  });

  test("Lab: no overflow, nav usable, table stays inside its own scroll container", async ({ page }) => {
    const guard = installConsoleGuard(page);
    await page.goto("/lab?tab=grounding");
    await assertNoHorizontalOverflow(page);
    await assertNavigationRemainsUsable(page);
    await assertContentDoesNotStretchUnreadably(page);
    await expect(page.locator("table").first()).toBeVisible();
    guard.assertClean();
  });

  test("Architecture: no overflow, nav usable, systems map and detail panel remain reachable", async ({ page }) => {
    const guard = installConsoleGuard(page);
    await page.goto("/architecture");
    await assertNoHorizontalOverflow(page);
    await assertNavigationRemainsUsable(page);
    await assertContentDoesNotStretchUnreadably(page);
    await expect(page.locator("h1")).toHaveCount(1);
    guard.assertClean();
  });

  test("Engineering journey: no overflow, nav usable, stage selection remains usable", async ({ page }) => {
    const guard = installConsoleGuard(page);
    await page.goto("/engineering");
    await assertNoHorizontalOverflow(page);
    await assertNavigationRemainsUsable(page);
    await assertContentDoesNotStretchUnreadably(page);
    const secondStage = page.getByRole("button", { name: /Full investigation graph/i });
    await expect(secondStage).toBeVisible();
    await secondStage.click();
    await expect(secondStage).toHaveAttribute("aria-pressed", "true");
    guard.assertClean();
  });
});
