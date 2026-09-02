import { test, expect } from "@playwright/test";
import { installConsoleGuard } from "./utils/console-guard";
import {
  buildMockEvent,
  buildMockIncidentSnapshot,
  buildSseBody,
  mockApprove,
  mockIncidentAndStream,
  type IncidentSnapshotHolder,
} from "./utils/live-investigation-mocks";

/**
 * M10.8: the live Theater (`/investigate/{incidentId}`, which routes
 * straight to `LiveInvestigationTheater`, never through the showcase
 * manifest lookup) exercised against real contract-shaped SSE frames and
 * proxy responses. Every event/status value used below is a real one from
 * `backend/app/domain/events.py` and `InvestigationService`, never
 * invented. No spec here requires a live Groq/MongoDB/Redis/ARQ backend.
 */
test.describe("Live investigation Theater", () => {
  test("a running investigation renders the real named-event timeline, current node, and evidence, tolerating a duplicate frame and a sequence gap", async ({ page }) => {
    const guard = installConsoleGuard(page);
    const incidentId = "INC-E2E-RUNNING";
    const started = buildMockEvent({ event_type: "investigation.started", sequence: 1, incident_id: incidentId, node_name: null });
    const nodeStarted = buildMockEvent({ event_type: "node.started", sequence: 2, incident_id: incidentId, node_name: "gather_evidence" });
    const evidence = buildMockEvent({
      event_type: "evidence.recorded",
      sequence: 3,
      incident_id: incidentId,
      node_name: "gather_evidence",
      payload: { evidence_id: `incident:${incidentId}:tool:query_metrics:obs-0`, evidence_kind: "tool", source_name: "query_metrics", status: "ok", safe_summary: "Error rate elevated." },
    });
    // Sequence 4 is deliberately skipped (a valid, tolerated gap), and
    // sequence 5 is delivered twice (at-least-once redelivery) to prove
    // the real SSE dedup/gap contract, not a fabricated one.
    const nodeCompleted = buildMockEvent({ event_type: "node.completed", sequence: 5, incident_id: incidentId, node_name: "gather_evidence", payload: { round: 1 } });

    await mockIncidentAndStream(page, incidentId, {
      snapshot: { snapshot: buildMockIncidentSnapshot({ incident_id: incidentId, status: "investigating" }) },
      sseBody: buildSseBody([started, nodeStarted, evidence, nodeCompleted, nodeCompleted]),
    });

    await page.goto(`/investigate/${incidentId}`);

    await expect(page.locator("h1")).toHaveCount(1);
    // exact:true, since the evidence id below literally contains the incident
    // id "INC-E2E-RUNNING", which otherwise substring-matches "Running".
    await expect(page.getByText("Running", { exact: true })).toBeVisible();
    await expect(page.getByRole("list", { name: "Investigation timeline" }).getByRole("listitem")).toHaveCount(4);
    await expect(page.getByText("Evidence (1)")).toBeVisible();

    guard.assertClean();
  });

  test("a pending approval gate shows the real proposed action and lets the user approve exactly once", async ({ page }) => {
    const guard = installConsoleGuard(page);
    const incidentId = "INC-E2E-APPROVE";
    const requiredEvent = buildMockEvent({
      event_type: "approval.required",
      sequence: 1,
      incident_id: incidentId,
      node_name: null,
      payload: { hypothesis_excerpt: "Deploy v2.14.0 introduced a promo-code regression.", proposed_action: { type: "rollback_deploy", target: "checkout-service" } },
    });

    const holder: IncidentSnapshotHolder = {
      snapshot: buildMockIncidentSnapshot({
        incident_id: incidentId,
        status: "pending_approval",
        interrupt: { hypothesis: "Deploy v2.14.0 introduced a promo-code regression.", proposed_action: { type: "rollback_deploy", target: "checkout-service" } },
      }),
    };
    await mockIncidentAndStream(page, incidentId, { snapshot: holder, sseBody: buildSseBody([requiredEvent]) });

    const receivedRequests: { decision: string; reason: string }[] = [];
    await mockApprove(
      page,
      incidentId,
      holder,
      (decision) => buildMockIncidentSnapshot({ incident_id: incidentId, status: "completed", approval_decision: decision, resolution_status: "verified_resolution", trust_level: "high" }),
      (body) => receivedRequests.push(body),
    );

    await page.goto(`/investigate/${incidentId}`);
    await expect(page.getByText("rollback_deploy")).toBeVisible();

    await page.getByRole("button", { name: "Approve" }).click();

    await expect(page.getByText(/Decision: approved/)).toBeVisible();
    // Real proof of "exactly once": once resolved, the Approve/Reject
    // controls are gone entirely (`ApprovalPanel` only renders them while
    // `pendingDecision` is true), so there is no longer a second control
    // to click at all: both the client-side guard and this structural
    // disappearance are what "exactly once" means here.
    await expect(page.getByRole("button", { name: "Approve" })).toHaveCount(0);
    expect(receivedRequests).toHaveLength(1);
    expect(receivedRequests[0].decision).toBe("approved");

    guard.assertClean();
  });

  test("rejection sends the real decision=rejected payload and shows the resolved decision honestly", async ({ page }) => {
    const guard = installConsoleGuard(page);
    const incidentId = "INC-E2E-REJECT";
    const requiredEvent = buildMockEvent({
      event_type: "approval.required",
      sequence: 1,
      incident_id: incidentId,
      node_name: null,
      payload: { hypothesis_excerpt: "Vendor outage suspected.", proposed_action: { type: "failover_region" } },
    });

    const holder: IncidentSnapshotHolder = {
      snapshot: buildMockIncidentSnapshot({ incident_id: incidentId, status: "pending_approval", interrupt: { hypothesis: "Vendor outage suspected.", proposed_action: { type: "failover_region" } } }),
    };
    await mockIncidentAndStream(page, incidentId, { snapshot: holder, sseBody: buildSseBody([requiredEvent]) });

    const receivedRequests: { decision: string; reason: string }[] = [];
    await mockApprove(
      page,
      incidentId,
      holder,
      (decision) => buildMockIncidentSnapshot({ incident_id: incidentId, status: "completed", approval_decision: decision, execution_result: { status: "skipped" } }),
      (body) => receivedRequests.push(body),
    );

    await page.goto(`/investigate/${incidentId}`);
    await page.getByRole("button", { name: "Reject" }).click();

    await expect(page.getByText(/Decision: rejected/)).toBeVisible();
    expect(receivedRequests).toHaveLength(1);
    expect(receivedRequests[0].decision).toBe("rejected");

    guard.assertClean();
  });

  test("a completed investigation shows an honest terminal outcome", async ({ page }) => {
    const guard = installConsoleGuard(page);
    const incidentId = "INC-E2E-COMPLETED";
    const completedEvent = buildMockEvent({
      event_type: "investigation.completed",
      sequence: 1,
      incident_id: incidentId,
      node_name: null,
      payload: { final_status: "completed", resolution_status: "verified_resolution", trust_level: "high" },
    });

    await mockIncidentAndStream(page, incidentId, {
      snapshot: {
        snapshot: buildMockIncidentSnapshot({ incident_id: incidentId, status: "completed", resolution_status: "verified_resolution", trust_level: "high", postmortem: "Rolled back the offending deploy." }),
      },
      sseBody: buildSseBody([completedEvent]),
    });

    await page.goto(`/investigate/${incidentId}`);

    await expect(page.getByText("Completed", { exact: true })).toBeVisible();
    await expect(page.getByText("verified_resolution")).toBeVisible();

    guard.assertClean();
  });

  test("a historical live cursor shows its projected lifecycle while current transport status remains separately labelled", async ({ page }) => {
    const guard = installConsoleGuard(page);
    const incidentId = "INC-E2E-HISTORICAL";
    const events = [
      buildMockEvent({ event_type: "investigation.started", sequence: 1, incident_id: incidentId, node_name: null }),
      buildMockEvent({ event_type: "node.started", sequence: 2, incident_id: incidentId, node_name: "triage" }),
      buildMockEvent({ event_type: "investigation.completed", sequence: 3, incident_id: incidentId, node_name: null, payload: { final_status: "completed" } }),
    ];

    await mockIncidentAndStream(page, incidentId, {
      snapshot: { snapshot: buildMockIncidentSnapshot({ incident_id: incidentId, status: "completed" }) },
      sseBody: buildSseBody(events),
    });

    await page.goto(`/investigate/${incidentId}`);
    await expect(page.locator("header").getByText("Completed", { exact: true })).toBeVisible();

    await page.getByRole("list", { name: "Investigation timeline" }).getByRole("listitem").first().click();
    await expect(page.locator("header").getByText("Historical investigation state")).toBeVisible();
    await expect(page.locator("header").getByText("Starting", { exact: true })).toBeVisible();
    // The terminal SSE event closes its EventSource by contract. Its current
    // transport state remains visible, but is clearly separate from the
    // historical "Starting" lifecycle above.
    await expect(page.locator("header").getByText("Connection: Stream closed")).toBeVisible();
    await expect(page.locator("header").getByText("Completed", { exact: true })).toHaveCount(0);

    await page.getByRole("button", { name: "Jump to latest" }).click();
    await expect(page.locator("header").getByText("Completed", { exact: true })).toBeVisible();

    guard.assertClean();
  });

  test("a failed investigation surfaces the real bounded failure reason, not a generic message", async ({ page }) => {
    const guard = installConsoleGuard(page);
    const incidentId = "INC-E2E-FAILED";
    const failedEvent = buildMockEvent({
      event_type: "investigation.failed",
      sequence: 1,
      incident_id: incidentId,
      node_name: null,
      payload: { safe_failure_reason: "investigation_failed" },
    });

    await mockIncidentAndStream(page, incidentId, {
      snapshot: { snapshot: buildMockIncidentSnapshot({ incident_id: incidentId, status: "failed", execution_result: { status: "failed", reason: "investigation_failed" } }) },
      sseBody: buildSseBody([failedEvent]),
    });

    await page.goto(`/investigate/${incidentId}`);

    // Scoped to the header: the timeline also renders its own "Failed"
    // status badge for the investigation.failed entry itself, a second,
    // equally correct occurrence of the same real status, not a bug.
    await expect(page.locator("header").getByText("Failed", { exact: true })).toBeVisible();
    await expect(page.getByText("Why it stopped")).toBeVisible();
    // The same real, bounded reason text legitimately appears twice: once
    // in the timeline entry summary, once in the Outcome panel's "Why it
    // stopped" block this milestone added; both are honest, so this
    // only needs to confirm at least one is visible, not disambiguate.
    await expect(page.getByText("investigation_failed").first()).toBeVisible();

    guard.assertClean();
  });

  test("an escalated investigation surfaces the real bounded escalation reason", async ({ page }) => {
    const guard = installConsoleGuard(page);
    const incidentId = "INC-E2E-ESCALATED";
    const escalatedEvent = buildMockEvent({
      event_type: "investigation.escalated",
      sequence: 1,
      incident_id: incidentId,
      node_name: null,
      payload: { reason: "Confidence remained below the escalation threshold after three evidence rounds." },
    });

    await mockIncidentAndStream(page, incidentId, {
      snapshot: { snapshot: buildMockIncidentSnapshot({ incident_id: incidentId, status: "escalated" }) },
      sseBody: buildSseBody([escalatedEvent]),
    });

    await page.goto(`/investigate/${incidentId}`);

    await expect(page.getByText("Escalated", { exact: true })).toBeVisible();
    await expect(page.getByText(/Confidence remained below the escalation threshold/).first()).toBeVisible();

    guard.assertClean();
  });

  test("an unknown incident id shows an honest not-found state, never a fabricated investigation", async ({ page }) => {
    const incidentId = "INC-E2E-MISSING";
    await page.route(`**/api/argus/incidents/${incidentId}`, async (route) => {
      await route.fulfill({ status: 404, contentType: "application/json", body: JSON.stringify({ detail: "Incident not found" }) });
    });

    await page.goto(`/investigate/${incidentId}`);
    await expect(page.getByText("Investigation not found")).toBeVisible();
    // No console-guard assertClean() here: a real 404 for an unknown
    // incident legitimately logs a "Failed to load resource" browser
    // console message. That is the expected transport-level noise from
    // deliberately requesting a nonexistent resource, not an app bug.
  });

  test("reload reconstructs the same investigation state entirely from durable history, never from browser memory", async ({ page }) => {
    const guard = installConsoleGuard(page);
    const incidentId = "INC-E2E-RELOAD";
    const events = [
      buildMockEvent({ event_type: "investigation.started", sequence: 1, incident_id: incidentId, node_name: null }),
      buildMockEvent({ event_type: "node.completed", sequence: 2, incident_id: incidentId, node_name: "triage", payload: { round: 1 } }),
    ];
    await mockIncidentAndStream(page, incidentId, {
      snapshot: { snapshot: buildMockIncidentSnapshot({ incident_id: incidentId, status: "investigating" }) },
      sseBody: buildSseBody(events),
    });

    await page.goto(`/investigate/${incidentId}`);
    await expect(page.getByRole("list", { name: "Investigation timeline" }).getByRole("listitem")).toHaveCount(2);

    await page.reload();
    await expect(page.getByRole("list", { name: "Investigation timeline" }).getByRole("listitem")).toHaveCount(2);

    guard.assertClean();
  });

  test("reconnects and resumes after a dropped SSE connection", async ({ page }) => {
    const incidentId = "INC-E2E-RECONNECT";
    const events = [buildMockEvent({ event_type: "investigation.started", sequence: 1, incident_id: incidentId, node_name: null })];
    await page.route(`**/api/argus/incidents/${incidentId}`, async (route) => {
      await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(buildMockIncidentSnapshot({ incident_id: incidentId, status: "investigating" })) });
    });

    let streamAttempts = 0;
    await page.route(`**/api/argus/incidents/${incidentId}/events**`, async (route) => {
      streamAttempts += 1;
      if (streamAttempts === 1) {
        await route.abort("connectionreset");
        return;
      }
      await route.fulfill({ status: 200, contentType: "text/event-stream", body: buildSseBody(events) });
    });

    await page.goto(`/investigate/${incidentId}`);
    // The browser's native EventSource retries automatically on a dropped
    // connection; this only waits for that real behavior, it does not
    // trigger a second connection attempt itself. No console-guard here:
    // the deliberately aborted first connection legitimately logs a real
    // net::ERR_CONNECTION_RESET browser console message.
    await expect(page.getByRole("list", { name: "Investigation timeline" }).getByRole("listitem")).toHaveCount(1, { timeout: 15_000 });
    expect(streamAttempts).toBeGreaterThanOrEqual(2);
  });

  test("two tabs observing the same investigation converge through durable state after an approval in one tab, without a manual refresh in the other", async ({ context }) => {
    const incidentId = "INC-E2E-MULTITAB";
    const holder: IncidentSnapshotHolder = {
      snapshot: buildMockIncidentSnapshot({
        incident_id: incidentId,
        status: "pending_approval",
        interrupt: { hypothesis: "Vendor outage suspected.", proposed_action: { type: "failover_region" } },
      }),
    };
    const requiredEvent = buildMockEvent({
      event_type: "approval.required",
      sequence: 1,
      incident_id: incidentId,
      node_name: null,
      payload: { hypothesis_excerpt: "Vendor outage suspected.", proposed_action: { type: "failover_region" } },
    });

    // Routes registered on the BROWSER CONTEXT (not a single page) so both
    // tabs share the same mutable holder: this is what actually proves
    // convergence through durable state, not through any client-local
    // cache shared between the two page objects (there is none).
    await context.route(`**/api/argus/incidents/${incidentId}`, async (route) => {
      await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(holder.snapshot) });
    });
    await context.route(`**/api/argus/incidents/${incidentId}/events**`, async (route) => {
      await route.fulfill({ status: 200, contentType: "text/event-stream", body: buildSseBody([requiredEvent]) });
    });
    await context.route(`**/api/argus/incidents/${incidentId}/approve`, async (route) => {
      const body = route.request().postDataJSON() as { decision: string };
      holder.snapshot = buildMockIncidentSnapshot({ incident_id: incidentId, status: "completed", approval_decision: body.decision });
      await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(holder.snapshot) });
    });

    const tabA = await context.newPage();
    const tabB = await context.newPage();
    await tabA.goto(`/investigate/${incidentId}`);
    await tabB.goto(`/investigate/${incidentId}`);

    await expect(tabA.getByRole("button", { name: "Approve" })).toBeVisible();
    await expect(tabB.getByRole("button", { name: "Approve" })).toBeVisible();

    await tabA.getByRole("button", { name: "Approve" }).click();
    await expect(tabA.getByText(/Decision: approved/)).toBeVisible();

    // Tab B never touches the approve endpoint; it only learns the outcome
    // through its own periodic snapshot poll (`use-incident.ts`) reading
    // the same durable state tab A just wrote.
    await expect(tabB.getByText(/Decision: approved/)).toBeVisible({ timeout: 10_000 });
  });
});
