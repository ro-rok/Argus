import { describe, expect, it } from "vitest";
import {
  FIELD_LANES,
  laneForTimelineEntry,
  placeTimelineOnLanes,
  type FieldLaneId,
} from "@/lib/investigation/field-lanes";
import { projectFromReplayTranscript } from "@/lib/investigation/showcase-reducer";
import { projectFromEvents } from "@/lib/investigation/event-reducer";
import type { TimelineEntryPresentation } from "@/lib/investigation/projection-types";
import type { InvestigationEvent } from "@/lib/investigation/event-types";
import type { ReplayTranscript } from "@/lib/investigation/replay-types";

import realInc003ReplayJson from "../public/showcase/incidents/REAL-INC-003/replay.json";
import realInc005ReplayJson from "../public/showcase/incidents/REAL-INC-005/replay.json";

const realInc003Replay = realInc003ReplayJson as unknown as ReplayTranscript;
const realInc005Replay = realInc005ReplayJson as unknown as ReplayTranscript;

function entry(overrides: Partial<TimelineEntryPresentation>): TimelineEntryPresentation {
  return {
    id: "evt-0",
    sequence: 0,
    title: "Step",
    summary: "Something happened.",
    status: "observed",
    actor: "argus_agent",
    phaseOrEventType: "node.completed",
    provenanceClass: "runtime_observed",
    occurredAt: null,
    timestampRelativeMs: null,
    nodeName: null,
    evidenceIds: [],
    historicalUnavailableReason: null,
    raw: null,
    ...overrides,
  };
}

function liveEvent(overrides: Partial<InvestigationEvent> & Pick<InvestigationEvent, "sequence" | "event_type">): InvestigationEvent {
  return {
    schema_version: "ARGUS_INVESTIGATION_EVENT_V1",
    event_id: `incident:LANE:event:${overrides.sequence}`,
    incident_id: "LANE",
    occurred_at: "2026-09-01T00:00:00Z",
    producer: "worker",
    node_name: null,
    payload: {},
    ...overrides,
  };
}

describe("laneForTimelineEntry", () => {
  it("maps live event types onto their reading-order lane", () => {
    const cases: [Partial<TimelineEntryPresentation>, FieldLaneId][] = [
      [{ phaseOrEventType: "investigation.started" }, "onset"],
      [{ phaseOrEventType: "node.completed", nodeName: "triage" }, "context"],
      [{ phaseOrEventType: "node.completed", nodeName: "retrieve_context" }, "context"],
      [{ phaseOrEventType: "node.started", nodeName: "gather_evidence" }, "observation"],
      [{ phaseOrEventType: "tool.call.completed" }, "observation"],
      [{ phaseOrEventType: "evidence.recorded" }, "observation"],
      [{ phaseOrEventType: "node.completed", nodeName: "hypothesis_generator" }, "reasoning"],
      [{ phaseOrEventType: "node.completed", nodeName: "confidence_scorer" }, "reasoning"],
      [{ phaseOrEventType: "approval.required" }, "human_boundary"],
      [{ phaseOrEventType: "node.skipped", nodeName: "human_approval" }, "human_boundary"],
      [{ phaseOrEventType: "node.completed", nodeName: "verify_recovery" }, "action"],
      [{ phaseOrEventType: "investigation.completed" }, "action"],
    ];
    for (const [overrides, lane] of cases) {
      expect(laneForTimelineEntry(entry(overrides))).toBe(lane);
    }
  });

  it("maps showcase replay phases onto their reading-order lane", () => {
    const cases: [string, FieldLaneId][] = [
      ["alert_received", "onset"],
      ["triage", "context"],
      ["context_retrieved", "context"],
      ["investigation_planned", "context"],
      ["tool_result", "observation"],
      ["tool_query_contract_rejected", "observation"],
      ["evidence_gap", "observation"],
      ["causal_hypothesis_v2", "reasoning"],
      ["causal_hypothesis_v3", "reasoning"],
      ["approval_or_escalation", "human_boundary"],
      ["action_decision", "action"],
      ["recovery", "action"],
      ["forensic_result", "action"],
    ];
    for (const [phase, lane] of cases) {
      expect(laneForTimelineEntry(entry({ phaseOrEventType: phase }))).toBe(lane);
    }
  });

  it("falls back deterministically for an unknown vocabulary value rather than throwing", () => {
    expect(laneForTimelineEntry(entry({ phaseOrEventType: "totally.unknown" }))).toBe("observation");
  });
});

describe("placeTimelineOnLanes", () => {
  it("covers every real REAL-INC-003 replay record with a known lane and preserves ordinal order", () => {
    const projection = projectFromReplayTranscript(realInc003Replay);
    const { lanes, placements } = placeTimelineOnLanes(projection.timeline);

    expect(placements).toHaveLength(projection.timeline.length);
    placements.forEach((placement, index) => expect(placement.ordinal).toBe(index));
    // Every real phase used by this fixture lands somewhere.
    expect(new Set(placements.map((p) => p.lane)).size).toBeGreaterThan(1);
    // Lanes come back in canonical reading order, only non-empty ones.
    const laneOrder = FIELD_LANES.map((l) => l.id).filter((id) => lanes.some((lane) => lane.def.id === id));
    expect(lanes.map((lane) => lane.def.id)).toEqual(laneOrder);
    // The very first record is the alert onset.
    expect(placements[0].lane).toBe("onset");
  });

  it("covers every real REAL-INC-005 replay record", () => {
    const projection = projectFromReplayTranscript(realInc005Replay);
    const { placements } = placeTimelineOnLanes(projection.timeline);
    expect(placements).toHaveLength(projection.timeline.length);
    expect(placements.every((p) => FIELD_LANES.some((l) => l.id === p.lane))).toBe(true);
  });

  it("covers a representative live event log", () => {
    const projection = projectFromEvents([
      liveEvent({ sequence: 1, event_type: "investigation.started" }),
      liveEvent({ sequence: 2, event_type: "node.started", node_name: "triage" }),
      liveEvent({ sequence: 3, event_type: "node.completed", node_name: "retrieve_context" }),
      liveEvent({ sequence: 4, event_type: "tool.call.completed", node_name: "gather_evidence" }),
      liveEvent({ sequence: 5, event_type: "evidence.recorded", payload: { evidence_id: "E-1", evidence_kind: "tool" } }),
      liveEvent({ sequence: 6, event_type: "node.completed", node_name: "hypothesis_generator" }),
      liveEvent({ sequence: 7, event_type: "approval.required" }),
      liveEvent({ sequence: 8, event_type: "investigation.completed", payload: { final_status: "completed" } }),
    ]);
    const { lanes } = placeTimelineOnLanes(projection.timeline);
    expect(lanes.map((l) => l.def.id)).toEqual(["onset", "context", "observation", "reasoning", "human_boundary", "action"]);
  });
});
