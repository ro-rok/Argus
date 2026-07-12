import { test, expect } from "@playwright/test";

/**
 * M10.10 LIVE-E2E-001: real browser to backend success path. Deliberately
 * separate from `live-investigation.spec.ts` (which mocks every backend
 * response by design, per M10.8). This spec makes zero network mocks: it
 * submits a real alert to a real, already-running FastAPI backend plus ARQ
 * worker (started manually outside Playwright for this run, real Mongo
 * Atlas, real cloud Redis, real Groq/OpenAI), watches the real SSE stream,
 * approves through the real backend, and reloads to confirm durable
 * reconstruction. Not part of the default deterministic suite; it requires
 * a real backend/worker pair already running and is a manual release gate,
 * not a CI check (see M10.10 report for exact run evidence).
 */
test.describe("Real live infra success path", () => {
  test.setTimeout(10 * 60 * 1000);

  test("submits a real alert, observes real SSE, approves, completes, and reloads to the same durable state", async ({ page }) => {
    const runSuffix = `${Date.now()}`;
    const incidentId = `INC-M10-10-LIVE-${runSuffix}`;
    // This run's real incident id must reach the M10.10 report through the
    // test runner's own stdout.
    console.log(`[live-e2e-success] incident_id=${incidentId}`);

    const consoleErrors: string[] = [];
    page.on("console", (message) => {
      if (message.type() === "error") consoleErrors.push(message.text());
    });

    await page.goto("/investigate");
    await page.getByLabel(/Service/).fill("checkout-service");
    await page.getByLabel(/Alert text/).fill(
      "PagerDuty P1: checkout-service 5xx rate above threshold (M10.10 real live E2E success proof)",
    );
    await page.getByLabel(/Symptoms/).fill(
      "5xx error rate on POST /checkout jumped from ~0.3% to ~12%\nStarted shortly after a recent deploy",
    );
    await page.getByText("Advanced (optional)").click();
    await page.getByPlaceholder("INC-2026-0711-01").fill(incidentId);

    await page.getByRole("button", { name: "Start investigation", exact: true }).click();

    await page.waitForURL(`**/investigate/${incidentId}`, { timeout: 30_000 });

    await expect(page.locator("h1")).toHaveCount(1, { timeout: 30_000 });
    await expect(page.getByText(incidentId).first()).toBeVisible({ timeout: 30_000 });

    // Real SSE-driven progress: at least one timeline entry must appear
    // from the real durable event stream before we wait for approval.
    await expect(page.getByRole("list", { name: "Investigation timeline" }).getByRole("listitem").first()).toBeVisible({
      timeout: 60_000,
    });

    // Real investigation reaching the real human-approval boundary. This is
    // the slow step (real multi-round Groq tool-calling); give it a long
    // real-world budget rather than a synthetic one.
    const approveButton = page.getByRole("button", { name: "Approve" });
    await expect(approveButton).toBeVisible({ timeout: 8 * 60 * 1000 });

    await approveButton.click();
    await expect(page.getByText(/Decision: approved/).first()).toBeVisible({ timeout: 30_000 });

    // Real checkpoint resume + terminal completion through the real SSE
    // stream, not a fabricated client-side transition.
    await expect(page.getByText("Completed", { exact: true }).first()).toBeVisible({ timeout: 3 * 60 * 1000 });

    // Reload: durable reconstruction from Mongo, not browser memory.
    await page.reload();
    await expect(page.locator("h1")).toHaveCount(1, { timeout: 30_000 });
    await expect(page.getByText(incidentId).first()).toBeVisible({ timeout: 30_000 });
    await expect(page.getByText("Completed", { exact: true }).first()).toBeVisible({ timeout: 30_000 });

    const seriousConsoleErrors = consoleErrors.filter((text) => !text.includes("Failed to load resource"));
    expect(seriousConsoleErrors, `Unexpected console errors: ${seriousConsoleErrors.join("; ")}`).toEqual([]);

    const incidentResponse = await page.request.get(`/api/argus/incidents/${incidentId}`);
    const incidentBody = await incidentResponse.json();
    const eventsResponse = await page.request.get(`/api/argus/incidents/${incidentId}/events`, {
      headers: { Accept: "text/event-stream" },
    });
    const eventsBody = await eventsResponse.text();
    const sequences = [...eventsBody.matchAll(/"sequence":\s*(\d+)/g)].map((match) => Number(match[1]));
    // Real-run evidence for the M10.10 report.
    console.log(
      `[live-e2e-success] thread_id=${incidentBody.thread_id} status=${incidentBody.status} ` +
        `event_count=${sequences.length} first_sequence=${sequences[0]} last_sequence=${sequences[sequences.length - 1]}`,
    );
  });
});
