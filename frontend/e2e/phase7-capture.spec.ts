import { test, expect, type Page } from "@playwright/test";
import { mkdirSync } from "node:fs";
import { join } from "node:path";

/**
 * Phase 7 screenshot capture harness: the whole ARGUS frontend as one
 * product, across the reference viewport matrix. Documentation and QA only.
 * It is never part of the release gate: it lives behind
 * `playwright.capture.config.ts` (`npm run test:e2e:capture`), which is the
 * only config whose `testMatch` selects it. Every capture first asserts no
 * horizontal document overflow, then saves a full page image; nothing here
 * asserts application truth beyond "this route composed at this viewport".
 *
 * Output: docs/frontend-revamp/phase7-screenshots/
 */

const OUT = join(process.cwd(), "..", "docs", "frontend-revamp", "phase7-screenshots");
mkdirSync(OUT, { recursive: true });

const VIEWPORTS = [
  { tag: "1440", width: 1440, height: 900 },
  { tag: "820", width: 820, height: 1180 },
  { tag: "390", width: 390, height: 844 },
] as const;

/** The horizontal route matrix from the Phase 7 brief. Query state is part
 * of the route identity, so each view is its own entry. */
const ROUTES: { name: string; path: string }[] = [
  { name: "home", path: "/" },
  { name: "investigate", path: "/investigate" },
  { name: "incidents-all", path: "/incidents" },
  { name: "incidents-engineering-evolution", path: "/incidents?view=engineering-evolution" },
  { name: "incidents-fault-classes", path: "/incidents?view=fault-classes" },
  { name: "lab-overview", path: "/lab" },
  { name: "lab-grounding", path: "/lab?tab=grounding" },
  { name: "lab-models", path: "/lab?tab=models" },
  { name: "lab-retrieval", path: "/lab?tab=retrieval" },
  { name: "lab-evaluation", path: "/lab?tab=evaluation" },
  { name: "lab-failure-analysis", path: "/lab?tab=failure-analysis" },
  { name: "architecture", path: "/architecture" },
  { name: "engineering", path: "/engineering" },
  { name: "theater-real-inc-003", path: "/incidents/REAL-INC-003" },
  {
    name: "evidence-graph-real-inc-005",
    path: "/incidents/REAL-INC-005?view=evidence-graph&claim=failure_mechanism",
  },
];

async function assertNoOverflow(page: Page, label: string) {
  const o = await page.evaluate(() => ({
    scrollWidth: document.documentElement.scrollWidth,
    clientWidth: document.documentElement.clientWidth,
  }));
  expect(
    o.scrollWidth,
    `${label}: document.scrollWidth ${o.scrollWidth} exceeds clientWidth ${o.clientWidth}`,
  ).toBeLessThanOrEqual(o.clientWidth + 2);
}

async function settle(page: Page) {
  await page.waitForLoadState("networkidle").catch(() => {});
  // Several routes hydrate lazy sections whose data arrives from client
  // fetches (the homepage alone has eleven dynamic chapter bodies backed by
  // react query). Wait for those transient "Loading ..." skeletons to clear
  // so the captured image is the settled composition, not a mid load frame.
  // Bounded: a genuinely unavailable backend section keeps its honest
  // degraded label, which is not a "Loading ..." string.
  await page
    .waitForFunction(
      () => !/(^|\s)Loading [a-z]/i.test(document.body.innerText),
      undefined,
      { timeout: 12_000 },
    )
    .catch(() => {});
  // Late fonts and the chapter chunk swaps both shift layout; give the page
  // a final paint settle before measuring overflow and capturing.
  await page.waitForTimeout(800);
}

async function shot(page: Page, name: string) {
  await assertNoOverflow(page, name);
  await page.screenshot({ path: join(OUT, `${name}.png`), fullPage: true });
}

async function setEngineeringMode(page: Page, engineering: boolean) {
  const sw = page.getByRole("switch").first();
  if ((await sw.count()) === 0) return;
  const isEngineering = (await sw.getAttribute("aria-checked")) === "true";
  if (isEngineering !== engineering) {
    await sw.click();
    await page.waitForTimeout(220);
  }
}

for (const vp of VIEWPORTS) {
  test.describe(`Phase 7 route matrix at ${vp.tag}`, () => {
    for (const route of ROUTES) {
      test(`${route.name}`, async ({ page }) => {
        await page.setViewportSize({ width: vp.width, height: vp.height });
        await page.goto(route.path);
        await expect(page.locator("h1")).toHaveCount(1);
        await settle(page);
        await shot(page, `${route.name}-${vp.tag}`);
      });
    }
  });
}

test.describe("Phase 7 Story and Engineering density", () => {
  const densityRoutes = [
    { name: "home", path: "/" },
    { name: "architecture", path: "/architecture" },
    { name: "engineering", path: "/engineering" },
    { name: "theater-real-inc-003", path: "/incidents/REAL-INC-003" },
    {
      name: "evidence-graph-real-inc-005",
      path: "/incidents/REAL-INC-005?view=evidence-graph&claim=failure_mechanism",
    },
  ];

  for (const route of densityRoutes) {
    test(`${route.name} engineering mode at 1440`, async ({ page }) => {
      await page.setViewportSize({ width: 1440, height: 900 });
      await page.goto(route.path);
      await expect(page.locator("h1")).toHaveCount(1);
      await settle(page);
      await setEngineeringMode(page, true);
      await page.waitForTimeout(200);
      await shot(page, `${route.name}-1440-engineering`);
      await setEngineeringMode(page, false);
    });
  }
});

test.describe("Phase 7 reduced motion", () => {
  const reducedRoutes = [
    { name: "home", path: "/" },
    { name: "architecture", path: "/architecture" },
    { name: "theater-real-inc-003", path: "/incidents/REAL-INC-003" },
    {
      name: "evidence-graph-real-inc-005",
      path: "/incidents/REAL-INC-005?view=evidence-graph&claim=failure_mechanism",
    },
  ];

  for (const route of reducedRoutes) {
    test(`${route.name} at 1440 with reduced motion`, async ({ page }) => {
      await page.emulateMedia({ reducedMotion: "reduce" });
      await page.setViewportSize({ width: 1440, height: 900 });
      await page.goto(route.path);
      await expect(page.locator("h1")).toHaveCount(1);
      await settle(page);
      await shot(page, `${route.name}-1440-reduced-motion`);
    });
  }
});
