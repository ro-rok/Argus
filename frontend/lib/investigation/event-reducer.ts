/**
 * M10.2 Phase G: deterministic, pure projection from the real
 * `ARGUS_INVESTIGATION_EVENT_V1` event log onto the canonical
 * `IncidentPresentationProjection`. No side effects, no randomness, no
 * wall-clock reads. `projectFromEvents(events, options)` called twice with
 * the same arguments always returns a deep-equal result -- this is what
 * "replay reconstructs identical investigation state" and "idempotent"
 * mean for this milestone, and is exercised directly in
 * `tests/event-reducer.test.ts`.
 *
 * This reducer NEVER fabricates a node/tool/evidence occurrence that has no
 * corresponding event. A node not yet touched by any event is "pending",
 * not silently omitted and not guessed as "running".
 */

import type { IncidentRecordDTO } from "./incident-types";
import {
  INVESTIGATION_GRAPH_NODE_ORDER,
  type InvestigationEvent,
  type InvestigationEventType,
} from "./event-types";
import {
  available,
  unavailable,
  type ApprovalPresentation,
  type ConfidencePresentation,
  type EvidencePresentation,
  type HypothesisPresentation,
  type IncidentPresentationProjection,
  type LifecycleStatus,
  type Maybe,
  type NodePresentation,
  type NodeStatus,
  type TimelineEntryPresentation,
} from "./projection-types";

export interface ProjectFromEventsOptions {
  /** The current `IncidentRecordDTO` snapshot, supplied ONLY when the
   * caller is projecting the live tip (the latest known state), never when
   * scrubbing to an earlier cursor -- otherwise a past cursor could render
   * fields that only exist in the incident's CURRENT (future-relative)
   * snapshot, silently breaking the "replay reconstructs the state AT THAT
   * POINT" contract. Omitting it is always safe; it only ever narrows an
   * `unavailable` field to `available` or upgrades a bounded excerpt to
   * fuller snapshot data, never removes information derived from events. */
  snapshot?: IncidentRecordDTO;
  incidentId?: string;
}

export function sortAndDedupeEvents(events: InvestigationEvent[]): InvestigationEvent[] {
  const byId = new Map<string, InvestigationEvent>();
  for (const event of events) {
    byId.set(event.event_id, event);
  }
  return Array.from(byId.values()).sort((a, b) => a.sequence - b.sequence);
}

const EVENT_TYPE_LABELS: Record<InvestigationEventType, string> = {
  "investigation.started": "Investigation started",
  "node.started": "Step started",
  "node.completed": "Step completed",
  "node.failed": "Step failed",
  "node.skipped": "Step skipped",
  "tool.call.started": "Tool call started",
  "tool.call.completed": "Tool call completed",
  "tool.call.failed": "Tool call failed",
  "tool.call.rejected": "Tool call rejected",
  "evidence.recorded": "Evidence recorded",
  "approval.required": "Human approval required",
  "approval.resolved": "Human approval resolved",
  "investigation.completed": "Investigation completed",
  "investigation.failed": "Investigation failed",
  "investigation.escalated": "Investigation escalated",
};

function humanizeNodeName(nodeName: string | null): string {
  if (!nodeName) return "";
  return nodeName.replace(/_/g, " ");
}

