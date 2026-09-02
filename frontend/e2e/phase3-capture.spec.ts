import { test, expect, type Page } from "@playwright/test";
import { mkdirSync } from "node:fs";
import { join } from "node:path";

/**
 * Phase 3 screenshot capture harness for the Evidence Graph proof ledger.
 * Not part of the release gate; run it explicitly against the desktop
 * project. Each test drives its own viewport so one project produces the
 * full 1440 / 820 / 390 matrix. Every capture first asserts no horizontal
 * document overflow.
 */

const OUT = join(process.cwd(), "..", "docs", "frontend-revamp", "phase3-screenshots");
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
    await page.waitForTimeout(180);
  }
}

async function openGraph(page: Page, query: string) {
  await page.goto(`/incidents/REAL-INC-005?view=evidence-graph${query}`);
  await expect(page.getByRole("list", { name: "Causal claims" })).toBeVisible();
  await page.waitForTimeout(250);
}

test("desktop 1440 — evidence graph default + main claim", async ({ page }) => {
  test.setTimeout(90_000);
  await page.setViewportSize({ width: 1440, height: 900 });

  await openGraph(page, "");
  await shot(page, "desktop-1440-evidence-graph-default");

  await openGraph(page, "&claim=failure_mechanism");
  await expect(page.getByRole("button", { name: /failure mechanism/i }).first()).toHaveAttribute("aria-pressed", "true");
  // failure_mechanism: V2 Valid + V3 Unsupported + policy Blocked all in one ledger.
  await shot(page, "desktop-1440-claim-failure-mechanism-structural-valid-semantic-unsupported-policy-blocked");

  // Evidence selected with NO claim active -> the ledger shows the reverse
  // "Cited by" view (a claim selection otherwise takes ledger precedence).
  await openGraph(page, "");
  await page.getByRole("list", { name: "Cited evidence" }).getByRole("button").first().click();
  await page.waitForTimeout(200);
  await shot(page, "desktop-1440-evidence-selected-cited-by");
});

test("desktop 1440 — insufficient case + engineering mode", async ({ page }) => {
  test.setTimeout(90_000);
  await page.setViewportSize({ width: 1440, height: 900 });

  // root_cause_component is a genuine V3 "insufficient_evidence" verdict --
  // distinct from failure_mechanism's "unsupported".
  await openGraph(page, "&claim=root_cause_component");
  await shot(page, "desktop-1440-claim-root-cause-component-semantic-insufficient");

  await openGraph(page, "&claim=failure_mechanism");
  await setMode(page, "engineering");
  await shot(page, "desktop-1440-claim-failure-mechanism-engineering");
  await setMode(page, "story");
});

test("desktop 1440 — evidence graph at a historical cursor", async ({ page }) => {
  test.setTimeout(90_000);
  await page.setViewportSize({ width: 1440, height: 900 });

  // Scrub the Investigation view back, then read the graph: future claims /
  // evidence / the tip-only falsification report must all be withheld.
  await page.goto("/incidents/REAL-INC-005");
  const items = page.getByRole("list", { name: "Investigation timeline" }).getByRole("listitem");
  await expect(items.first()).toBeVisible();
  const count = await items.count();
  await items.nth(Math.max(1, Math.floor(count * 0.35))).click();
  await page.waitForTimeout(200);
  await page.getByRole("tab", { name: "Evidence Graph" }).click();
  await page.waitForTimeout(400);
  await shot(page, "desktop-1440-evidence-graph-historical-cursor");
});

test("desktop 1440 — theater inspector shared grounding vocabulary", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/incidents/REAL-INC-003");
  await expect(page.getByRole("list", { name: "Investigation timeline" }).getByRole("listitem").first()).toBeVisible();
  await page.waitForTimeout(200);
  await shot(page, "desktop-1440-theater-inspector-grounding-story");
  await setMode(page, "engineering");
  await shot(page, "desktop-1440-theater-inspector-grounding-engineering");
  await setMode(page, "story");
});

test("tablet 820 — evidence graph proof ledger", async ({ page }) => {
  await page.setViewportSize({ width: 820, height: 1180 });

  await openGraph(page, "&claim=failure_mechanism");
  await shot(page, "tablet-820-claim-failure-mechanism-grounding-detail-policy");

  await openGraph(page, "&claim=root_cause_component");
  await shot(page, "tablet-820-claim-root-cause-component-insufficient");
});

test("mobile 390 — evidence graph proof stepper", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });

  await openGraph(page, "");
  await shot(page, "mobile-390-evidence-graph-claim-selection");

  await openGraph(page, "&claim=failure_mechanism");
  // The stacked ledger IS the stepper: claim -> cites -> structural -> semantic
  // -> contradiction/support -> policy, top to bottom, no horizontal panning.
  await shot(page, "mobile-390-claim-failure-mechanism-full-proof-stepper");

  await page.getByRole("list", { name: "Cited evidence" }).getByRole("button").first().click();
  await page.waitForTimeout(200);
  await shot(page, "mobile-390-evidence-selected");
});
