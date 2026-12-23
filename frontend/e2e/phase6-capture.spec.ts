import { test, expect, type Page } from "@playwright/test";
import { mkdirSync } from "node:fs";
import { join } from "node:path";

/**
 * Phase 6 screenshot capture harness for the WebGL/spatial homepage proof.
 *
 * Phase 6 is an experiment, and every experiment needs a control. This
 * harness captures CONTROL A: the shipping Phase 4 DOM/SVG homepage, chapter
 * by chapter, at the three reference viewports plus reduced motion. It is
 * documentation and QA only and is never part of the release gate; it
 * asserts nothing about application truth beyond "this chapter composed at
 * this viewport without horizontal overflow".
 *
 * There is deliberately no Variant B capture: the Phase 6 package gate
 * rejected the WebGL prototype before implementation (see
 * `docs/frontend-revamp/PHASE_6_WEBGL_PROOF.md`), so Control A is the only
 * homepage that exists. If a future phase revisits the experiment, the
 * variant captures belong beside these under the same names.
 */

const OUT = join(process.cwd(), "..", "docs", "frontend-revamp", "phase6-screenshots");
mkdirSync(OUT, { recursive: true });

/** The eight Phase 4 chapter anchors, in narrative order. */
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
  expect(o.scrollWidth, `${label}: overflow ${o.scrollWidth} exceeds ${o.clientWidth}`).toBeLessThanOrEqual(
    o.clientWidth + 2,
  );
}

/** Scroll a chapter to the reading position the narrative stage itself uses
 * as its anchor (header at the upper third), then let the field's opacity
 * transforms settle. The field is CSS-variable driven, so this is a paint
 * settle, not an animation wait. */
async function toChapter(page: Page, id: string) {
  await page.evaluate((chapterId) => {
    const el = document.getElementById(chapterId);
    if (!el) throw new Error(`missing chapter anchor #${chapterId}`);
    const top = el.getBoundingClientRect().top + window.scrollY;
    window.scrollTo({ top: top - window.innerHeight * 0.3, behavior: "instant" as ScrollBehavior });
  }, id);
  await page.waitForTimeout(450);
}

async function openHomepage(page: Page) {
  await page.goto("/walkthrough");
  await expect(page.locator("h1")).toHaveCount(1);
  await page.waitForLoadState("networkidle").catch(() => {});
  // Late fonts and the lazily-imported chapter chunks both move anchors; the
  // stage re-measures at 600ms, so capture after that has landed.
  await page.waitForTimeout(900);
}

test.describe("Phase 6 Control A (Phase 4 DOM/SVG homepage)", () => {
  test("desktop 1440: hero and all eight chapters", async ({ page }) => {
    await page.setViewportSize({ width: 1440, height: 900 });
    await openHomepage(page);
    await assertNoOverflow(page, "control-a 1440 hero");
    await page.screenshot({ path: join(OUT, "control-a-1440-00-hero.png") });

    for (const [index, id] of CHAPTERS.entries()) {
      await toChapter(page, id);
      await assertNoOverflow(page, `control-a 1440 ${id}`);
      await page.screenshot({
        path: join(OUT, `control-a-1440-${String(index + 1).padStart(2, "0")}-${id}.png`),
      });
    }
  });

  test("tablet 820: hero, proof, authority, record", async ({ page }) => {
    await page.setViewportSize({ width: 820, height: 1180 });
    await openHomepage(page);
    await assertNoOverflow(page, "control-a 820 hero");
    await page.screenshot({ path: join(OUT, "control-a-820-00-hero.png") });

    for (const id of ["proof", "authority", "record"]) {
      await toChapter(page, id);
      await assertNoOverflow(page, `control-a 820 ${id}`);
      await page.screenshot({ path: join(OUT, `control-a-820-${id}.png`) });
    }
  });

  test("mobile 390: hero, proof, authority, record", async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await openHomepage(page);
    await assertNoOverflow(page, "control-a 390 hero");
    await page.screenshot({ path: join(OUT, "control-a-390-00-hero.png") });

    for (const id of ["proof", "authority", "record"]) {
      await toChapter(page, id);
      await assertNoOverflow(page, `control-a 390 ${id}`);
      await page.screenshot({ path: join(OUT, `control-a-390-${id}.png`) });
    }
  });
});

test.describe("Phase 6 Control A under reduced motion", () => {
  test("desktop 1440: the field renders complete, not sequenced", async ({ page }) => {
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.emulateMedia({ reducedMotion: "reduce" });
    await openHomepage(page);
    await assertNoOverflow(page, "control-a reduced-motion hero");
    await page.screenshot({ path: join(OUT, "control-a-1440-reduced-motion-hero.png") });

    for (const id of ["proof", "record"]) {
      await toChapter(page, id);
      await page.screenshot({ path: join(OUT, `control-a-1440-reduced-motion-${id}.png`) });
    }
  });
});