function summarizeEvent(event: InvestigationEvent): string {
  const payload = event.payload;
  switch (event.event_type) {
    case "node.started":
      return `${humanizeNodeName(event.node_name)} began.`;
    case "node.completed": {
      const keys = Object.keys(payload).filter((key) => key !== "status");
      if (keys.length === 0) return `${humanizeNodeName(event.node_name)} completed.`;
      return keys
        .slice(0, 3)
        .map((key) => `${key}: ${formatPayloadValue(payload[key])}`)
        .join(", ");
    }
    case "node.failed":
      return typeof payload.safe_failure_reason === "string" ? payload.safe_failure_reason : "Step failed.";
    case "node.skipped":
      return typeof payload.reason_code === "string" ? `Skipped: ${payload.reason_code}` : "Step skipped.";
    case "tool.call.started":
      return typeof payload.tool_name === "string" ? `Calling ${payload.tool_name}.` : "Tool call started.";
    case "tool.call.completed":
      return typeof payload.tool_name === "string" ? `${payload.tool_name} returned a result.` : "Tool call completed.";
    case "tool.call.failed":
      return typeof payload.safe_failure_reason === "string" ? payload.safe_failure_reason : "Tool call failed.";
    case "tool.call.rejected":
      return Array.isArray(payload.violation_codes)
        ? `Rejected before invocation: ${payload.violation_codes.join(", ")}`
        : "Tool call rejected before invocation.";
    case "evidence.recorded":
      return typeof payload.safe_summary === "string" && payload.safe_summary
        ? payload.safe_summary
        : "Evidence recorded.";
    case "approval.required":
      return typeof payload.hypothesis_excerpt === "string" && payload.hypothesis_excerpt
        ? `Approval requested: ${payload.hypothesis_excerpt}`
        : "Human approval requested.";
    case "approval.resolved":
      return typeof payload.decision === "string" ? `Decision: ${payload.decision}` : "Approval resolved.";
    case "investigation.started":
      return "Investigation execution started.";
    case "investigation.completed":
      return typeof payload.final_status === "string" ? `Finished as ${payload.final_status}.` : "Investigation completed.";
    case "investigation.failed":
      return typeof payload.safe_failure_reason === "string" ? payload.safe_failure_reason : "Investigation failed.";
    case "investigation.escalated":
      return typeof payload.reason === "string" && payload.reason ? payload.reason : "Investigation escalated to a human.";
    default:
      return "See raw event.";
  }
}

function formatPayloadValue(value: unknown): string {
  if (value === null || value === undefined) return "unavailable";
  if (typeof value === "string" || typeof value === "number" || typeof value === "boolean") return String(value);
  if (Array.isArray(value)) return `${value.length} item(s)`;
  return "object";
}

function timelineStatusForEvent(event: InvestigationEvent): string {
  switch (event.event_type) {
    case "node.completed":
      return "completed";
    case "node.failed":
    case "investigation.failed":
    case "tool.call.failed":
      return "failed";
    case "node.skipped":
      return "skipped";
    case "tool.call.rejected":
      return "unavailable";
    case "approval.required":
      return "pending_human";
    case "investigation.escalated":
      return "pending_human";
    default: {
      const status = event.payload.status;
      return typeof status === "string" ? status : "observed";
    }
  }
}

function actorForEvent(event: InvestigationEvent): string {
  if (event.event_type === "approval.resolved") return "operator";
  if (event.event_type.startsWith("investigation.")) return "system";
  return "argus_agent";
}

const NODE_EVENT_TYPES: ReadonlySet<InvestigationEventType> = new Set([
  "node.started",
  "node.completed",
  "node.failed",
  "node.skipped",
]);

function initialNodeMap(): Map<string, NodePresentation> {
  const map = new Map<string, NodePresentation>();
  for (const name of INVESTIGATION_GRAPH_NODE_ORDER) {
    map.set(name, {
      name,
      status: "pending",
      startCount: 0,
      lastStartedAt: null,
      lastCompletedAt: null,
      lastSummary: null,
      failureReason: null,
      skipReasonCode: null,
    });
  }
  return map;
}

function applyNodeEvent(map: Map<string, NodePresentation>, event: InvestigationEvent): void {
  const nodeName = event.node_name;
  if (!nodeName) return;
  const existing =
    map.get(nodeName) ??
    ({
      name: nodeName,
      status: "pending" as NodeStatus,
      startCount: 0,
      lastStartedAt: null,
      lastCompletedAt: null,
      lastSummary: null,
      failureReason: null,
      skipReasonCode: null,
    } satisfies NodePresentation);

  switch (event.event_type) {
    case "node.started":
      map.set(nodeName, {
        ...existing,
        status: "running",
        startCount: existing.startCount + 1,
        lastStartedAt: event.occurred_at,
        failureReason: null,
      });
      return;
    case "node.completed":
      map.set(nodeName, {
        ...existing,
        status: "completed",
        lastCompletedAt: event.occurred_at,
        lastSummary: event.payload,
        failureReason: null,
      });
      return;
    case "node.failed":
      map.set(nodeName, {
        ...existing,
        status: "failed",
        failureReason: typeof event.payload.safe_failure_reason === "string" ? event.payload.safe_failure_reason : "Failed.",
      });
      return;
    case "node.skipped":
      map.set(nodeName, {
        ...existing,
        status: "skipped",
        skipReasonCode: typeof event.payload.reason_code === "string" ? event.payload.reason_code : null,
      });
      return;
    default:
      return;
  }
}

