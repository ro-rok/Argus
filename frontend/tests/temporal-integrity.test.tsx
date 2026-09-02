import { beforeEach, describe, expect, it } from "vitest";
import { render, screen, within } from "@testing-library/react";
import { InvestigationTheater } from "@/components/theater/investigation-theater";
import { buildEvidenceGraphFromReplay } from "@/lib/investigation/evidence-graph-projection";
import { projectLiveWindow } from "@/lib/investigation/event-reducer";
import {
  filterShowcaseEvidenceAppendixToReplayEvents,
  projectFromReplayTranscript,
  projectShowcaseWindow,
  selectShowcaseReplayWindow,
} from "@/lib/investigation/showcase-reducer";
import { unavailable } from "@/lib/investigation/projection-types";
import type { InvestigationEvent } from "@/lib/investigation/event-types";
import type { RealInc005Falsification } from "@/lib/investigation/comparison-types";
import type { ReplayTranscript, ShowcaseEvidenceAppendix } from "@/lib/investigation/replay-types";
import { useInvestigationTheaterStore } from "@/stores/investigation-theater";

import realInc001ReplayJson from "../public/showcase/incidents/REAL-INC-001/replay.json";
import realInc001EvidenceJson from "../public/showcase/incidents/REAL-INC-001/evidence.json";
import realInc005ReplayJson from "../public/showcase/incidents/REAL-INC-005/replay.json";
import realInc005EvidenceJson from "../public/showcase/incidents/REAL-INC-005/evidence.json";
import realInc005FalsificationJson from "../public/showcase/semantic-grounding/real-inc-005-falsification.json";

const realInc001Replay = realInc001ReplayJson as unknown as ReplayTranscript;
const realInc001Evidence = realInc001EvidenceJson as unknown as ShowcaseEvidenceAppendix;
const realInc005Replay = realInc005ReplayJson as unknown as ReplayTranscript;
const realInc005Evidence = realInc005EvidenceJson as unknown as ShowcaseEvidenceAppendix;
const realInc005Falsification = realInc005FalsificationJson as unknown as RealInc005Falsification;

function liveEvent(overrides: Partial<InvestigationEvent> & Pick<InvestigationEvent, "sequence" | "event_type">): InvestigationEvent {
  return {
    schema_version: "ARGUS_INVESTIGATION_EVENT_V1",
    event_id: `incident:LIVE-TEMPORAL:event:${overrides.sequence}`,
    incident_id: "LIVE-TEMPORAL",
    occurred_at: "2026-09-01T00:00:00Z",
    producer: "worker",
    node_name: null,
    payload: {},
    ...overrides,
  };
}

const liveHistory = [
  liveEvent({ sequence: 1, event_type: "investigation.started" }),
  liveEvent({ sequence: 2, event_type: "node.started", node_name: "triage" }),
];
const liveTip = [...liveHistory, liveEvent({ sequence: 3, event_type: "investigation.completed", payload: { final_status: "completed" } })];

beforeEach(() => {
  useInvestigationTheaterStore.setState({
    activeIncidentId: null,
    cursorIndex: null,
    isPlaying: false,
    playbackSpeed: 1,
    selectedEvidenceId: null,
    selectedRecordId: null,
    expandedPanels: {},
    view: "investigation",
    selectedClaimField: null,
  });
});

describe("showcase historical cursor temporal integrity", () => {
  it("at the beginning exposes no complete-replay outcome, evaluation, forensic conclusion, or appendix evidence", () => {
    const start = projectShowcaseWindow(realInc001Replay, 0, { evidenceAppendix: realInc001Evidence });

    expect(start.lifecycleStatus).toBe("starting");
    expect(start.narrativeSummary.available).toBe(false);
    expect(start.finalState.available).toBe(false);
    expect(start.evidence).toEqual([]);
    expect(start.hypothesis.available).toBe(false);
    expect(start.approval.available).toBe(false);
    expect(start.recovery.available).toBe(false);
    if (!start.finalState.available) {
      expect(start.finalState.reason).toMatch(/complete-replay artifacts/i);
    }
  });

  it("at a middle cursor retains only prefix evidence and still withholds terminal-only artifacts", () => {
    const middleIndex = 6;
    const middle = projectShowcaseWindow(realInc001Replay, middleIndex, { evidenceAppendix: realInc001Evidence });
    const expectedIds = new Set(realInc001Replay.timeline_events.slice(0, middleIndex + 1).flatMap((event) => event.evidence_ids));
    const futureEvidenceId = realInc001Replay.timeline_events.slice(middleIndex + 1).flatMap((event) => event.evidence_ids)[0];

    expect(middle.evidence.map((entry) => entry.evidenceId).every((id) => expectedIds.has(id))).toBe(true);
    expect(middle.evidence.map((entry) => entry.evidenceId)).not.toContain(futureEvidenceId);
    expect(middle.finalState.available).toBe(false);
    expect(middle.lifecycleStatus).toBe("running");
  });

  it("at the replay tip retains the existing complete terminal, evaluation, forensic, and appendix rendering", () => {
    const tip = projectShowcaseWindow(realInc001Replay, realInc001Replay.timeline_events.length - 1, { evidenceAppendix: realInc001Evidence });

    expect(tip).toEqual(projectFromReplayTranscript(realInc001Replay, { evidenceAppendix: realInc001Evidence }));
    expect(tip.lifecycleStatus).toBe("completed");
    expect(tip.finalState.available).toBe(true);
    expect(tip.evidence).toHaveLength(realInc001Evidence.entries.length);
  });

  it("tip to past to tip is deterministic and does not retain stale terminal values", () => {
    const atTip = projectShowcaseWindow(realInc001Replay, null, { evidenceAppendix: realInc001Evidence });
    const past = projectShowcaseWindow(realInc001Replay, 0, { evidenceAppendix: realInc001Evidence });
    const returnedToTip = projectShowcaseWindow(realInc001Replay, null, { evidenceAppendix: realInc001Evidence });

    expect(past.finalState.available).toBe(false);
    expect(returnedToTip).toEqual(atTip);
  });
});

