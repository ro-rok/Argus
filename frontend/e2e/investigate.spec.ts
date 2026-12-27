import { test, expect } from "@playwright/test";
import { installConsoleGuard } from "./utils/console-guard";
import { buildMockIncidentSnapshot, mockIncidentAndStream, mockIngest } from "./utils/live-investigation-mocks";

/**
 * M10.8: the real `/investigate` submission entry point. Every spec here
 * runs against `next dev` with no real backend process (see
 * `playwright.config.ts`), so a submission that is never explicitly
 * intercepted naturally reaches `alerts.ts`'s proxy, which itself cannot
 * reach `localhost:8000` and returns a real 502 "Backend is unreachable."
 * That is exercised deliberately below, not worked around.
 */
test.describe("Investigate: submission form", () => {
  // `/investigate` also lists live investigations (the search panel). With
  // no backend process, that same-origin list call would 502 and log a
  // console error unrelated to the form under test, so it is intercepted
  // with an empty list, the same pattern `incidents-corpus.spec.ts` uses.
  test.beforeEach(async ({ page }) => {
    await page.route("**/api/argus/incidents", async (route) => {
      await route.fulfill({ status: 200, contentType: "application/json", body: "[]" });
    });
  });

  test("loads with a single h1 and only the fields the real backend request schema accepts", async ({ page }) => {
    const guard = installConsoleGuard(page);
    await page.goto("/investigate", { waitUntil: "networkidle" });

    await expect(page.locator("h1")).toHaveCount(1);
    await expect(page.getByPlaceholder("checkout-service", { exact: true })).toBeVisible();
    await expect(page.getByPlaceholder(/PagerDuty P1/)).toBeVisible();
    await expect(page.getByText("Symptoms")).toBeVisible();
    await expect(page.getByText("Advanced (optional)")).toBeVisible();

    guard.assertClean();
  });

  test("blocks submission and shows meaningful inline errors when required fields are empty", async ({ page }) => {
    const guard = installConsoleGuard(page);
    await page.goto("/investigate", { waitUntil: "networkidle" });

    await page.getByRole("button", { name: "Start investigation", exact: true }).click();

    await expect(page.getByText("Service is required.")).toBeVisible();
    await expect(page.getByText("Alert text is required.")).toBeVisible();
    await expect(page).toHaveURL(/\/investigate$/);

    guard.assertClean();
  });

  test("a successful submission redirects to the canonical /investigate/{incidentId} route and shows an honest queued state", async ({ page }) => {
    const guard = installConsoleGuard(page);
    const incidentId = "INC-E2E-QUEUED";
    await mockIngest(page, { incident_id: incidentId, status: "queued" });
    await mockIncidentAndStream(page, incidentId, {
      snapshot: { snapshot: buildMockIncidentSnapshot({ incident_id: incidentId, status: "queued" }) },
      sseBody: "",
    });

    await page.goto("/investigate", { waitUntil: "networkidle" });
    await page.getByPlaceholder("checkout-service", { exact: true }).fill("checkout-service");
    await page.getByPlaceholder(/PagerDuty P1/).fill("5xx rate spike after deploy");
    await page.getByRole("button", { name: "Start investigation", exact: true }).click();

    // Generous timeout: this is the first client-side navigation to the
    // dynamic /investigate/[incidentId] route in this run, and Next.js dev
    // mode compiles routes lazily on first access, which can outlast the
    // default 5s assertion timeout on a cold dev server.
    await expect(page).toHaveURL(`/investigate/${incidentId}`, { timeout: 20_000 });
    await expect(page.getByText("Queued")).toBeVisible();

    guard.assertClean();
  });

  test("a duplicate incident id surfaces the real 409 conflict message, never a related replay, and does not navigate away", async ({ page }) => {
    await mockIngest(page, { status: 409, detail: "Incident 'INC-DUP' already exists" });

    await page.goto("/investigate", { waitUntil: "networkidle" });
    await page.getByPlaceholder("checkout-service", { exact: true }).fill("checkout-service");
    await page.getByPlaceholder(/PagerDuty P1/).fill("duplicate alert");
    await page.getByText("Advanced (optional)").click();
    await page.getByPlaceholder("INC-2026-0711-01").fill("INC-DUP");
    await page.getByRole("button", { name: "Start investigation", exact: true }).click();

    await expect(page.getByText("Incident 'INC-DUP' already exists")).toBeVisible();
    await expect(page).toHaveURL(/\/investigate$/);
    // A 409 is a naming conflict, not a service-level or backend failure:
    // it must never be eligible for a related replay suggestion, even
    // though the typed service ("checkout-service") does have a real
    // corpus match.
    await expect(page.getByText(/Explore a related accepted investigation/)).toHaveCount(0);
    // No guard.assertClean() here: a real 409 response legitimately logs a
    // "Failed to load resource" browser console message, the expected
    // transport-level noise from a deliberately triggered conflict.
  });

  test("a queue-unavailable failure shows an honest message with a related accepted replay for a matching service", async ({ page }) => {
    await mockIngest(page, { status: 503, detail: "Failed to enqueue investigation" });

    await page.goto("/investigate", { waitUntil: "networkidle" });
    // "checkout-service" is a real service shared by REAL-INC-001, 002, and
    // 003 (see each incident's public/showcase/incidents/*/summary.json).
    // `findRelatedReplay` deterministically returns the first manifest-order
    // match, REAL-INC-001, not a "best" or "most similar" one.
    await page.getByPlaceholder("checkout-service", { exact: true }).fill("checkout-service");
    await page.getByPlaceholder(/PagerDuty P1/).fill("queue is down");
    await page.getByRole("button", { name: "Start investigation", exact: true }).click();

    await expect(page.getByText(/investigation queue could not be reached/)).toBeVisible();
    // Generous timeout: unlike the ingest mock, the incident corpus behind
    // this link is real, unmocked static data (manifest plus five
    // summaries), which may still be loading when the mocked submission
    // error resolves first.
    await expect(page.getByRole("link", { name: "REAL-INC-001", exact: true })).toBeVisible({ timeout: 15_000 });
    // No guard.assertClean() here: the real 503 response legitimately logs
    // a "Failed to load resource" browser console message too.
  });

  test("an unmocked submission against no real backend reports an honest backend-unavailable failure, never a fabricated success", async ({ page }) => {
    await page.goto("/investigate", { waitUntil: "networkidle" });
    await page.getByPlaceholder("checkout-service", { exact: true }).fill("checkout-service");
    await page.getByPlaceholder(/PagerDuty P1/).fill("no backend running in this spec");
    await page.getByRole("button", { name: "Start investigation", exact: true }).click();

    // The real, unmocked proxy cannot reach a backend process at all here
    // (see this file's top docstring), a real 502, distinct from the 503
    // "queue could not accept the investigation" case covered above.
    await expect(page.getByText(/Live investigation service could not be reached/)).toBeVisible();
    await expect(page.getByText(/investigation queue could not be reached/)).toHaveCount(0);
    await expect(page).toHaveURL(/\/investigate$/);
    // 502 is service-level unavailability, so a related replay for the
    // exact matching "checkout-service" is eligible here too.
    await expect(page.getByRole("link", { name: "REAL-INC-001", exact: true })).toBeVisible({ timeout: 15_000 });
    // No guard.assertClean() here: the real, unmocked 502 from the proxy
    // (no backend process reachable, see this file's top docstring)
    // legitimately logs a browser console error too.
  });
});