function deriveLifecycleStatus(events: InvestigationEvent[], snapshotStatus: string | undefined): LifecycleStatus {
  const has = (type: InvestigationEventType) => events.some((event) => event.event_type === type);

  if (has("investigation.completed")) return "completed";
  if (has("investigation.escalated")) return "escalated";
  if (has("investigation.failed")) return "failed";
  if (has("approval.required")) return "running";
  if (has("node.started") || has("node.completed")) return "running";
  if (has("investigation.started")) return "starting";

  if (snapshotStatus) {
    if (snapshotStatus === "queued") return "idle";
    if (snapshotStatus === "investigating") return "running";
    if (snapshotStatus === "pending_approval") return "running";
    if (snapshotStatus === "completed") return "completed";
    if (snapshotStatus === "escalated") return "escalated";
    if (snapshotStatus === "failed") return "failed";
  }
  return "unknown";
}

interface ToolCallContext {
  toolArgs: Record<string, unknown> | null;
  detail: string | null;
}

function buildToolCallContext(events: InvestigationEvent[]): Map<string, ToolCallContext> {
  const map = new Map<string, ToolCallContext>();
  for (const event of events) {
    const evidenceId = event.payload.evidence_id;
    if (typeof evidenceId !== "string") continue;
    if (event.event_type === "tool.call.completed") {
      map.set(evidenceId, {
        toolArgs: (event.payload.safe_arguments as Record<string, unknown> | undefined) ?? null,
        detail: formatDetail(event.payload.bounded_result_projection),
      });
    } else if (event.event_type === "tool.call.failed") {
      map.set(evidenceId, {
        toolArgs: (event.payload.safe_arguments as Record<string, unknown> | undefined) ?? null,
        detail: typeof event.payload.safe_failure_reason === "string" ? event.payload.safe_failure_reason : null,
      });
    } else if (event.event_type === "tool.call.rejected") {
      map.set(evidenceId, {
        toolArgs: (event.payload.safe_arguments as Record<string, unknown> | undefined) ?? null,
        detail: Array.isArray(event.payload.violation_codes) ? event.payload.violation_codes.join(", ") : null,
      });
    }
  }
  return map;
}

function formatDetail(value: unknown): string | null {
  if (value === null || value === undefined) return null;
  if (typeof value === "string") return value;
  try {
    return JSON.stringify(value);
  } catch {
    return null;
  }
}

function evidenceKindFor(rawKind: unknown): "tool_observation" | "retrieved_context" {
  return rawKind === "retrieval" ? "retrieved_context" : "tool_observation";
}

function evidenceStatusFor(rawKind: unknown, rawStatus: unknown): string {
  const status = typeof rawStatus === "string" ? rawStatus : "unavailable";
  if (status === "ok") return rawKind === "retrieval" ? "retrieved" : "observed";
  return status;
}

function buildEvidence(events: InvestigationEvent[]): EvidencePresentation[] {
  const toolCallContext = buildToolCallContext(events);
  const entries: EvidencePresentation[] = [];
  for (const event of events) {
    if (event.event_type !== "evidence.recorded") continue;
    const payload = event.payload;
    const evidenceId = typeof payload.evidence_id === "string" ? payload.evidence_id : event.event_id;
    const context = toolCallContext.get(evidenceId);
    entries.push({
      evidenceId,
      kind: evidenceKindFor(payload.evidence_kind),
      sourceName: typeof payload.source_name === "string" ? payload.source_name : "unknown",
      status: evidenceStatusFor(payload.evidence_kind, payload.status),
      summary: typeof payload.safe_summary === "string" ? payload.safe_summary : null,
      detail: context?.detail ?? null,
      toolArgs: context?.toolArgs ?? null,
      occurredAt: event.occurred_at,
      timestampRelativeMs: null,
      provenanceClass: "runtime_observed",
    });
  }
  return entries;
}

function buildTimeline(events: InvestigationEvent[]): TimelineEntryPresentation[] {
  return events.map((event) => ({
    id: event.event_id,
    sequence: event.sequence,
    title: EVENT_TYPE_LABELS[event.event_type] ?? event.event_type,
    summary: summarizeEvent(event),
    status: timelineStatusForEvent(event),
    actor: actorForEvent(event),
    phaseOrEventType: event.event_type,
    provenanceClass: "runtime_observed",
    occurredAt: event.occurred_at,
    timestampRelativeMs: null,
    nodeName: event.node_name,
    evidenceIds: typeof event.payload.evidence_id === "string" ? [event.payload.evidence_id] : [],
    historicalUnavailableReason: null,
    raw: event,
  }));
}

