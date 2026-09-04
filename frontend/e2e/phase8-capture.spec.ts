import { test, expect, type Page } from "@playwright/test";
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";

/**
 * Phase 8 visual capture harness. Documentation, not release verification.
 *
 * Run deliberately, never as part of the release gate:
 *
 *   npx playwright test with the capture config, naming this spec file
 *
 * Phase 8 is about motion, and a still frame cannot show motion. So this
 * harness captures two things a normal screenshot pass cannot:
 *
 *  1. FRAME SEQUENCES, through the Chrome DevTools screencast, which
 *     delivers a frame every time the page actually paints. The hero
 *     entrance, the hero to chapter 01 handoff and the proof interaction are
 *     each recorded as an ordered run of frames named by their offset in
 *     milliseconds, so the choreography can be read off the file names.
 *  2. WEBM RECORDINGS of the same passages, for review at speed.
 *
 * Every still it also writes is the settled state, so the archive still
 * works as an ordinary before and after comparison.
 *
 * Note: no file in this directory may contain a repeated hyphen (see the
 * scan in tests/), which is why paths and prose here avoid one.
 */

const ROOT = join(process.cwd(), "..", "docs", "frontend-revamp", "phase8-screenshots");
const FRAMES = join(ROOT, "frames");
const VIDEO = join(ROOT, "video");

mkdirSync(ROOT, { recursive: true });
mkdirSync(FRAMES, { recursive: true });

/** Asserts the page composed sanely before anything is archived from it. */
async function assertComposed(page: Page) {
  await expect(page.locator("h1")).toHaveCount(1);
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  );
  expect(overflow).toBeLessThanOrEqual(2);
}

/**
 * Records painted frames while `action` runs, then writes an evenly spread
 * subset named by their offset from the start.
 */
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

  const wanted = 14;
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

