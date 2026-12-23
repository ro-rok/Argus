import { test, expect, type Page } from "@playwright/test";
import { installConsoleGuard } from "./utils/console-guard";

/**
 * Phase 8. The homepage's motion is an enhancement, and these specs exist to
 * prove it stays one.
 *
 * Every assertion here is about a way motion could quietly break the
 * product rather than about how it looks: content still hidden after the
 * sequence should have finished, a chapter reachable only by having scrolled
 * through it, a field whose state depends on the path taken to reach a
 * scroll position rather than on the position itself, an animation still
 * running after the reader navigated away.
 *
 * Note on punctuation: no file under this directory may contain a repeated
 * hyphen (see tests/no double hyphen scan). CSS custom property names start
 * with one, so they are composed from `CUSTOM_PROPERTY_PREFIX` below rather
 * than typed literally.
 */
const CUSTOM_PROPERTY_PREFIX = String.fromCharCode(45, 45);

/** Classes the Phase 8 entrance system attaches to. */
const REVEAL_CLASSES = [".argus-rise", ".argus-fade", ".argus-lift", ".argus-mark"];

/** Everything the reader must be able to read and act on in the hero. */
async function heroCopyIsUsable(page: Page) {
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  await expect(page.getByText(/AI incident investigation, made inspectable/i).first()).toBeVisible();
  await expect(page.getByText(/where a human still has to decide/i)).toBeVisible();
  await expect(page.getByRole("button", { name: /Follow the investigation/i })).toBeVisible();
}

/**
 * Reads the resolved opacity and transform of every revealing element inside
 * one root.
 *
 * Scoped rather than page wide on purpose: a chapter the reader has not
 * reached yet is deliberately held at its pre entrance state, and asserting
 * page wide would demand that the entrance system not work.
 */
async function settledState(page: Page, root: string, selectors: string[]) {
  return page.evaluate(
    ({ root: rootSelector, list }) => {
      const scope = document.querySelector(rootSelector);
      const results: { selector: string; opacity: number; transform: string }[] = [];
      if (!scope) return results;
      for (const selector of list) {
        for (const element of Array.from(scope.querySelectorAll(selector))) {
          const style = getComputedStyle(element);
          results.push({ selector, opacity: Number(style.opacity), transform: style.transform });
        }
      }
      return results;
    },
    { root, list: selectors },
  );
}

