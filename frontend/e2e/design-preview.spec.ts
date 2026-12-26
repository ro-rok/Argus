import { expect, test } from "@playwright/test";

const DESIGNS = [
  ["mission-control", /alert$/],
  ["forensics", /^Forensics:/],
  ["sandbox", "Chaos sandbox"],
  ["workbench", "Evaluation workbench"],
  ["showcase", /Which service caused it\?$/],
] as const;
const EXPERIMENT = "exp-20261223-a68d857c";

/** The previews work from stored data only: no backend and no model. */
test.describe("design preview", () => {
  let outside: string[];

  test.beforeEach(({ page }) => {
    outside = [];
    page.on("request", (request) => {
      const url = new URL(request.url());
      if (url.protocol === "blob:") return;
      if (url.hostname !== "localhost" || url.pathname.startsWith("/api/argus")) outside.push(request.url());
    });
  });

  test.afterEach(() => {
    expect(outside).toEqual([]);
  });

  test("the selection page reaches all five designs", async ({ page }) => {
    await page.goto("/design-preview");
    for (const [slug] of DESIGNS) {
      await expect(page.locator(`main a[href="/design-preview/${slug}"]`)).toBeVisible();
    }
  });

  for (const [slug, heading] of DESIGNS) {
    test(`${slug} renders on a desktop and a phone without sideways scrolling`, async ({ page }) => {
      for (const viewport of [{ width: 1440, height: 900 }, { width: 390, height: 844 }]) {
        await page.setViewportSize(viewport);
        await page.goto(`/design-preview/${slug}`);
        await expect(page.getByRole("heading", { level: 1, name: heading })).toBeVisible();
        const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
        expect(overflow, `${slug} at ${viewport.width}`).toBeLessThanOrEqual(0);
      }
    });
  }

  test("switching design keeps the experiment, and the truth stays hidden until asked for", async ({ page }) => {
    const truthRequests: string[] = [];
    page.on("request", (request) => {
      if (request.url().includes("ground_truth")) truthRequests.push(request.url());
    });
    await page.goto(`/design-preview/mission-control?experiment=${EXPERIMENT}&run=eval-4`);
    await expect(page.getByRole("combobox", { name: "Experiment" })).toHaveValue(EXPERIMENT);
    await page.getByRole("navigation", { name: "Design previews" }).getByRole("link", { name: "Incident Forensics" }).click();
    await expect(page.getByRole("heading", { level: 1, name: /^Forensics:/ })).toBeVisible();
    await expect(page.getByRole("combobox", { name: "Experiment" })).toHaveValue(EXPERIMENT);
    await expect(page.getByRole("combobox", { name: "Recorded run" })).toHaveValue("eval-4");
    expect(truthRequests).toEqual([]);
    await page.getByRole("button", { name: "Reveal ground truth" }).click();
    await expect(page.getByText(/^Ground truth: payment-service/)).toBeVisible();
    expect(truthRequests).toHaveLength(1);
  });

  test("a claim leads to the request and response behind it", async ({ page }) => {
    await page.goto("/design-preview/forensics");
    await page.getByRole("button", { name: /Root cause component/ }).click();
    await expect(page.getByText("Response", { exact: true })).toBeVisible();
    await page.keyboard.press("j");
    await expect(page.getByRole("button", { name: /Failure mechanism/ })).toHaveAttribute("aria-pressed", "true");
  });

  test("the sandbox generates, exports and resets, and claims no diagnosis", async ({ page }) => {
    await page.goto("/design-preview/sandbox");
    await page.getByRole("button", { name: "Generate telemetry" }).click();
    await expect(page.getByText("SIMULATED: generated in your browser")).toBeVisible();
    await expect(page.getByText("No model has looked at this run")).toBeVisible();
    const download = page.waitForEvent("download");
    await page.getByRole("button", { name: "Export experiment" }).click();
    expect((await download).suggestedFilename()).toBe("sim-dependency-failure-payment-high-120-11.json");
    await page.getByRole("button", { name: "Reset" }).click();
    await expect(page.getByText("SIMULATED: generated in your browser")).toHaveCount(0);
    await page.getByRole("button", { name: "Recorded" }).click();
    await expect(page.getByRole("combobox", { name: "Experiment" })).toBeVisible();
  });

  test("the workbench opens the run behind a cell", async ({ page }) => {
    await page.goto("/design-preview/workbench");
    await page.getByRole("region", { name: "Case by configuration" }).getByRole("button").first().click();
    await expect(page.getByRole("region", { name: "Selected result" })).toContainText("manifest");
    await expect(page.getByRole("region", { name: "Totals" })).toContainText("Right root service");
  });

  test("the showcase walks from the alert to the refusals", async ({ page }) => {
    await page.goto("/design-preview/showcase");
    for (const chapter of ["Watch it fail", "The AI's answer", "Check the evidence", "What really happened", "When ARGUS says no"]) {
      await page.getByRole("button", { name: `Next: ${chapter}` }).click();
      await expect(page.getByRole("heading", { level: 1, name: chapter })).toBeVisible();
    }
  });

  test("the homepage is the showcase, without the preview chrome", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByRole("heading", { level: 1, name: /is failing\. Which service caused it/ })).toBeVisible();
    await expect(page.getByRole("navigation", { name: "Design previews" })).toHaveCount(0);
    await page.getByLabel("Experiment").selectOption("sim-dependency-failure-payment-high-120-11");
    await expect(page).toHaveURL(/\/\?experiment=sim-dependency-failure-payment-high-120-11$/);
    await expect(page.getByText("SIMULATED telemetry", { exact: true })).toBeVisible();
  });

  test("failures are shown with their selection rule", async ({ page }) => {
    await page.goto("/design-preview/failures");
    await expect(page.getByRole("region", { name: "Wrong root service" })).toBeVisible();
    await expect(page.getByText(/the first matching run/)).toBeVisible();
  });

  test("a failed load, an empty library and an unknown experiment say so", async ({ page }) => {
    await page.route("**/experiments/index.json", (route) => route.fulfill({ status: 500, body: "" }));
    await page.goto("/design-preview/mission-control");
    await expect(page.getByRole("alert").filter({ hasText: "The experiment list did not load" })).toBeVisible({ timeout: 20_000 });
    await page.unroute("**/experiments/index.json");
    await page.route("**/experiments/index.json", (route) => route.fulfill({ json: { experiments: [] } }));
    await page.reload();
    await expect(page.getByText("No experiment is published")).toBeVisible();
    await page.unroute("**/experiments/index.json");
    await page.goto("/design-preview/mission-control?experiment=nothing-here");
    await expect(page.getByText("That experiment is not published")).toBeVisible();
  });
});
