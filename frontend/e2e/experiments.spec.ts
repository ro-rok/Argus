import { expect, test } from "@playwright/test";

/** Recorded exploration and simulation must work with no backend and no model. */
test.describe("experiments and Chaos Lab", () => {
  let outside: string[];

  test.beforeEach(({ page }) => {
    outside = [];
    page.on("request", (request) => {
      const url = new URL(request.url());
      const external = url.hostname !== "localhost";
      if (external || url.pathname.startsWith("/api/argus")) outside.push(request.url());
    });
  });

  test.afterEach(() => {
    expect(outside).toEqual([]);
  });

  test("a real capture is explored from the library to ground truth", async ({ page }) => {
    await page.goto("/experiments");
    await expect(page.getByRole("button", { name: /Real capture \(2\)/ })).toBeVisible();
    await page.getByRole("button", { name: /Real capture \(2\)/ }).click();
    await page.getByRole("table", { name: "Experiments" }).getByRole("link").first().click();

    await expect(page.getByRole("region", { name: "Service dependency map" })).toBeVisible();
    await expect(page.getByRole("region", { name: "Logs" })).toContainText("matching lines");
    await expect(page.getByRole("region", { name: "Ground truth" })).toHaveCount(0);
    await page.getByRole("button", { name: "Reveal ground truth" }).click();
    await expect(page.getByRole("region", { name: "Ground truth" })).toBeVisible();
    await page.getByRole("tab", { name: "Record" }).click();
    await expect(page.getByRole("region", { name: "Capture outcome" })).toContainText("complete");
  });

  test("a simulation is generated, labelled, exported and reset", async ({ page }) => {
    // Until the page's scripts load, the button is a plain form submit that generates nothing.
    await page.goto("/chaos", { waitUntil: "networkidle" });
    await page.getByRole("button", { name: "Generate telemetry" }).click();
    await expect(page.getByText("SIMULATED: generated telemetry")).toBeVisible();
    const download = page.waitForEvent("download");
    await page.getByRole("button", { name: "Export experiment" }).click();
    expect((await download).suggestedFilename()).toBe("sim-dependency-failure-payment-high-120-11.json");
    await page.getByRole("button", { name: "Reset" }).click();
    await expect(page.getByText("SIMULATED: generated telemetry")).toHaveCount(0);
  });

  test("the pages do not scroll sideways on a phone", async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    for (const path of ["/experiments", "/experiments/sim-dependency-failure-payment-high-120-11", "/chaos"]) {
      await page.goto(path);
      await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
      expect(overflow, path).toBeLessThanOrEqual(0);
    }
  });
});
