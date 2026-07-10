import { describe, expect, it } from "vitest";
import { projectFromReplayTranscript, projectShowcaseWindow } from "@/lib/investigation/showcase-reducer";
import type { ReplayTranscript, ShowcaseEvidenceAppendix } from "@/lib/investigation/replay-types";
import realInc001Replay from "../public/showcase/incidents/REAL-INC-001/replay.json";
import realInc001EvidenceJson from "../public/showcase/incidents/REAL-INC-001/evidence.json";

const transcript = realInc001Replay as unknown as ReplayTranscript;
const realInc001Evidence = realInc001EvidenceJson as unknown as ShowcaseEvidenceAppendix;

describe("projectFromReplayTranscript against the real bundled REAL-INC-001 transcript", () => {
  it("is deterministic across repeated calls", () => {
    expect(projectFromReplayTranscript(transcript)).toEqual(projectFromReplayTranscript(transcript));
  });

  it("marks the source as showcase_replay and carries the real incident id/title", () => {
    const projection = projectFromReplayTranscript(transcript);
    expect(projection.source).toBe("showcase_replay");
    expect(projection.incidentId).toBe("REAL-INC-001");
    expect(projection.title).toContain("REAL-INC-001");
  });

  it("marks lifecycle status completed from the transcript's real final_state", () => {
    expect(projectFromReplayTranscript(transcript).lifecycleStatus).toBe("completed");
  });

  it("never fabricates a per-node execution graph for showcase replay -- always explicitly unavailable", () => {
    const projection = projectFromReplayTranscript(transcript);
    expect(projection.nodes.available).toBe(false);
    if (projection.nodes.available) throw new Error("unreachable");
    expect(projection.nodes.reason).toMatch(/per-node event contract/i);
  });

  it("preserves every timeline event's real provenance_class and historical_unavailable_reason", () => {
    const projection = projectFromReplayTranscript(transcript);
    const historicalEntries = projection.timeline.filter((entry) => entry.provenanceClass === "historical_unavailable");
    expect(historicalEntries.length).toBeGreaterThan(0);
    for (const entry of historicalEntries) {
      expect(entry.historicalUnavailableReason).toBeTruthy();
    }
  });

  it("reports confidence as unavailable since this transcript never captured a numeric confidence score", () => {
    expect(projectFromReplayTranscript(transcript).confidence.available).toBe(false);
  });

  it("derives the hypothesis from the causal_hypothesis_v2 phase entry", () => {
    const projection = projectFromReplayTranscript(transcript);
    expect(projection.hypothesis.available).toBe(true);
    if (!projection.hypothesis.available) throw new Error("unreachable");
    expect(projection.hypothesis.value.excerpt).toContain("checkout-service");
  });

  it("marks approval mutation as unsupported (this is read-only history)", () => {
    expect(projectFromReplayTranscript(transcript).capabilities.approvalMutationSupported).toBe(false);
    expect(projectFromReplayTranscript(transcript).capabilities.liveUpdatesSupported).toBe(false);
  });

  it("builds evidence from the evidence appendix when supplied, preferring real summaries over inferred ones", () => {
    const withAppendix = projectFromReplayTranscript(transcript, { evidenceAppendix: realInc001Evidence });
    expect(withAppendix.evidence.length).toBe(realInc001Evidence.entries.length);
    expect(withAppendix.evidence.every((entry) => entry.summary)).toBe(true);
  });
});

describe("projectShowcaseWindow scrub-cursor reconstruction", () => {
  it("reconstructing at the last index equals the full transcript projection", () => {
    const full = projectFromReplayTranscript(transcript);
    const windowed = projectShowcaseWindow(transcript, transcript.timeline_events.length - 1);
    expect(windowed).toEqual(full);
  });

  it("an early cursor never exposes evidence recorded later in the timeline", () => {
    const windowed = projectShowcaseWindow(transcript, 0);
    expect(windowed.timeline).toHaveLength(1);
    expect(windowed.evidence).toHaveLength(0);
  });

  it("is deterministic across repeated calls at the same cursor", () => {
    const a = projectShowcaseWindow(transcript, 5);
    const b = projectShowcaseWindow(transcript, 5);
    expect(a).toEqual(b);
  });
});
