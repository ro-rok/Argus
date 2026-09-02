/**
 * Phase 2 Causal Field: a PURE, deterministic mapping from an already-built
 * `TimelineEntryPresentation` onto one of six reading-order record classes
 * ("lanes"). This is presentation grouping only — it derives nothing, adds
 * no field to the projection, and never changes ordering. The lane is a
 * function of the record's own `phaseOrEventType` (the live event_type or
 * the showcase replay `phase`) plus its `nodeName`, both of which are
 * already on the canonical `IncidentPresentationProjection`.
 *
 * Lane order is practical reading order (onset -> outcome). It is NOT a
 * ranking, reliability, confidence, or causal ordering. A lane with zero
 * records for a given incident simply does not render; absent classes never
 * get a decorative empty band.
 */

import type { TimelineEntryPresentation } from "./projection-types";

export type FieldLaneId =
  | "onset"
  | "context"
  | "observation"
  | "reasoning"
  | "human_boundary"
  | "action";

export interface FieldLaneDef {
  id: FieldLaneId;
  /** Short reading label shown on the lane rail. */
  label: string;
  /** Two-letter cartographic code used on compact field marks (Density A). */
  code: string;
  /** One-line description surfaced to assistive tech / the field legend. */
  description: string;
}

/** Reading order, top to bottom. */
export const FIELD_LANES: readonly FieldLaneDef[] = [
  { id: "onset", label: "Onset", code: "AL", description: "Alert or incident onset that opened the investigation." },
  { id: "context", label: "Context", code: "CX", description: "Triage and retrieved operational context, before any tool observation." },
  { id: "observation", label: "Observations", code: "OB", description: "Facts returned by a tool call or recorded as evidence." },
  { id: "reasoning", label: "Reasoning", code: "CL", description: "Hypotheses, structured causal claims, validation and confidence." },
  { id: "human_boundary", label: "Human gate", code: "HU", description: "Human approval or escalation gate. Authority, isolated from pass or fail." },
  { id: "action", label: "Action", code: "RV", description: "Proposed and executed action, recovery verification, and terminal outcome." },
] as const;

export const FIELD_LANE_BY_ID: Record<FieldLaneId, FieldLaneDef> = FIELD_LANES.reduce(
  (acc, lane) => {
    acc[lane.id] = lane;
    return acc;
  },
  {} as Record<FieldLaneId, FieldLaneDef>,
);

const CONTEXT_NODES = new Set(["triage", "retrieve_context", "plan_investigation"]);
const OBSERVATION_NODES = new Set(["gather_evidence"]);
const REASONING_NODES = new Set(["hypothesis_generator", "evidence_validator", "confidence_scorer"]);
const ACTION_NODES = new Set([
  "propose_action",
  "define_recovery_criteria",
  "execute_report",
  "verify_recovery",
  "draft_postmortem",
  "update_knowledge_base",
]);

/**
 * Live `ARGUS_INVESTIGATION_EVENT_V1` event_type -> lane. `node.*` events
 * are refined by `nodeName` below; the values here are the ones that are
 * unambiguous from the event type alone.
 */
const LIVE_EVENT_TYPE_LANE: Record<string, FieldLaneId> = {
  "investigation.started": "onset",
  "tool.call.started": "observation",
  "tool.call.completed": "observation",
  "tool.call.failed": "observation",
  "tool.call.rejected": "observation",
  "evidence.recorded": "observation",
  "approval.required": "human_boundary",
  "approval.resolved": "human_boundary",
  "investigation.completed": "action",
  "investigation.failed": "action",
  "investigation.escalated": "action",
};

/** Showcase `ARGUS_INVESTIGATION_REPLAY_V1` `phase` -> lane. */
const REPLAY_PHASE_LANE: Record<string, FieldLaneId> = {
  alert_received: "onset",
  triage: "context",
  context_retrieved: "context",
  investigation_planned: "context",
  tool_call: "observation",
  tool_result: "observation",
  tool_query_contract_rejected: "observation",
  evidence_gap: "observation",
  hypothesis: "reasoning",
  evidence_validation: "reasoning",
  confidence: "reasoning",
  causal_hypothesis_v2: "reasoning",
  causal_hypothesis_v3: "reasoning",
  action_decision: "action",
  approval_or_escalation: "human_boundary",
  recovery: "action",
  postmortem: "action",
  forensic_result: "action",
};

/**
 * The lane for one timeline record. Deterministic and total: an unknown
 * `phaseOrEventType` falls back to the Observations lane (the most neutral
 * "something was recorded" bucket) rather than throwing — an unrecognised
 * value means the wire vocabulary drifted, which is a mirror-file bug, not
 * a reason to drop the record from the field.
 */
export function laneForTimelineEntry(entry: Pick<TimelineEntryPresentation, "phaseOrEventType" | "nodeName">): FieldLaneId {
  const key = entry.phaseOrEventType;

  if (key.startsWith("node.")) {
    const node = entry.nodeName ?? "";
    if (CONTEXT_NODES.has(node)) return "context";
    if (OBSERVATION_NODES.has(node)) return "observation";
    if (REASONING_NODES.has(node)) return "reasoning";
    if (node === "human_approval") return "human_boundary";
    if (ACTION_NODES.has(node)) return "action";
    return "context";
  }

  return LIVE_EVENT_TYPE_LANE[key] ?? REPLAY_PHASE_LANE[key] ?? "observation";
}

export interface LanePlacement {
  entry: TimelineEntryPresentation;
  /** 0-based position in `projection.timeline` (already the as-of prefix). */
  ordinal: number;
  lane: FieldLaneId;
}

/**
 * Groups the (already prefix-sliced) timeline into ordered lane placements.
 * Only lanes that actually contain a record are returned, in reading order.
 * `ordinal` is the record's index in the passed array — the caller owns the
 * x-scale; this function owns nothing geometric.
 */
export function placeTimelineOnLanes(timeline: TimelineEntryPresentation[]): {
  lanes: { def: FieldLaneDef; placements: LanePlacement[] }[];
  placements: LanePlacement[];
} {
  const placements: LanePlacement[] = timeline.map((entry, ordinal) => ({
    entry,
    ordinal,
    lane: laneForTimelineEntry(entry),
  }));

  const lanes = FIELD_LANES.map((def) => ({
    def,
    placements: placements.filter((placement) => placement.lane === def.id),
  })).filter((lane) => lane.placements.length > 0);

  return { lanes, placements };
}
