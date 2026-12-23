import { test, expect, type Page } from "@playwright/test";
import { mkdirSync } from "node:fs";
import { join } from "node:path";

/**
 * Phase 4 screenshot capture harness for the homepage narrative.
 *
 * Documentation and QA only, never part of the release gate. It asserts
 * nothing about application truth beyond "this composition rendered without
 * horizontal overflow". Each test drives its own viewport so one project
 * produces the full 1440 / 820 / 390 matrix.
 */

const OUT = join(process.cwd(), "..", "docs", "frontend-revamp", "phase4-screenshots");
mkdirSync(OUT, { recursive: true });

const CHAPTERS = [
  "disturbance",
  "observation",
  "investigation",
  "claim",
  "proof",
  "authority",
  "recovery",
  "record",
] as const;

async function assertNoOverflow(page: Page, label: string) {
  const o = await page.evaluate(() => ({
    scrollWidth: document.documentElement.scrollWidth,
    clientWidth: document.documentElement.clientWidth,
  }));
  expect(o.scrollWidth, `${label}: overflow ${o.scrollWidth} > ${o.clientWidth}`).toBeLessThanOrEqual(
    o.clientWidth + 2,
  );
}

/** Viewport-sized capture: the sticky field composition only makes sense in
 * a single frame, so chapter captures are never fullPage. */
async function frame(page: Page, name: string) {
  await assertNoOverflow(page, name);
  await page.screenshot({ path: join(OUT, `${name}.png`) });
}

async function fullPage(page: Page, name: string) {
  await assertNoOverflow(page, name);
  await page.screenshot({ path: join(OUT, `${name}.png`), fullPage: true });
}

async function gotoHome(page: Page) {
  await page.goto("/walkthrough");
  await expect(page.locator("h1")).toHaveCount(1);
  // Let the hero's bounded autoplay land and the chapter anchors settle.
  await page.waitForTimeout(1200);
}

/** Scroll so the chapter's own heading sits near the top of the frame, which
 * is where the narrative reads from. */
async function toChapter(page: Page, id: string) {
  await page.evaluate((chapterId) => {
    const element = document.getElementById(chapterId);
    if (!element) return;
    // `offsetTop` is relative to the nearest positioned ancestor (the
    // homepage container), not the document, so it lands a whole hero short.
    const top = element.getBoundingClientRect().top + window.scrollY;
    window.scrollTo({ top: top - 88, behavior: "auto" });
  }, id);
  await page.waitForTimeout(420);
}

test("desktop 1440 - hero and every chapter", async ({ page }) => {
  test.setTimeout(180_000);
  await page.setViewportSize({ width: 1440, height: 900 });
  await gotoHome(page);

  await frame(page, "desktop-1440-01-hero");

  for (const [index, id] of CHAPTERS.entries()) {
    await toChapter(page, id);
    await frame(page, `desktop-1440-${String(index + 2).padStart(2, "0")}-chapter-${id}`);
  }
});

test("desktop 1440 - proof ledger stepped through, authority, final CTA", async ({ page }) => {
  test.setTimeout(180_000);
  await page.setViewportSize({ width: 1440, height: 900 });
  await gotoHome(page);

  await toChapter(page, "proof");
  await page.getByRole("button", { name: "Show cited evidence" }).click();
  await page.getByRole("button", { name: "Run structural check (V2)" }).click();
  await page.getByRole("button", { name: "Run semantic check (V3)" }).click();
  await page.waitForTimeout(320);
  await frame(page, "desktop-1440-proof-ledger-complete-citation-is-not-proof");

  await toChapter(page, "authority");
  await frame(page, "desktop-1440-authority-boundary");

  await page.evaluate(() => window.scrollTo({ top: document.body.scrollHeight, behavior: "auto" }));
  await page.waitForTimeout(420);
  await frame(page, "desktop-1440-final-cta");
});

test("desktop 1440 - engineering mode and reduced motion", async ({ page }) => {
  test.setTimeout(180_000);
  await page.setViewportSize({ width: 1440, height: 900 });

  await gotoHome(page);
  const modeSwitch = page.getByRole("switch").first();
  if ((await modeSwitch.count()) > 0) {
    await modeSwitch.click();
    await page.waitForTimeout(260);
    await toChapter(page, "claim");
    await frame(page, "desktop-1440-chapter-claim-engineering-mode");
    await modeSwitch.click();
  }

  await page.emulateMedia({ reducedMotion: "reduce" });
  await gotoHome(page);
  await frame(page, "desktop-1440-reduced-motion-hero");
  await toChapter(page, "proof");
  await frame(page, "desktop-1440-reduced-motion-chapter-proof");
  await fullPage(page, "desktop-1440-reduced-motion-full-page");
});

test("tablet 820 - hero, investigation, proof, authority, CTA", async ({ page }) => {
  test.setTimeout(180_000);
  await page.setViewportSize({ width: 820, height: 1180 });
  await gotoHome(page);

  await frame(page, "tablet-820-01-hero");

  for (const id of ["investigation", "proof", "authority", "recovery"] as const) {
    await toChapter(page, id);
    await frame(page, `tablet-820-chapter-${id}`);
  }

  await page.evaluate(() => window.scrollTo({ top: document.body.scrollHeight, behavior: "auto" }));
  await page.waitForTimeout(420);
  await frame(page, "tablet-820-final-cta");
});

test("mobile 390x844 - hero, midpoint, proof, authority, CTA", async ({ page }) => {
  test.setTimeout(180_000);
  await page.setViewportSize({ width: 390, height: 844 });
  await gotoHome(page);

  await frame(page, "mobile-390-01-hero");

  for (const id of ["observation", "investigation", "proof", "authority", "recovery", "record"] as const) {
    await toChapter(page, id);
    await frame(page, `mobile-390-chapter-${id}`);
  }

  await page.evaluate(() => window.scrollTo({ top: document.body.scrollHeight, behavior: "auto" }));
  await page.waitForTimeout(420);
  await frame(page, "mobile-390-final-cta");
});
