import { expect, test } from "@playwright/test";

/** What a visitor to the portfolio copy can reach and read. */
test.describe("showcase mode", () => {
  test("sends the hidden pages to the experiments", async ({ page }) => {
    for (const path of ["/recorded-run", "/dashboard", "/incidents", "/incidents/REAL-INC-005", "/investigate", "/lab", "/walkthrough", "/design-preview", "/design-preview/workbench"]) {
      await page.goto(path);
      await expect(page, path).toHaveURL(/\/experiments$/);
    }
  });

  test("lands on the guided incident and links only to pages it serves", async ({ page }) => {
    await page.goto("/");
    await expect(page).toHaveURL(/\/$/);
    await expect(page.getByRole("heading", { level: 1, name: /is failing\. Which service caused it/ })).toBeVisible();
    await page.getByRole("button", { name: /6\. When ARGUS says no/ }).click();
    await expect(page.getByRole("link", { name: "Open the full debugger" })).toBeVisible();
    await expect(page.locator('a[href^="/design-preview"], a[href="/recorded-run"]')).toHaveCount(0);
  });

  test("offers only the showcase pages", async ({ page }) => {
    await page.goto("/experiments");
    const links = page.getByRole("navigation", { name: "Primary" }).getByRole("link");
    await expect(links).toHaveText(["Experiments", "Chaos", "Architecture"], { useInnerText: false });
    await expect(page.getByRole("link", { name: "Start Investigation" })).toHaveCount(0);
    await expect(page.locator('a[href^="/incidents"], a[href="/walkthrough"], a[href="/lab"]')).toHaveCount(0);
  });

  test("shows the featured runs and no prompt text", async ({ page }) => {
    const bodies: string[] = [];
    page.on("response", async (response) => {
      if (response.url().includes("/experiments/") && response.url().endsWith(".json")) bodies.push(await response.text());
    });
    await page.goto("/experiments/sim-dependency-failure-payment-high-120-11");
    await page.getByRole("tab", { name: "Investigation" }).click();
    await expect(page.getByRole("region", { name: "Claims" })).toBeVisible();
    await expect(page.getByText("Prompt", { exact: true })).toHaveCount(0);
    expect(bodies.join("")).not.toMatch(/You are |"prompt|investigation_guidance/);
    const judge = await page.request.get("/experiments/sim-dependency-failure-payment-high-120-11/diagnoses/eval-4/judge_request.json");
    expect(judge.status()).toBe(404);
  });

  test("the architecture page loads", async ({ page }) => {
    await page.goto("/architecture");
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  });
});