describe("showcase Evidence Graph historical cursor audit", () => {
  it("does not derive a future causal claim, evidence node, semantic verdict, or forensic result before its replay event", () => {
    const beforeCausal = selectShowcaseReplayWindow(realInc005Replay, 14);
    const graph = buildEvidenceGraphFromReplay(
      beforeCausal.transcript,
      filterShowcaseEvidenceAppendixToReplayEvents(realInc005Evidence, beforeCausal.transcript.timeline_events),
      null,
    );

    expect(graph.available).toBe(false);
    if (!graph.available) expect(graph.reason).toMatch(/no claim-level causal hypothesis/i);
  });

  it("uses only prefix evidence and withholds the unversioned semantic falsification report until the tip", () => {
    const causalIndex = realInc005Replay.timeline_events.findIndex((event) => event.event_id === "evt-16");
    const historicalWindow = selectShowcaseReplayWindow(realInc005Replay, causalIndex);
    const historicalGraph = buildEvidenceGraphFromReplay(
      historicalWindow.transcript,
      filterShowcaseEvidenceAppendixToReplayEvents(realInc005Evidence, historicalWindow.transcript.timeline_events),
      null,
    );

    expect(historicalGraph.available).toBe(true);
    if (!historicalGraph.available) throw new Error("unreachable");
    const observedEvidenceIds = new Set(historicalWindow.transcript.timeline_events.flatMap((event) => event.evidence_ids));
    expect(historicalGraph.value.evidence.every((entry) => observedEvidenceIds.has(entry.evidenceId))).toBe(true);
    expect(historicalGraph.value.groundingResults.every((result) => !result.semantic.available)).toBe(true);

    const tipGraph = buildEvidenceGraphFromReplay(realInc005Replay, realInc005Evidence, realInc005Falsification);
    expect(tipGraph.available).toBe(true);
    if (!tipGraph.available) throw new Error("unreachable");
    expect(tipGraph.value.groundingResults.some((result) => result.semantic.available)).toBe(true);
  });
});

describe("shared Theater temporal header integrity", () => {
  it("renders historical lifecycle from the projection while keeping current transport status explicitly separate", () => {
    const historicalProjection = projectLiveWindow(liveTip, 0, { incidentId: "LIVE-TEMPORAL" });
    render(
      <InvestigationTheater
        projection={historicalProjection}
        isHistorical
        connectionState="open"
        evidenceGraph={unavailable("Claim-level evidence is unavailable before hypothesis generation.")}
      />,
    );

    const header = screen.getByRole("banner");
    expect(within(header).getByText("Historical investigation state")).toBeInTheDocument();
    expect(within(header).getByText("Starting", { exact: true })).toBeInTheDocument();
    expect(within(header).getByText("Connection: Live")).toBeInTheDocument();
    expect(within(header).queryByText("Completed", { exact: true })).not.toBeInTheDocument();
  });

  it("keeps an historical live projection stable when terminal SSE events arrive, then restores the live-tip lifecycle", () => {
    const beforeTerminal = projectLiveWindow(liveHistory, 0, { incidentId: "LIVE-TEMPORAL" });
    const afterTerminalWhileScrubbed = projectLiveWindow(liveTip, 0, { incidentId: "LIVE-TEMPORAL" });
    const atTip = projectLiveWindow(liveTip, null, { incidentId: "LIVE-TEMPORAL" });

    expect(afterTerminalWhileScrubbed).toEqual(beforeTerminal);
    expect(afterTerminalWhileScrubbed.lifecycleStatus).toBe("starting");
    expect(afterTerminalWhileScrubbed.evidence).toEqual([]);
    expect(atTip.lifecycleStatus).toBe("completed");
  });
});
