import { expect, test } from "@playwright/test";

/** A backend that answers "disabled" was reached, and the pages say what it said. */
for (const path of ["/dashboard", "/incidents"]) {
  test(`${path} shows the backend's refusal, not an outage`, async ({ page }) => {
    await page.route("**/api/argus/incidents", (route) =>
      route.fulfill({ status: 403, contentType: "application/json", body: JSON.stringify({ detail: "Live investigation is disabled on this deployment." }) }),
    );
    await page.goto(path);
    await expect(page.getByText("Live investigation is disabled on this deployment.").first()).toBeVisible({ timeout: 20_000 });
    await expect(page.getByText(/could not be reached/)).toHaveCount(0);
  });
}

/** Long underscore-joined names in the chronology wrap on a phone. */
for (const id of ["REAL-INC-001", "REAL-INC-004"]) {
  test(`${id} does not scroll sideways on a phone`, async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await page.route("**/api/argus/incidents", (route) => route.fulfill({ status: 200, contentType: "application/json", body: "[]" }));
    await page.goto(`/incidents/${id}`, { waitUntil: "networkidle" });
    await expect(page.getByRole("list", { name: /Investi/ }).first()).toBeVisible();
    expect(await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)).toBeLessThanOrEqual(0);
  });
}
