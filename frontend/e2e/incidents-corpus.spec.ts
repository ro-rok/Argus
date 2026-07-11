import { test, expect, type Page } from "@playwright/test";
import { installConsoleGuard } from "./utils/console-guard";

const ALL_FIVE_IDS = ["REAL-INC-001", "REAL-INC-002", "REAL-INC-003", "REAL-INC-004", "REAL-INC-005"];

// The Live Investigations section (pre-existing, unrelated to this
// milestone) calls the same-origin `/api/argus/incidents` route, which
// proxies to a real backend. In dev mode with no backend running, that
// proxy call fails and the browser logs its own "Failed to load resource"
// console entry for the failed response, unrelated to the static incident
// corpus this spec is testing. Mocked here the same way
// `backend-health.spec.ts` mocks `/api/health`, so this spec exercises the
// corpus deterministically regardless of whether a real backend is running.
async function mockLiveIncidentsEmpty(page: Page) {
  await page.route("**/api/argus/incidents", async (route) => {
    await route.fulfill({ status: 200, contentType: "application/json", body: "[]" });
  });
}

test.describe("Incidents: All Incidents view", () => {
  test.beforeEach(async ({ page }) => {
    await mockLiveIncidentsEmpty(page);
  });

  test("/incidents loads All Incidents by default, all five accepted incidents are represented, no console errors", async ({ page }) => {
    const guard = installConsoleGuard(page);
    await page.goto("/incidents");

    await expect(page.locator("h1")).toHaveCount(1);
    const tablist = page.getByRole("tablist", { name: "Incident corpus views" });
    await expect(tablist).toBeVisible();
    await expect(page.getByRole("tab", { name: "All Incidents" })).toHaveAttribute("aria-selected", "true");

    for (const incidentId of ALL_FIVE_IDS) {
      await expect(page.getByText(incidentId, { exact: false }).first()).toBeVisible();
    }

    guard.assertClean();
  });

  test("every incident has a real link into the existing Investigation Theater", async ({ page }) => {
    await page.goto("/incidents");
    for (const incidentId of ALL_FIVE_IDS) {
      const link = page.locator(`a[href="/incidents/${incidentId}"]`);
      await expect(link.first()).toBeVisible();
    }
  });

  test("?view=all explicitly shows the same All Incidents view", async ({ page }) => {
    await page.goto("/incidents?view=all");
    await expect(page.getByRole("tab", { name: "All Incidents" })).toHaveAttribute("aria-selected", "true");
  });
});

test.describe("Incidents: Engineering Evolution view", () => {
  test.beforeEach(async ({ page }) => {
    await mockLiveIncidentsEmpty(page);
  });

  test("?view=engineering-evolution shows REAL-INC-001, 002, 003 in order with a real engineering change and working Theater links", async ({ page }) => {
    const guard = installConsoleGuard(page);
    await page.goto("/incidents?view=engineering-evolution");

    await expect(page.getByRole("tab", { name: "Engineering Evolution" })).toHaveAttribute("aria-selected", "true");
    const panel = page.locator("#incidents-panel-engineering-evolution");
    await expect(panel).toBeVisible();
    // Wait for the real, artifact-backed data to finish loading before
    // reading text content, rather than racing the initial loading state.
    await expect(panel.getByText("Causal Contract V3").first()).toBeVisible();

    const text = (await panel.textContent()) ?? "";
    const index001 = text.indexOf("REAL-INC-001");
    const index002 = text.indexOf("REAL-INC-002");
    const index003 = text.indexOf("REAL-INC-003");
    expect(index001).toBeGreaterThanOrEqual(0);
    expect(index002).toBeGreaterThan(index001);
    expect(index003).toBeGreaterThan(index002);

    expect(text.toUpperCase()).toContain("M8.7");

    const openLink = page.locator('a[href="/incidents/REAL-INC-003"]').first();
    await openLink.click();
    await expect(page).toHaveURL(/\/incidents\/REAL-INC-003$/);
    await expect(page.getByRole("tablist", { name: "Investigation surface" })).toBeVisible();

    guard.assertClean();
  });
});

