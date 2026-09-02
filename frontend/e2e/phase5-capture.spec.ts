import { test, expect, type Page } from "@playwright/test";
import { mkdirSync } from "node:fs";
import { join } from "node:path";

/**
 * Phase 5 screenshot capture harness for the remaining product routes
 * (incidents corpus, Lab workbench, Architecture system map, Engineering
 * record, Investigate entry).
 *
 * Documentation and QA only, never part of the release gate. It asserts
 * nothing about application truth beyond "this composition rendered without
 * horizontal overflow at this viewport". Each test drives its own viewport
 * so one project produces the full 1440 / 820 / 390 matrix.
 */

const OUT = join(process.cwd(), "..", "docs", "frontend-revamp", "phase5-screenshots");
mkdirSync(OUT, { recursive: true });

async function assertNoOverflow(page: Page, label: string) {
  const o = await page.evaluate(() => ({
    scrollWidth: document.documentElement.scrollWidth,
    clientWidth: document.documentElement.clientWidth,
  }));
  expect(o.scrollWidth, `${label}: overflow ${o.scrollWidth} exceeds ${o.clientWidth}`).toBeLessThanOrEqual(
    o.clientWidth + 2,
  );
}

async function settle(page: Page) {
  // Wait for the showcase JSON fetches (incident corpus, Lab artifacts) to
  // resolve so a documentation capture shows real content, not a loading
  // state, then let any tab/panel transition finish. A mid-flight slide
  // transform is a transient, not a layout defect.
  await page.waitForLoadState("networkidle").catch(() => {});
  await page
    .waitForFunction(() => !/Loading .*(corpus|investigations|artifacts|comparison|view|sequence|package)/i.test(document.body.innerText), null, {
      timeout: 8000,
    })
    .catch(() => {});
  await page.waitForTimeout(700);
}

async function shot(page: Page, path: string, name: string) {
  await page.goto(path);
  await expect(page.locator("h1")).toHaveCount(1);
  await settle(page);
  await assertNoOverflow(page, name);
  await page.screenshot({ path: join(OUT, `${name}.png`), fullPage: true });
}

const DESKTOP_TARGETS: Array<[string, string]> = [
  ["/incidents", "incidents-all"],
  ["/incidents?view=engineering-evolution", "incidents-engineering-evolution"],
  ["/incidents?view=fault-classes", "incidents-fault-classes"],
  ["/lab", "lab-overview"],
  ["/lab?tab=grounding", "lab-grounding"],
  ["/lab?tab=models", "lab-models"],
  ["/lab?tab=retrieval", "lab-retrieval"],
  ["/lab?tab=evaluation", "lab-evaluation"],
  ["/lab?tab=failure-analysis", "lab-failure-analysis"],
  ["/architecture", "architecture"],
  ["/engineering", "engineering"],
  ["/investigate", "investigate"],
];

test("desktop 1440", async ({ page }) => {
  test.setTimeout(240_000);
  await page.setViewportSize({ width: 1440, height: 900 });
  for (const [path, name] of DESKTOP_TARGETS) {
    await shot(page, path, `desktop-1440-${name}`);
  }
});

/** Toggle the mode switch until the presentation scope is `engineering`,
 * regardless of what state it starts in (zustand persists it across
 * navigations, so a blind click can land back on `story`). */
async function ensureEngineeringMode(page: Page) {
  for (let i = 0; i < 3; i += 1) {
    const mode = await page.evaluate(
      () => document.querySelector("[data-presentation-mode]")?.getAttribute("data-presentation-mode"),
    );
    if (mode === "engineering") return;
    await page.getByRole("switch").first().click();
    await page.waitForTimeout(250);
  }
}

test("desktop 1440, engineering mode variants", async ({ page }) => {
  test.setTimeout(180_000);
  await page.setViewportSize({ width: 1440, height: 900 });

  await page.goto("/architecture");
  await expect(page.locator("h1")).toHaveCount(1);
  await settle(page);
  await page.getByRole("button", { name: /LangGraph investigation graph/i }).first().click();
  await ensureEngineeringMode(page);
  await page.waitForTimeout(400);
  await assertNoOverflow(page, "architecture engineering mode");
  await page.screenshot({ path: join(OUT, "desktop-1440-architecture-engineering-mode.png"), fullPage: true });

  await page.goto("/engineering");
  await expect(page.locator("h1")).toHaveCount(1);
  await settle(page);
  await page.getByRole("button", { name: /Real chaos testbed and real incidents/i }).click();
  await ensureEngineeringMode(page);
  await page.waitForTimeout(400);
  await assertNoOverflow(page, "engineering milestone open");
  await page.screenshot({ path: join(OUT, "desktop-1440-engineering-milestone-open.png"), fullPage: true });
});

test("desktop 1440, reduced motion", async ({ page }) => {
  test.setTimeout(180_000);
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.setViewportSize({ width: 1440, height: 900 });
  for (const [path, name] of [
    ["/architecture", "architecture"],
    ["/engineering", "engineering"],
    ["/incidents", "incidents-all"],
    ["/lab?tab=grounding", "lab-grounding"],
  ] as Array<[string, string]>) {
    await shot(page, path, `desktop-1440-reduced-motion-${name}`);
  }
});

const NARROW_TARGETS: Array<[string, string]> = [
  ["/incidents", "incidents-all"],
  ["/incidents?view=fault-classes", "incidents-fault-classes"],
  ["/lab", "lab-overview"],
  ["/lab?tab=models", "lab-models"],
  ["/lab?tab=grounding", "lab-grounding"],
  ["/architecture", "architecture"],
  ["/engineering", "engineering"],
  ["/investigate", "investigate"],
];

test("tablet 820", async ({ page }) => {
  test.setTimeout(240_000);
  await page.setViewportSize({ width: 820, height: 1180 });
  for (const [path, name] of NARROW_TARGETS) {
    await shot(page, path, `tablet-820-${name}`);
  }
});

test("mobile 390", async ({ page }) => {
  test.setTimeout(240_000);
  await page.setViewportSize({ width: 390, height: 844 });
  for (const [path, name] of NARROW_TARGETS) {
    await shot(page, path, `mobile-390-${name}`);
  }
});