function deriveHypothesis(events: InvestigationEvent[], snapshot: IncidentRecordDTO | undefined): Maybe<HypothesisPresentation> {
  const completed = [...events]
    .reverse()
    .find((event) => event.event_type === "node.completed" && event.node_name === "hypothesis_generator");

  if (!completed && !(snapshot && snapshot.hypothesis)) {
    return unavailable("No hypothesis has been generated yet for this investigation.");
  }

  const excerptFromEvent = typeof completed?.payload.hypothesis_excerpt === "string" ? completed.payload.hypothesis_excerpt : "";
  const excerpt = snapshot?.hypothesis && snapshot.hypothesis.length > 0 ? snapshot.hypothesis : excerptFromEvent;

  return available({
    excerpt,
    structuredCausalStatus: typeof completed?.payload.structured_causal_status === "string" ? completed.payload.structured_causal_status : null,
    structuredCausalStatusV3:
      typeof completed?.payload.structured_causal_status_v3 === "string" ? completed.payload.structured_causal_status_v3 : null,
  });
}

function deriveConfidence(events: InvestigationEvent[], snapshot: IncidentRecordDTO | undefined): Maybe<ConfidencePresentation> {
  if (snapshot && typeof snapshot.confidence === "number" && (snapshot.status === "completed" || snapshot.status === "escalated")) {
    return available({ value: snapshot.confidence, components: snapshot.confidence_components ?? null });
  }
  const completed = [...events]
    .reverse()
    .find((event) => event.event_type === "node.completed" && event.node_name === "confidence_scorer");
  if (!completed || typeof completed.payload.confidence !== "number") {
    return unavailable("Confidence has not been scored yet for this investigation.");
  }
  return available({ value: completed.payload.confidence, components: null });
}

function deriveApproval(events: InvestigationEvent[], snapshot: IncidentRecordDTO | undefined): Maybe<ApprovalPresentation> {
  const requiredEvent = events.find((event) => event.event_type === "approval.required");
  const resolvedEvent = events.find((event) => event.event_type === "approval.resolved");

  if (!requiredEvent && !snapshot?.interrupt) {
    return unavailable("This investigation has not reached a human-approval gate.");
  }

  const interrupt = snapshot?.interrupt ?? null;
  const proposedAction =
    (interrupt?.proposed_action as Record<string, unknown> | undefined) ??
    (requiredEvent?.payload.proposed_action as Record<string, unknown> | undefined) ??
    null;
  const recoveryCriteria =
    (interrupt?.recovery_criteria as Record<string, unknown> | undefined) ??
    (requiredEvent?.payload.recovery_criteria as Record<string, unknown> | undefined) ??
    null;
  const hypothesisExcerpt =
    interrupt?.hypothesis ?? (typeof requiredEvent?.payload.hypothesis_excerpt === "string" ? requiredEvent.payload.hypothesis_excerpt : null);

  return available({
    required: Boolean(requiredEvent || interrupt),
    resolved: Boolean(resolvedEvent) || Boolean(snapshot?.approval_decision),
    decision: snapshot?.approval_decision || (typeof resolvedEvent?.payload.decision === "string" ? resolvedEvent.payload.decision : null),
    // The full reason TEXT is never emitted onto the durable event log or
    // the incident snapshot (only a `has_reason` boolean is, for
    // boundedness -- see `InvestigationService.approve()`), so it is
    // honestly unavailable here even when a reason was in fact given.
    reason: null,
    hypothesisExcerpt: hypothesisExcerpt ?? null,
    proposedAction,
    recoveryCriteria,
  });
}

function deriveActionProposal(events: InvestigationEvent[], snapshot: IncidentRecordDTO | undefined): Maybe<Record<string, unknown>> {
  if (snapshot && snapshot.proposed_action && Object.keys(snapshot.proposed_action).length > 0) {
    return available(snapshot.proposed_action);
  }
  const completed = [...events].reverse().find((event) => event.event_type === "node.completed" && event.node_name === "propose_action");
  if (!completed) return unavailable("An action has not been proposed yet for this investigation.");
  return available(completed.payload);
}

