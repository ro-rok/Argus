import { test, type Page } from "@playwright/test";

/**
 * Screenshots of the five design previews for review. Run it on its own, so the
 * older capture archives are not rewritten:
 *   npx playwright test -c playwright.capture.config.ts design-preview-capture
 */
const OUT = "../docs/reliability-upgrade/screenshots";

async function shoot(page: Page, name: string) {
  for (const [size, viewport] of [["desktop", { width: 1440, height: 900 }], ["mobile", { width: 390, height: 844 }]] as const) {
    await page.setViewportSize(viewport);
    await page.waitForTimeout(250);
    await page.screenshot({ path: `${OUT}/${name}-${size}.jpg`, type: "jpeg", quality: 70, fullPage: size === "desktop" });
  }
}

test("homepage", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("heading", { level: 1, name: /is failing/ }).waitFor();
  await shoot(page, "0-homepage");
});

test("selection page", async ({ page }) => {
  await page.goto("/design-preview");
  await page.getByRole("heading", { level: 1 }).waitFor();
  await shoot(page, "0-selection");
});

test("mission control", async ({ page }) => {
  await page.goto("/design-preview/mission-control");
  await page.getByText("Confirmed cause").first().waitFor();
  await shoot(page, "a-mission-control");
});

test("incident forensics", async ({ page }) => {
  await page.goto("/design-preview/forensics");
  await page.getByRole("button", { name: /Root cause component/ }).click();
  await page.getByText("Response", { exact: true }).waitFor();
  await shoot(page, "b-forensics");
});

test("chaos sandbox", async ({ page }) => {
  await page.goto("/design-preview/sandbox?scenario=network_latency&service=payment-service&severity=high&duration=120&seed=23&go=1");
  await page.getByText("SIMULATED: generated in your browser").waitFor();
  await shoot(page, "c-sandbox");
});

test("evaluation workbench", async ({ page }) => {
  await page.goto("/design-preview/workbench");
  await page.getByRole("region", { name: "Case by configuration" }).getByRole("button").first().click();
  await shoot(page, "d-workbench");
});

test("engineering showcase", async ({ page }) => {
  await page.goto("/design-preview/showcase");
  await page.getByRole("button", { name: "4. Check the evidence" }).click();
  for (let i = 0; i < 2; i += 1) await page.getByRole("button", { name: /Check the next claim/ }).click();
  await page.getByRole("button", { name: /compare_/ }).first().click();
  await shoot(page, "e-showcase");
});

test("failed investigations", async ({ page }) => {
  await page.goto("/design-preview/failures");
  await page.getByRole("region", { name: "Wrong root service" }).waitFor();
  await shoot(page, "f-failures");
});
