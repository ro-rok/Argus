/**
 * M10.2: TypeScript mirror of `incident_to_dict()`
 * (`backend/app/services/investigation.py`) -- the exact JSON shape
 * returned by `GET /incidents`, `GET /incidents/{id}`, and
 * `POST /incidents/{id}/approve`. Field names/nullability match the
 * backend dataclass (`IncidentRecord`, `backend/app/repositories/
 * incidents.py`) exactly; this file adds no fields the backend does not
 * already return.
 */

export type IncidentStatus =
  | "queued"
  | "investigating"
  | "pending_approval"
  | "completed"
  | "escalated"
  | "failed"
  | string;

export interface IncidentRecordDTO {
  incident_id: string;
  alert_text: string;
  service: string;
  symptoms: string[];
  thread_id: string;
  status: IncidentStatus;
  severity: string;
  hypothesis: string;
  confidence: number;
  confidence_components: Record<string, unknown>;
  supported_claims: string[];
  contradicted_claims: string[];
  missing_evidence: string[];
  evidence: IncidentEvidenceEntryDTO[];
  evidence_rounds: number;
  proposed_action: Record<string, unknown>;
  recovery_criteria: Record<string, unknown>;
  approval_decision: string;
  execution_result: Record<string, unknown>;
  recovery_check_result: Record<string, unknown>;
  resolution_status: string;
  trust_level: string;
  postmortem: string;
  kb_doc_id: string;
  state: Record<string, unknown>;
  interrupt: IncidentInterruptDTO | null;
  created_at: string;
  updated_at: string;
}

/** Shape of `state["evidence"]` entries (`nodes.py`'s `new_evidence.append(...)`
 * for tool calls, plus `retrieve_context_node`'s retrieval chunks). Not every
 * entry has every field -- tool evidence has `tool`/`args`/`result`, retrieval
 * evidence has `doc_id`/`title`/`score`/`content` instead. Kept as a loose
 * record rather than a discriminated union so a real, unanticipated field
 * shape can never be silently dropped by an overly narrow type. */
export interface IncidentEvidenceEntryDTO {
  evidence_id?: string;
  tool?: string;
  args?: Record<string, unknown>;
  result?: unknown;
  status?: string;
  doc_id?: string;
  title?: string;
  score?: number;
  content?: string;
  [key: string]: unknown;
}

/** Mirrors the `interrupt()` payload built in `human_approval_gate_node`
 * (`nodes.py`), as persisted verbatim (via `jsonable_encoder`) onto
 * `IncidentRecord.interrupt`. */
export interface IncidentInterruptDTO {
  question?: string;
  hypothesis?: string;
  confidence?: number;
  proposed_action?: Record<string, unknown>;
  recovery_criteria?: Record<string, unknown>;
  [key: string]: unknown;
}

export const TERMINAL_INCIDENT_STATUSES: ReadonlySet<string> = new Set(["completed", "escalated", "failed"]);

export function isTerminalIncidentStatus(status: string): boolean {
  return TERMINAL_INCIDENT_STATUSES.has(status);
}
