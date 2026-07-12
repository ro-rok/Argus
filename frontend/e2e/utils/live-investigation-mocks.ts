import type { Page, Route } from "@playwright/test";

/**
 * M10.8: real, contract-shaped mocks for the live investigation flow. Every
 * frame this builds mirrors the actual backend wire format exactly:
 * `backend/app/api/routes/events.py::format_sse_event()` writes
 * `id: <sequence>`, `event: <event_type>`, `data: <json envelope>`, and the
 * proxy routes under `app/api/argus/*` forward status/body verbatim (see
 * `lib/api/proxy.ts`). No spec here invents a different protocol; it only
 * supplies the bytes a real backend would have sent.
 */

export interface MockInvestigationEvent {
  event_type: string;
  sequence: number;
  node_name?: string | null;
  producer?: string;
  payload?: Record<string, unknown>;
  event_id?: string;
  incident_id?: string;
  occurred_at?: string;
}

export function buildMockEvent(overrides: MockInvestigationEvent) {
  const incidentId = overrides.incident_id ?? "INC-E2E-1";
  return {
    schema_version: "ARGUS_INVESTIGATION_EVENT_V1",
    event_id: overrides.event_id ?? `incident:${incidentId}:event:${overrides.sequence}`,
    incident_id: incidentId,
    occurred_at: overrides.occurred_at ?? "2026-07-11T00:00:00Z",
    producer: overrides.producer ?? "worker",
    node_name: overrides.node_name ?? null,
    payload: overrides.payload ?? {},
    sequence: overrides.sequence,
    event_type: overrides.event_type,
  };
}

/** Byte-for-byte the same frame shape `format_sse_event()` writes: the SSE
 * `id:` field carries the bare sequence integer (what the browser echoes
 * back as `Last-Event-ID` on reconnect), never the string `event_id`. */
export function buildSseBody(events: ReturnType<typeof buildMockEvent>[]): string {
  return events
    .map((event) => `id: ${event.sequence}\nevent: ${event.event_type}\ndata: ${JSON.stringify(event)}\n\n`)
    .join("");
}

export interface MockIncidentSnapshotOverrides {
  incident_id?: string;
  status?: string;
  service?: string;
  alert_text?: string;
  interrupt?: Record<string, unknown> | null;
  approval_decision?: string;
  execution_result?: Record<string, unknown>;
  resolution_status?: string;
  trust_level?: string;
  postmortem?: string;
  hypothesis?: string;
  confidence?: number;
}

export function buildMockIncidentSnapshot(overrides: MockIncidentSnapshotOverrides = {}) {
  const incidentId = overrides.incident_id ?? "INC-E2E-1";
  return {
    incident_id: incidentId,
    alert_text: overrides.alert_text ?? "PagerDuty P1: checkout-service 5xx rate above threshold",
    service: overrides.service ?? "checkout-service",
    symptoms: ["5xx rate above threshold"],
    thread_id: `incident-${incidentId}`,
    status: overrides.status ?? "queued",
    severity: "",
    hypothesis: overrides.hypothesis ?? "",
    confidence: overrides.confidence ?? 0,
    confidence_components: {},
    supported_claims: [],
    contradicted_claims: [],
    missing_evidence: [],
    evidence: [],
    evidence_rounds: 0,
    proposed_action: {},
    recovery_criteria: {},
    approval_decision: overrides.approval_decision ?? "",
    execution_result: overrides.execution_result ?? {},
    recovery_check_result: {},
    resolution_status: overrides.resolution_status ?? "unresolved",
    trust_level: overrides.trust_level ?? "untrusted",
    postmortem: overrides.postmortem ?? "",
    kb_doc_id: "",
    state: {},
    interrupt: overrides.interrupt ?? null,
    created_at: "2026-07-11T00:00:00Z",
    updated_at: "2026-07-11T00:00:00Z",
  };
}

export type IncidentSnapshot = ReturnType<typeof buildMockIncidentSnapshot>;

/** A mutable holder so the GET route always serves the CURRENT snapshot,
 * not a value frozen at setup time. This matters because
 * `useApproveIncident`'s real `onSuccess` calls `invalidateQueries()` after
 * `setQueryData()` (see `lib/hooks/use-approve-incident.ts`), which
 * triggers a genuine refetch: a static mock would serve stale
 * pre-approval data back to that refetch and silently clobber the just
 * approved state, exactly the kind of bug this holder exists to avoid. */
export interface IncidentSnapshotHolder {
  snapshot: IncidentSnapshot;
}

/** Registers the same-origin proxy routes a live investigation touches:
 * `GET .../incidents/{id}` (snapshot polling, `use-incident.ts`) and
 * `GET .../incidents/{id}/events` (the SSE stream). Kept separate from
 * `mockApprove`/`mockIngest` below so each spec only wires what it needs. */
export async function mockIncidentAndStream(
  page: Page,
  incidentId: string,
  options: { snapshot: IncidentSnapshotHolder; sseBody: string },
) {
  await page.route(`**/api/argus/incidents/${incidentId}`, async (route: Route) => {
    await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(options.snapshot.snapshot) });
  });
  await page.route(`**/api/argus/incidents/${incidentId}/events**`, async (route: Route) => {
    await route.fulfill({ status: 200, contentType: "text/event-stream", body: options.sseBody });
  });
}

/** Fulfills the real approve endpoint and writes the response into `holder`
 * so a subsequent GET (including the real app's post-approval
 * `invalidateQueries()` refetch) serves consistent, durable state instead
 * of stale pre-approval data. `onRequest`, if supplied, receives the real
 * parsed request body for out-of-handler assertions; assertions must
 * never live inside the route callback itself, since a thrown `expect()`
 * there does not fail the test the way a normal assertion does. */
export async function mockApprove(
  page: Page,
  incidentId: string,
  holder: IncidentSnapshotHolder,
  buildResponse: (decision: string, reason: string) => IncidentSnapshot,
  onRequest?: (body: { decision: string; reason: string }) => void,
) {
  await page.route(`**/api/argus/incidents/${incidentId}/approve`, async (route: Route) => {
    const body = route.request().postDataJSON() as { decision: string; reason: string };
    onRequest?.(body);
    const response = buildResponse(body.decision, body.reason);
    holder.snapshot = response;
    await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(response) });
  });
}

export async function mockIngest(page: Page, response: { incident_id: string; status: string } | { status: number; detail: string }) {
  await page.route("**/api/argus/alerts/ingest", async (route: Route) => {
    if ("detail" in response) {
      await route.fulfill({ status: response.status, contentType: "application/json", body: JSON.stringify({ detail: response.detail }) });
      return;
    }
    await route.fulfill({ status: 202, contentType: "application/json", body: JSON.stringify(response) });
  });
}
