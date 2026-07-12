/**
 * M10.2: TypeScript mirror of the backend's `ARGUS_INVESTIGATION_EVENT_V1`
 * wire contract (`backend/app/domain/events.py`). This file types the
 * envelope only -- it does not reinterpret or extend backend semantics.
 * Any field/type here that drifts from the backend model is a bug in this
 * file, not an intentional frontend extension.
 *
 * The closed 15-value event-type vocabulary and the four-value producer
 * taxonomy are copied verbatim (including field ordering/naming) from
 * `backend/app/domain/events.py` so the two can be diffed by eye.
 */

export const INVESTIGATION_EVENT_SCHEMA_VERSION = "ARGUS_INVESTIGATION_EVENT_V1" as const;

export const INVESTIGATION_EVENT_TYPES = [
  "investigation.started",
  "node.started",
  "node.completed",
  "node.failed",
  "node.skipped",
  "tool.call.started",
  "tool.call.completed",
  "tool.call.failed",
  "tool.call.rejected",
  "evidence.recorded",
  "approval.required",
  "approval.resolved",
  "investigation.completed",
  "investigation.failed",
  "investigation.escalated",
] as const;

export type InvestigationEventType = (typeof INVESTIGATION_EVENT_TYPES)[number];

const EVENT_TYPE_SET: ReadonlySet<string> = new Set(INVESTIGATION_EVENT_TYPES);

export function isKnownInvestigationEventType(value: string): value is InvestigationEventType {
  return EVENT_TYPE_SET.has(value);
}

export const EVENT_PRODUCERS = ["api", "worker", "graph", "tool-runtime"] as const;
export type EventProducer = (typeof EVENT_PRODUCERS)[number];

/** Mirrors `app.domain.events.InvestigationEvent`. `payload` is
 * intentionally `Record<string, unknown>` -- its shape is event-type-
 * specific and bounded/truncated server-side (see
 * `backend/app/agent/investigation/event_payloads.py`); this module never
 * assumes a payload key exists. */
export interface InvestigationEvent {
  schema_version: typeof INVESTIGATION_EVENT_SCHEMA_VERSION;
  event_id: string;
  incident_id: string;
  sequence: number;
  event_type: InvestigationEventType;
  occurred_at: string;
  producer: EventProducer;
  node_name: string | null;
  payload: Record<string, unknown>;
}

/** Runtime shape guard -- the SSE/JSON transport is untrusted input from
 * the frontend's perspective, even though the backend validates it too.
 * Rejects (does not throw) anything that isn't at minimum a well-formed
 * envelope with a known event_type AND the exact expected
 * `schema_version`; the caller decides what "reject" means (drop + log,
 * never crash the reducer). A mismatched schema_version fails closed here
 * rather than being silently coerced into V1 handling: this milestone's
 * contract is that an unsupported event schema is dropped, not guessed at
 * (M10.10 Phase 14). */
export function isInvestigationEvent(value: unknown): value is InvestigationEvent {
  if (typeof value !== "object" || value === null) return false;
  const record = value as Record<string, unknown>;
  return (
    record.schema_version === INVESTIGATION_EVENT_SCHEMA_VERSION &&
    typeof record.event_id === "string" &&
    record.event_id.length > 0 &&
    typeof record.incident_id === "string" &&
    record.incident_id.length > 0 &&
    typeof record.sequence === "number" &&
    record.sequence > 0 &&
    typeof record.event_type === "string" &&
    isKnownInvestigationEventType(record.event_type) &&
    typeof record.occurred_at === "string" &&
    typeof record.producer === "string" &&
    (EVENT_PRODUCERS as readonly string[]).includes(record.producer) &&
    (record.node_name === null || typeof record.node_name === "string") &&
    typeof record.payload === "object" &&
    record.payload !== null
  );
}

/** The real, fixed 14-node graph order (`backend/app/agent/investigation/
 * graph.py`'s `add_node()`/`add_edge()` wiring, read directly, not
 * inferred). `gather_evidence` may recur (evidence-gathering loop, up to 3
 * rounds via `route_after_confidence`); `define_recovery_criteria` and
 * `human_approval` are conditionally skipped branches
 * (`route_after_action_proposal`/`route_after_recovery_criteria`), which is
 * exactly why `node.skipped` exists as an event type. This ordering is
 * display/sequencing metadata only -- it is never used to fabricate a node
 * that has no corresponding event. */
export const INVESTIGATION_GRAPH_NODE_ORDER = [
  "triage",
  "retrieve_context",
  "plan_investigation",
  "gather_evidence",
  "hypothesis_generator",
  "evidence_validator",
  "confidence_scorer",
  "propose_action",
  "define_recovery_criteria",
  "human_approval",
  "execute_report",
  "verify_recovery",
  "draft_postmortem",
  "update_knowledge_base",
] as const;

export type InvestigationGraphNodeName = (typeof INVESTIGATION_GRAPH_NODE_ORDER)[number];