test.describe("Phase 8 capture", () => {
  test("hero entrance, as a frame sequence and a recording", async ({ browser }) => {
    const context = await browser.newContext({
      viewport: { width: 1440, height: 900 },
      recordVideo: { dir: VIDEO, size: { width: 1440, height: 900 } },
    });
    const page = await context.newPage();

    await recordFrames(page, "hero-entrance", 3000, async () => {
      await page.goto("/", { waitUntil: "commit" });
    });

    await page.waitForTimeout(2500);
    await assertComposed(page);
    await page.screenshot({ path: join(ROOT, "hero-settled.png") });
    await context.close();
  });

  test("hero to chapter 01 handoff, and the reverse", async ({ browser }) => {
    const context = await browser.newContext({
      viewport: { width: 1440, height: 900 },
      recordVideo: { dir: VIDEO, size: { width: 1440, height: 900 } },
    });
    const page = await context.newPage();
    await page.goto("/", { waitUntil: "networkidle" });
    await page.waitForTimeout(2200);
    await page.screenshot({ path: join(ROOT, "hero-initial.png") });

    await recordFrames(page, "hero-handoff", 2400, async () => {
      const height = await page.evaluate(() => window.innerHeight);
      for (let step = 1; step <= 24; step += 1) {
        await page.evaluate((y) => window.scrollTo({ top: y, behavior: "instant" }), (height * step) / 12);
        await page.waitForTimeout(55);
      }
    });
    await page.screenshot({ path: join(ROOT, "hero-leaving.png") });

    await recordFrames(page, "reverse-scroll", 2000, async () => {
      for (let step = 24; step >= 0; step -= 1) {
        const height = await page.evaluate(() => window.innerHeight);
        await page.evaluate((y) => window.scrollTo({ top: y, behavior: "instant" }), (height * step) / 12);
        await page.waitForTimeout(45);
      }
    });
    await context.close();
  });

  test("every chapter, at its settled state", async ({ page }) => {
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto("/", { waitUntil: "networkidle" });
    await page.waitForTimeout(2200);

    const chapters = [
      "disturbance",
      "observation",
      "investigation",
      "claim",
      "proof",
      "authority",
      "recovery",
      "record",
    ];
    for (const [index, id] of chapters.entries()) {
      await page.evaluate((anchor) => {
        const element = document.getElementById(anchor);
        if (element) {
          window.scrollTo({ top: element.getBoundingClientRect().top + window.scrollY - 80, behavior: "instant" });
        }
      }, id);
      await page.waitForTimeout(1100);
      await page.screenshot({ path: join(ROOT, `chapter-${String(index + 1).padStart(2, "0")}-${id}.png`) });
    }

    await page.evaluate(() => window.scrollTo({ top: document.body.scrollHeight, behavior: "instant" }));
    await page.waitForTimeout(900);
    await page.screenshot({ path: join(ROOT, "final-cta.png") });
    await assertComposed(page);
  });

  test("the proof interaction, step by step and as frames", async ({ browser }) => {
    const context = await browser.newContext({
      viewport: { width: 1440, height: 900 },
      recordVideo: { dir: VIDEO, size: { width: 1440, height: 900 } },
    });
    const page = await context.newPage();
    await page.goto("/", { waitUntil: "networkidle" });
    await page.waitForTimeout(1800);
    await page.evaluate(() => {
      const element = document.getElementById("proof");
      if (element) {
        window.scrollTo({ top: element.getBoundingClientRect().top + window.scrollY + 380, behavior: "instant" });
      }
    });
    await page.waitForTimeout(1000);
    await page.screenshot({ path: join(ROOT, "proof-00-claim.png") });

    const steps = ["Show cited evidence", "Run structural check (V2)", "Run semantic check (V3)"];
    for (const [index, label] of steps.entries()) {
      await recordFrames(page, `proof-step${index + 1}`, 1300, async () => {
        await page.getByRole("button", { name: label }).click();
      });
      await page.screenshot({ path: join(ROOT, `proof-0${index + 1}.png`) });
    }
    await expect(page.getByText("Semantic grounding (V3)")).toBeVisible();
    await context.close();
  });

  test("reduced motion, and the two narrow viewports", async ({ browser }) => {
    const reduced = await browser.newContext({
      viewport: { width: 1440, height: 900 },
      reducedMotion: "reduce",
    });
    const reducedPage = await reduced.newPage();
    await reducedPage.goto("/", { waitUntil: "networkidle" });
    await reducedPage.waitForTimeout(1400);
    await assertComposed(reducedPage);
    await reducedPage.screenshot({ path: join(ROOT, "reduced-motion-hero.png") });
    await reducedPage.evaluate(() => {
      const element = document.getElementById("proof");
      if (element) {
        window.scrollTo({ top: element.getBoundingClientRect().top + window.scrollY - 80, behavior: "instant" });
      }
    });
    await reducedPage.waitForTimeout(700);
    await reducedPage.screenshot({ path: join(ROOT, "reduced-motion-proof.png") });
    await reduced.close();

    for (const [name, size] of [
      ["tablet", { width: 820, height: 1180 }],
      ["mobile", { width: 390, height: 844 }],
    ] as const) {
      const context = await browser.newContext({ viewport: size, hasTouch: true });
      const page = await context.newPage();
      await page.goto("/", { waitUntil: "networkidle" });
      await page.waitForTimeout(2000);
      await assertComposed(page);
      await page.screenshot({ path: join(ROOT, `${name}-hero.png`) });
      for (const id of ["proof", "authority", "recovery"]) {
        await page.evaluate((anchor) => {
          const element = document.getElementById(anchor);
          if (element) {
            window.scrollTo({ top: element.getBoundingClientRect().top + window.scrollY - 70, behavior: "instant" });
          }
        }, id);
        await page.waitForTimeout(1000);
        await page.screenshot({ path: join(ROOT, `${name}-${id}.png`) });
      }
      await context.close();
    }
  });

  test("the operational surfaces the phase touched", async ({ page }) => {
    await page.setViewportSize({ width: 1440, height: 900 });

    await page.goto("/incidents/REAL-INC-003", { waitUntil: "networkidle" });
    await page.waitForTimeout(1200);
    await assertComposed(page);
    await page.screenshot({ path: join(ROOT, "theater-real-inc-003.png") });

    await page.goto("/incidents/REAL-INC-005?view=evidence-graph&claim=failure_mechanism", {
      waitUntil: "networkidle",
    });
    await page.waitForTimeout(1200);
    await assertComposed(page);
    await page.screenshot({ path: join(ROOT, "evidence-graph-real-inc-005.png") });

    await page.goto("/lab?tab=grounding", { waitUntil: "networkidle" });
    await page.waitForTimeout(900);
    await assertComposed(page);
    await page.screenshot({ path: join(ROOT, "lab-grounding.png") });
  });
});
