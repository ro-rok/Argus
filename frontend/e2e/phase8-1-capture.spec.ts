import { test, expect, type Page } from "@playwright/test";
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";

/**
 * Phase 8.1 visual capture harness. Documentation, not release verification.
 *
 * Run deliberately, never as part of the release gate:
 *
 *   npx playwright test with the capture config, naming this spec file
 *
 * Phase 8.1 is a static composition phase: its verdict is carried by the
 * settled 1440 hero frame, not by a video. So this harness leans on stills of
 * the settled state at every viewport, plus a short frame sequence of the
 * entrance so the one elevated gesture can be reviewed.
 *
 * The output directory is chosen by ARGUS_CAPTURE_DIR so the same spec can
 * record the Phase 8 baseline and the Phase 8.1 result into sibling folders
 * without either overwriting the other, and without ever touching an earlier
 * phase's archive.
 *
 * Note: no file in this directory may contain a repeated hyphen (see the scan
 * in tests/), which is why paths and prose here avoid one.
 */

const SUBDIR = process.env.ARGUS_CAPTURE_DIR ?? "after";
const ROOT = join(process.cwd(), "..", "docs", "frontend-revamp", "phase8-1-screenshots", SUBDIR);
const FRAMES = join(ROOT, "frames");

mkdirSync(ROOT, { recursive: true });
mkdirSync(FRAMES, { recursive: true });

async function assertComposed(page: Page) {
  await expect(page.locator("h1")).toHaveCount(1);
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  );
  expect(overflow).toBeLessThanOrEqual(2);
}

async function recordFrames(page: Page, name: string, durationMs: number, action: () => Promise<void>) {
  const client = await page.context().newCDPSession(page);
  const captured: { data: string; at: number }[] = [];
  const started = Date.now();

  client.on("Page.screencastFrame", async (frame) => {
    captured.push({ data: frame.data, at: Date.now() - started });
    try {
      await client.send("Page.screencastFrameAck", { sessionId: frame.sessionId });
    } catch {
      // The session can close while a frame is in flight; nothing to do.
    }
  });

  await client.send("Page.startScreencast", { format: "png", everyNthFrame: 1 });
  await action();
  await page.waitForTimeout(durationMs);
  await client.send("Page.stopScreencast");
  await client.detach();

  const wanted = 16;
  const step = Math.max(1, Math.floor(captured.length / wanted));
  let written = 0;
  for (let index = 0; index < captured.length && written < wanted; index += step, written += 1) {
    const frame = captured[index];
    writeFileSync(
      join(FRAMES, `${name}.t${String(frame.at).padStart(5, "0")}.png`),
      Buffer.from(frame.data, "base64"),
    );
  }
  expect(written, `${name} produced frames`).toBeGreaterThan(3);
}

async function toChapter(page: Page, id: string, offset = -80) {
  await page.evaluate(
    ({ anchor, delta }) => {
      const element = document.getElementById(anchor);
      if (element) {
        window.scrollTo({ top: element.getBoundingClientRect().top + window.scrollY + delta, behavior: "instant" });
      }
    },
    { anchor: id, delta: offset },
  );
}

test.describe("Phase 8.1 capture", () => {
  test("desktop 1440: entrance frames plus the settled and idle stills", async ({ browser }) => {
    const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
    const page = await context.newPage();

    await recordFrames(page, "hero-entrance", 2800, async () => {
      await page.goto("/", { waitUntil: "commit" });
    });

    await page.waitForTimeout(2400);
    await assertComposed(page);
    await page.screenshot({ path: join(ROOT, "hero-1440-settled.png") });

    await page.waitForTimeout(10_000);
    await page.screenshot({ path: join(ROOT, "hero-1440-idle-10s.png") });

    await recordFrames(page, "hero-handoff", 2200, async () => {
      const height = await page.evaluate(() => window.innerHeight);
      for (let step = 1; step <= 20; step += 1) {
        await page.evaluate((y) => window.scrollTo({ top: y, behavior: "instant" }), (height * step) / 10);
        await page.waitForTimeout(55);
      }
    });
    await page.evaluate(() => window.scrollTo({ top: 0, behavior: "instant" }));
    await page.waitForTimeout(400);
    await page.screenshot({ path: join(ROOT, "hero-1440-leaving.png"), fullPage: false });

    for (const id of ["disturbance", "proof", "record"]) {
      await toChapter(page, id);
      await page.waitForTimeout(1100);
      await page.screenshot({ path: join(ROOT, `chapter-${id}-1440.png`) });
    }
    await context.close();
  });

  test("desktop 1440 tall: settled hero at a tall viewport", async ({ browser }) => {
    const context = await browser.newContext({ viewport: { width: 1440, height: 1200 } });
    const page = await context.newPage();
    await page.goto("/", { waitUntil: "networkidle" });
    await page.waitForTimeout(2400);
    await assertComposed(page);
    await page.screenshot({ path: join(ROOT, "hero-1440x1200-settled.png") });
    await context.close();
  });

  test("reduced motion 1440: the settled composition must be first class", async ({ browser }) => {
    const context = await browser.newContext({ viewport: { width: 1440, height: 900 }, reducedMotion: "reduce" });
    const page = await context.newPage();
    await page.goto("/", { waitUntil: "networkidle" });
    await page.waitForTimeout(1400);
    await assertComposed(page);
    await page.screenshot({ path: join(ROOT, "hero-1440-reduced-motion.png") });
    await toChapter(page, "proof");
    await page.waitForTimeout(700);
    await page.screenshot({ path: join(ROOT, "chapter-proof-1440-reduced-motion.png") });
    await context.close();
  });

  test("tablet 820", async ({ browser }) => {
    const context = await browser.newContext({ viewport: { width: 820, height: 1180 }, hasTouch: true });
    const page = await context.newPage();
    await page.goto("/", { waitUntil: "networkidle" });
    await page.waitForTimeout(2000);
    await assertComposed(page);
    await page.screenshot({ path: join(ROOT, "hero-820-settled.png") });
    for (const id of ["disturbance", "proof"]) {
      await toChapter(page, id, -70);
      await page.waitForTimeout(900);
      await page.screenshot({ path: join(ROOT, `chapter-${id}-820.png`) });
    }
    await context.close();
  });

  test("mobile 390x844", async ({ browser }) => {
    const context = await browser.newContext({ viewport: { width: 390, height: 844 }, hasTouch: true });
    const page = await context.newPage();
    await page.goto("/", { waitUntil: "networkidle" });
    await page.waitForTimeout(2000);
    await assertComposed(page);
    await page.screenshot({ path: join(ROOT, "hero-390-settled.png") });
    for (const id of ["disturbance", "proof"]) {
      await toChapter(page, id, -70);
      await page.waitForTimeout(900);
      await page.screenshot({ path: join(ROOT, `chapter-${id}-390.png`) });
    }
    await context.close();
  });
});
