import { expect, test } from "@playwright/test";

/**
 * Entrance motion must never cost the reader content: on every page, everything
 * held back appears once it is scrolled to.
 */
const PAGES = [
  "/",
  "/experiments",
  "/experiments/sim-dependency-failure-payment-high-120-11",
  "/chaos",
  "/architecture",
  "/incidents",
  "/incidents/REAL-INC-005",
  "/investigate",
  "/dashboard",
  "/approvals",
  "/services",
  "/compare",
  "/lab",
  "/engineering",
];

/** Entrances still waiting to start, among the blocks a reader can see. */
const pausedEntrances = () =>
  document.getAnimations().filter((animation) => {
    const target = (animation.effect as KeyframeEffect | null)?.target;
    return animation.playState === "paused" && target !== null && target !== undefined && target.getBoundingClientRect().height > 0;
  }).length;

async function scrollThrough(page: import("@playwright/test").Page) {
  await page.evaluate(async () => {
    for (let y = 0; y <= document.documentElement.scrollHeight; y += window.innerHeight / 2) {
      window.scrollTo(0, y);
      await new Promise((resolve) => setTimeout(resolve, 60));
    }
  });
}

for (const path of PAGES) {
  test(`${path} leaves nothing held back`, async ({ page }) => {
    const errors: string[] = [];
    page.on("pageerror", (error) => errors.push(error.message));
    page.on("console", (message) => {
      if (message.type() === "error" && /hydrat/i.test(message.text())) errors.push(message.text());
    });
    await page.goto(path);
    await page.waitForLoadState("networkidle");
    await scrollThrough(page);
    await expect.poll(() => page.evaluate(pausedEntrances)).toBe(0);
    expect(errors).toEqual([]);
  });
}

test("blocks below the fold wait, then rise", async ({ page }) => {
  await page.goto("/");
  await expect.poll(() => page.evaluate(pausedEntrances)).toBeGreaterThan(0);
  await scrollThrough(page);
  await expect(page.locator("#below-hero .gap-list li").first()).toHaveAttribute("data-seen", "");
});

test("reduced motion holds nothing back", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("/");
  await page.waitForLoadState("networkidle");
  expect(await page.evaluate(() => document.getAnimations().length)).toBe(0);
});