test.describe("Incidents: Fault Classes view", () => {
  test.beforeEach(async ({ page }) => {
    await mockLiveIncidentsEmpty(page);
  });

  test("?view=fault-classes shows REAL-INC-003, 004, 005 in order with all three fault class labels visible", async ({ page }) => {
    const guard = installConsoleGuard(page);
    await page.goto("/incidents?view=fault-classes");

    await expect(page.getByRole("tab", { name: "Fault Classes" })).toHaveAttribute("aria-selected", "true");
    const panel = page.locator("#incidents-panel-fault-classes");
    await expect(panel).toBeVisible();
    await expect(panel.getByText("Cache Layer Failure / Thundering Herd")).toBeVisible();

    const text = (await panel.textContent()) ?? "";
    const index003 = text.indexOf("REAL-INC-003");
    const index004 = text.indexOf("REAL-INC-004");
    const index005 = text.indexOf("REAL-INC-005");
    expect(index003).toBeGreaterThanOrEqual(0);
    expect(index004).toBeGreaterThan(index003);
    expect(index005).toBeGreaterThan(index004);

    expect(text).toContain("Hard dependency outage");
    expect(text).toContain("Downstream latency / timeout degradation");
    expect(text).toContain("Resource pressure / saturation");

    guard.assertClean();
  });

  test("REAL-INC-005's wrong mechanism failure remains fully visible, never softened into a success", async ({ page }) => {
    await page.goto("/incidents?view=fault-classes");
    const panel = page.locator("#incidents-panel-fault-classes");

    await expect(panel.getByText("Cache Layer Failure / Thundering Herd")).toBeVisible();
    await expect(panel.getByText(/Cited a search that returned zero matches/i)).toBeVisible();
    await expect(panel.getByText("Unsupported", { exact: true }).first()).toBeVisible();
    await expect(panel.getByText("Structurally grounded").first()).toBeVisible();
  });
});

test.describe("Incidents: invalid view state", () => {
  test.beforeEach(async ({ page }) => {
    await mockLiveIncidentsEmpty(page);
  });

  test("?view=not-real fails gracefully to All Incidents with no console errors", async ({ page }) => {
    const guard = installConsoleGuard(page);
    await page.goto("/incidents?view=not-real");

    await expect(page.getByRole("tab", { name: "All Incidents" })).toHaveAttribute("aria-selected", "true");
    for (const incidentId of ALL_FIVE_IDS) {
      await expect(page.getByText(incidentId, { exact: false }).first()).toBeVisible();
    }

    guard.assertClean();
  });
});

test.describe("Incidents: reduced motion", () => {
  test.beforeEach(async ({ page }) => {
    await mockLiveIncidentsEmpty(page);
    await page.emulateMedia({ reducedMotion: "reduce" });
  });

  test("switching between the three views remains fully functional", async ({ page }) => {
    await page.goto("/incidents");
    // Wait for the initial view's real content before interacting, so the
    // click below lands after hydration has settled rather than racing it.
    await expect(page.getByText("REAL-INC-001", { exact: false }).first()).toBeVisible();

    const evolutionTab = page.getByRole("tab", { name: "Engineering Evolution" });
    await evolutionTab.click();
    await expect(evolutionTab).toHaveAttribute("aria-selected", "true");
    await expect(page).toHaveURL(/\?view=engineering-evolution$/);
    await expect(page.locator("#incidents-panel-engineering-evolution")).toBeVisible();

    const faultClassesTab = page.getByRole("tab", { name: "Fault Classes" });
    await faultClassesTab.click();
    await expect(faultClassesTab).toHaveAttribute("aria-selected", "true");
    await expect(page.locator("#incidents-panel-fault-classes")).toBeVisible();
  });
});