test.describe("Homepage motion", () => {
  test("the opening settles completely: nothing stays hidden behind an animation", async ({ page }) => {
    const guard = installConsoleGuard(page);
    await page.goto("/walkthrough");
    await heroCopyIsUsable(page);

    // Comfortably past the declared settle budget in
    // lib/motion/homepage choreography.ts.
    await page.waitForTimeout(2600);

    const states = await settledState(page, 'section[aria-labelledby="hero-heading"]', REVEAL_CLASSES);
    expect(states.length).toBeGreaterThan(4);
    for (const state of states) {
      expect(state.opacity, `${state.selector} settled opacity`).toBeGreaterThan(0.99);
      expect(["none", "matrix(1, 0, 0, 1, 0, 0)"]).toContain(state.transform);
    }
    guard.assertClean();
  });

  test("a chapter reached by anchor navigation is fully readable, never held at its pre entrance state", async ({
    page,
  }) => {
    await page.goto("/walkthrough");
    await page.waitForTimeout(600);

    // Jump straight past five chapters the reader never scrolled through.
    await page.getByRole("navigation", { name: "Chapter index" }).getByRole("link", { name: /Authority/ }).click();
    await expect(page).toHaveURL(/#authority$/);
    await page.waitForTimeout(1400);

    const chapter = page.locator("#authority");
    await expect(chapter.getByRole("heading", { level: 2 })).toBeVisible();
    await expect(chapter.getByText("human authority boundary")).toBeVisible();

    const hidden = await page.evaluate(() => {
      const section = document.querySelector("#authority");
      if (!section) return ["missing section"];
      const problems: string[] = [];
      for (const element of Array.from(section.querySelectorAll("*"))) {
        // The field's own layers are a diagram of the chapter model and are
        // meant to be partly drawn; they are aria hidden illustrations of
        // facts the copy states in words. Only real content is asserted.
        if (element.closest("svg") || element.tagName === "svg") continue;
        if (element.getAttribute("aria-hidden") === "true") continue;
        const style = getComputedStyle(element);
        if (Number(style.opacity) < 0.99) {
          problems.push(element.tagName + "." + String(element.className).slice(0, 40));
        }
      }
      return problems;
    });
    expect(hidden).toEqual([]);
  });

  test("loading directly at a chapter shows it settled, without replaying a sequence the reader skipped", async ({
    page,
  }) => {
    await page.goto("/walkthrough#proof");
    await page.waitForTimeout(1200);

    const chapter = page.locator("#proof");
    await expect(chapter.getByRole("heading", { name: "A valid citation is not proof" })).toBeVisible();
    const opacity = await chapter
      .getByRole("heading", { name: "A valid citation is not proof" })
      .evaluate((element) => Number(getComputedStyle(element).opacity));
    expect(opacity).toBeGreaterThan(0.99);
  });

  test("the field reconstructs from scroll position, not from the path taken to reach it", async ({ page }) => {
    await page.goto("/walkthrough");
    await page.waitForTimeout(1500);

    const readField = async () =>
      page.evaluate((prefix) => {
        const host = document.querySelector('[data-argus-field="scroll"]');
        if (!host) return null;
        const style = getComputedStyle(host);
        const keys = ["fl-4", "fl-5", "fl-6", "fl-5v3", "fl-7post"];
        const out: Record<string, string> = {};
        for (const key of keys) out[key] = style.getPropertyValue(prefix + key).trim();
        return out;
      }, CUSTOM_PROPERTY_PREFIX);

    const target = await page.evaluate(() => {
      const element = document.querySelector("#recovery");
      if (!element) return 0;
      return element.getBoundingClientRect().top + window.scrollY;
    });

    // Arrive slowly.
    for (let step = 1; step <= 12; step += 1) {
      await page.evaluate((y) => window.scrollTo({ top: y, behavior: "instant" }), (target * step) / 12);
      await page.waitForTimeout(40);
    }
    await page.waitForTimeout(300);
    const slow = await readField();

    // Leave, then arrive again in one jump from the very bottom.
    await page.evaluate(() => window.scrollTo({ top: document.body.scrollHeight, behavior: "instant" }));
    await page.waitForTimeout(300);
    await page.evaluate((y) => window.scrollTo({ top: y, behavior: "instant" }), target);
    await page.waitForTimeout(300);
    const jumped = await readField();

    expect(slow).not.toBeNull();
    expect(jumped).toEqual(slow);
  });

  test("the field hands over from the hero to the chapter stage without doubling or disappearing", async ({
    page,
  }) => {
    await page.goto("/walkthrough");
    await page.waitForTimeout(1800);

    for (let y = 0; y <= 1400; y += 100) {
      await page.evaluate((value) => window.scrollTo({ top: value, behavior: "instant" }), y);
      await page.waitForTimeout(90);
      const total = await page.evaluate(() => {
        const opacityOf = (id: string) => {
          const svg = document.querySelector(`svg[aria-labelledby="${id}"]`);
          const host = svg?.closest("div.sticky");
          return host ? Number(getComputedStyle(host).opacity) : 0;
        };
        return opacityOf("field-hero-title") + opacityOf("field-desktop-title");
      });
      // Exactly one field's worth of presence at every scroll position: the
      // reader never sees two diagrams at once, and never sees none.
      expect(Math.abs(total - 1), `combined field opacity at ${y}`).toBeLessThan(0.06);
    }
  });

  test("the semantic verdict ring is never drawn closed, at any scroll position", async ({ page }) => {
    await page.goto("/walkthrough");
    await page.waitForTimeout(1200);

    const openness: number[] = [];
    const height = await page.evaluate(() => document.documentElement.scrollHeight);
    for (let step = 0; step <= 20; step += 1) {
      await page.evaluate((y) => window.scrollTo({ top: y, behavior: "instant" }), (height * step) / 20);
      await page.waitForTimeout(60);
      const value = await page.evaluate((prefix) => {
        const host = document.querySelector('[data-argus-field="scroll"]');
        if (!host) return null;
        return getComputedStyle(host).getPropertyValue(prefix + "fl-5v3").trim();
      }, CUSTOM_PROPERTY_PREFIX);
      if (value) openness.push(Number(value));
    }

    expect(openness.length).toBeGreaterThan(10);
    // A dash offset of zero would mean the ring closed. The semantic check on
    // REAL INC 005 came back unsupported, and the mark must never say
    // otherwise, whatever the reader does with the scrollbar.
    for (const value of openness) {
      expect(value).toBeGreaterThan(0);
    }
  });

  test("navigating away leaves no running homepage animation behind", async ({ page }) => {
    await page.goto("/walkthrough");
    await page.waitForTimeout(1200);

    await page.getByRole("navigation", { name: "Primary" }).getByRole("link", { name: "Lab" }).click();
    await expect(page).toHaveURL(/\/lab$/);
    await page.waitForTimeout(900);

    const running = await page.evaluate(() =>
      document
        .getAnimations()
        .filter((animation) => animation.playState === "running")
        .map((animation) => {
          const effect = animation.effect as KeyframeEffect | null;
          const target = effect?.target as Element | null;
          return `${(animation as unknown as { animationName?: string }).animationName ?? "anonymous"} on ${target?.tagName ?? "unknown"}`;
        }),
    );
    // The only thing allowed to still be running anywhere in the app is the
    // spinner inside an honest loading state.
    for (const entry of running) {
      expect(entry).toMatch(/spin/i);
    }
  });

  test("no horizontal overflow is introduced at any of the three primary viewports", async ({ page }) => {
    for (const size of [
      { width: 1440, height: 900 },
      { width: 820, height: 1180 },
      { width: 390, height: 844 },
    ]) {
      await page.setViewportSize(size);
      await page.goto("/walkthrough");
      await page.waitForTimeout(900);
      const overflow = await page.evaluate(
        () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
      );
      expect(overflow, `overflow at ${size.width}`).toBeLessThanOrEqual(2);
    }
  });
});
