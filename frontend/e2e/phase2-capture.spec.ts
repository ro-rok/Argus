import { test, expect, type Page } from "@playwright/test";
import { mkdirSync } from "node:fs";
import { join } from "node:path";

/**
 * Phase 2 screenshot capture harness for the Investigation Theater Causal
 * Cartography workspace. Not part of the release gate; run it explicitly
 * against the desktop project. Each test drives its own viewport so a
 * single project produces the full 1440 / 820 / 390 matrix. Scrubbing
 * shrinks the as of prefix, so steps are always clicked in strictly
 * decreasing order after starting at the tip. Every capture first asserts
 * no horizontal document overflow.
 */

const OUT = join(process.cwd(), "..", "docs", "frontend-revamp", "phase2-screenshots");
mkdirSync(OUT, { recursive: true });

async function assertNoOverflow(page: Page, label: string) {
  const o = await page.evaluate(() => ({
    scrollWidth: document.documentElement.scrollWidth,
    clientWidth: document.documentElement.clientWidth,
  }));
  expect(o.scrollWidth, `${label}: overflow ${o.scrollWidth} > ${o.clientWidth}`).toBeLessThanOrEqual(o.clientWidth + 2);
}

async function shot(page: Page, name: string) {
  await assertNoOverflow(page, name);
  await page.screenshot({ path: join(OUT, `${name}.png`), fullPage: true });
}

async function setMode(page: Page, mode: "story" | "engineering") {
  const sw = page.getByRole("switch").first();
  if ((await sw.count()) === 0) return;
  if (((await sw.getAttribute("aria-checked")) === "true") !== (mode === "engineering")) {
    await sw.click();
    await page.waitForTimeout(150);
  }
}

function fieldMarks(page: Page) {
  return page.getByRole("group", { name: /Causal field/ }).getByRole("button");
}

async function clickStep(page: Page, index: number) {
  await page.getByRole("list", { name: "Investigation timeline" }).getByRole("listitem").nth(index).click();
  await page.waitForTimeout(140);
}

async function selectFieldMark(page: Page, nth: number, name: string) {
  const m = fieldMarks(page);
  const total = await m.count();
  if (total === 0) return;
  await m.nth(Math.min(nth, total - 1)).click();
  await page.waitForTimeout(180);
  await shot(page, name);
}

test("desktop 1440 — REAL-INC-003", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/incidents/REAL-INC-003");
  const items = page.getByRole("list", { name: "Investigation timeline" }).getByRole("listitem");
  await expect(items.first()).toBeVisible();
  const count = await items.count();

  await shot(page, "desktop-real-inc-003-tip-terminal");
  await setMode(page, "engineering");
  await shot(page, "desktop-real-inc-003-engineering");
  await setMode(page, "story");
  await shot(page, "desktop-real-inc-003-story");

  await selectFieldMark(page, 4, "desktop-real-inc-003-record-selected");

  await clickStep(page, count - 4);
  await shot(page, "desktop-real-inc-003-approval");

  await clickStep(page, Math.floor(count * 0.7));
  await shot(page, "desktop-real-inc-003-hypothesis");

  await clickStep(page, Math.floor(count * 0.5));
  await shot(page, "desktop-real-inc-003-evidence-rich");

  await clickStep(page, Math.floor(count * 0.3));
  await shot(page, "desktop-real-inc-003-mid-investigation");

  await clickStep(page, 2);
  await shot(page, "desktop-real-inc-003-initial");
});

test("desktop 1440 — REAL-INC-005 evidence graph", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/incidents/REAL-INC-005?view=evidence-graph&claim=failure_mechanism");
  await expect(page.getByRole("button", { name: /failure mechanism/i }).first()).toBeVisible();
  await shot(page, "desktop-real-inc-005-evidence-graph-claim");
});

test("tablet 820 — REAL-INC-003", async ({ page }) => {
  await page.setViewportSize({ width: 820, height: 1180 });
  await page.goto("/incidents/REAL-INC-003");
  const items = page.getByRole("list", { name: "Investigation timeline" }).getByRole("listitem");
  await expect(items.first()).toBeVisible();
  const count = await items.count();

  await shot(page, "tablet-real-inc-003-active");
  await selectFieldMark(page, 4, "tablet-real-inc-003-inspector");

  await clickStep(page, count - 4);
  await shot(page, "tablet-real-inc-003-approval");
});

test("mobile 390 — REAL-INC-003", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/incidents/REAL-INC-003");
  const items = page.getByRole("list", { name: "Investigation timeline" }).getByRole("listitem");
  await expect(items.first()).toBeVisible();
  const count = await items.count();

  await shot(page, "mobile-real-inc-003-tip");
  await selectFieldMark(page, 3, "mobile-real-inc-003-record-selected");

  await clickStep(page, count - 4);
  await shot(page, "mobile-real-inc-003-approval");

  await clickStep(page, Math.floor(count * 0.5));
  await shot(page, "mobile-real-inc-003-evidence-rich");

  await clickStep(page, 2);
  await shot(page, "mobile-real-inc-003-initial");
});