function deriveRecovery(events: InvestigationEvent[], snapshot: IncidentRecordDTO | undefined): Maybe<Record<string, unknown>> {
  if (snapshot && (Object.keys(snapshot.recovery_criteria ?? {}).length > 0 || Object.keys(snapshot.recovery_check_result ?? {}).length > 0)) {
    return available({ criteria: snapshot.recovery_criteria, checkResult: snapshot.recovery_check_result });
  }
  const completed = [...events].reverse().find((event) => event.event_type === "node.completed" && event.node_name === "define_recovery_criteria");
  if (!completed) return unavailable("Recovery criteria have not been defined yet for this investigation.");
  return available(completed.payload);
}

function deriveFinalState(events: InvestigationEvent[], snapshot: IncidentRecordDTO | undefined): Maybe<Record<string, unknown>> {
  const terminalEvent = events.find(
    (event) =>
      event.event_type === "investigation.completed" ||
      event.event_type === "investigation.failed" ||
      event.event_type === "investigation.escalated",
  );
  if (!terminalEvent && !(snapshot && ["completed", "escalated", "failed"].includes(snapshot.status))) {
    return unavailable("This investigation has not reached a terminal state yet.");
  }
  return available({
    status: snapshot?.status ?? terminalEvent?.event_type.replace("investigation.", ""),
    resolutionStatus: snapshot?.resolution_status ?? null,
    trustLevel: snapshot?.trust_level ?? null,
    postmortem: snapshot?.postmortem || null,
    eventPayload: terminalEvent?.payload ?? null,
  });
}

export function projectFromEvents(rawEvents: InvestigationEvent[], options: ProjectFromEventsOptions = {}): IncidentPresentationProjection {
  const events = sortAndDedupeEvents(rawEvents);
  const { snapshot } = options;
  const incidentId = options.incidentId ?? snapshot?.incident_id ?? events[0]?.incident_id ?? "";

  const nodeMap = initialNodeMap();
  let currentNodeName: string | null = null;
  for (const event of events) {
    if (!NODE_EVENT_TYPES.has(event.event_type)) continue;
    applyNodeEvent(nodeMap, event);
    if (event.event_type === "node.started") {
      currentNodeName = event.node_name;
    } else if (event.node_name === currentNodeName) {
      currentNodeName = null;
    }
  }

  const lifecycleStatus = deriveLifecycleStatus(events, snapshot?.status);
  const nodes: Maybe<NodePresentation[]> =
    events.length === 0 && !snapshot
      ? unavailable("No investigation execution events have been recorded yet.")
      : available(INVESTIGATION_GRAPH_NODE_ORDER.map((name) => nodeMap.get(name)!));

  return {
    source: "live",
    incidentId,
    title: snapshot ? `${snapshot.service}: ${snapshot.alert_text}` : incidentId,
    subtitle: snapshot ? available(snapshot.service) : unavailable("Incident snapshot not loaded."),
    narrativeSummary: unavailable("Live investigations do not have an editorial narrative summary; see the timeline instead."),
    lifecycleStatus,
    currentNodeName,
    nodes,
    evidence: buildEvidence(events),
    timeline: buildTimeline(events),
    hypothesis: deriveHypothesis(events, snapshot),
    confidence: deriveConfidence(events, snapshot),
    approval: deriveApproval(events, snapshot),
    actionProposal: deriveActionProposal(events, snapshot),
    recovery: deriveRecovery(events, snapshot),
    finalState: deriveFinalState(events, snapshot),
    capabilities: {
      liveUpdatesSupported: true,
      replaySupported: events.length > 0,
      approvalMutationSupported: true,
      engineeringDetailAvailable: true,
    },
  };
}

/**
 * Theater scrub-cursor support: re-runs the SAME pure `projectFromEvents`
 * over a PREFIX of the sorted event log. `cursorIndex === null` means "the
 * live tip" -- the full event log, enriched with the current snapshot.
 * Any other index means "as of that point in history" -- the snapshot is
 * deliberately withheld (see `ProjectFromEventsOptions.snapshot`'s
 * docstring) so a past cursor can never leak future/current-only fields.
 * Calling this twice with the same arguments always returns a deep-equal
 * result, by construction (it delegates entirely to `projectFromEvents`).
 */
export function projectLiveWindow(
  rawEvents: InvestigationEvent[],
  cursorIndex: number | null,
  options: ProjectFromEventsOptions = {},
): IncidentPresentationProjection {
  const sorted = sortAndDedupeEvents(rawEvents);
  if (cursorIndex === null) {
    return projectFromEvents(sorted, options);
  }
  const windowed = sorted.slice(0, cursorIndex + 1);
  return projectFromEvents(windowed, { incidentId: options.incidentId });
}
