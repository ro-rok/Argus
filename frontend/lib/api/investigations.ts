/**
 * M10.2 Phase C: the ONE investigation API layer. No component fetches
 * directly -- every call to the backend (via the same-origin proxy routes
 * in `app/api/argus/*`, see `lib/api/proxy.ts` for why) goes through a
 * typed function here with shared error handling. `lib/hooks/use-
 * investigation*.ts` wraps these in React Query.
 */

import type { IncidentRecordDTO } from "@/lib/investigation/incident-types";

export class InvestigationApiError extends Error {
  constructor(
    message: string,
    public readonly status: number,
    public readonly detail?: string,
  ) {
    super(message);
    this.name = "InvestigationApiError";
  }
}

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(path, { ...init, cache: "no-store" });
  } catch {
    throw new InvestigationApiError("Network request failed.", 0);
  }
  if (!response.ok) {
    let detail: string | undefined;
    try {
      const body = await response.json();
      detail = typeof body?.detail === "string" ? body.detail : undefined;
    } catch {
      // Response body wasn't JSON -- detail stays undefined, never guessed.
    }
    throw new InvestigationApiError(detail ?? `Request failed with status ${response.status}.`, response.status, detail);
  }
  return (await response.json()) as T;
}

export async function listIncidents(): Promise<IncidentRecordDTO[]> {
  return requestJson<IncidentRecordDTO[]>("/api/argus/incidents");
}

export async function getIncident(incidentId: string): Promise<IncidentRecordDTO> {
  return requestJson<IncidentRecordDTO>(`/api/argus/incidents/${encodeURIComponent(incidentId)}`);
}

export interface StartInvestigationRequest {
  alert_text: string;
  service: string;
  symptoms: string[];
  incident_id?: string;
}

export interface StartInvestigationResponse {
  incident_id: string;
  status: string;
}

export async function startInvestigation(request: StartInvestigationRequest): Promise<StartInvestigationResponse> {
  return requestJson<StartInvestigationResponse>("/api/argus/alerts/ingest", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(request),
  });
}

export async function approveIncident(incidentId: string, decision: "approved" | "rejected", reason: string): Promise<IncidentRecordDTO> {
  return requestJson<IncidentRecordDTO>(`/api/argus/incidents/${encodeURIComponent(incidentId)}/approve`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ decision, reason }),
  });
}

/** Same-origin URL for the resumable SSE event stream -- passed to
 * `EventSource`, never fetched with `fetch()` (see
 * `lib/investigation/event-stream.ts`). */
export function investigationEventStreamUrl(incidentId: string, afterSequence?: number): string {
  const url = new URL(`/api/argus/incidents/${encodeURIComponent(incidentId)}/events`, "http://localhost");
  if (afterSequence !== undefined) {
    url.searchParams.set("after_sequence", String(afterSequence));
  }
  return `${url.pathname}${url.search}`;
}
