import { describe, expect, it } from "vitest";
import { buildHeroFrames, HERO_REPLAY_STEP_SELECTION } from "@/lib/homepage/hero-data";
import type { ReplayTranscript } from "@/lib/investigation/replay-types";
import realInc003Replay from "../public/showcase/incidents/REAL-INC-003/replay.json";

const transcript = realInc003Replay as unknown as ReplayTranscript;

describe("buildHeroFrames against the real bundled REAL-INC-003 transcript", () => {
  it("resolves every selected step to a real event from the transcript", () => {
    const result = buildHeroFrames(transcript);
    expect(result.available).toBe(true);
    if (!result.available) throw new Error("unreachable");

    expect(result.value).toHaveLength(HERO_REPLAY_STEP_SELECTION.length);
    for (const [index, frame] of result.value.entries()) {
      expect(frame.event.event_id).toBe(HERO_REPLAY_STEP_SELECTION[index].replayEventId);
    }
  });

  it("never fabricates an event -- every frame's event_id is verifiably present in the real transcript", () => {
    const realEventIds = new Set(transcript.timeline_events.map((event) => event.event_id));
    const result = buildHeroFrames(transcript);
    if (!result.available) throw new Error("unreachable");
    for (const frame of result.value) {
      expect(realEventIds.has(frame.event.event_id)).toBe(true);
    }
  });

  it("preserves strictly increasing real sequence_index order (no reordering of causal events)", () => {
    const result = buildHeroFrames(transcript);
    if (!result.available) throw new Error("unreachable");
    const sequenceIndices = result.value.map((frame) => frame.event.sequence_index);
    const sorted = [...sequenceIndices].sort((a, b) => a - b);
    expect(sequenceIndices).toEqual(sorted);
    expect(new Set(sequenceIndices).size).toBe(sequenceIndices.length);
  });

  it("degrades to unavailable, never a fabricated frame, when a selected event is missing", () => {
    const truncated: ReplayTranscript = {
      ...transcript,
      timeline_events: transcript.timeline_events.filter((event) => event.event_id !== "evt-23"),
    };
    const result = buildHeroFrames(truncated);
    expect(result.available).toBe(false);
    if (result.available) throw new Error("unreachable");
    expect(result.reason).toMatch(/evt-23/);
  });

  it("keeps presentation timing (presentationDelayMs) structurally separate from any historical timestamp field", () => {
    for (const step of HERO_REPLAY_STEP_SELECTION) {
      expect(step).not.toHaveProperty("timestamp_relative_ms");
      expect(typeof step.presentationDelayMs).toBe("number");
    }
  });
});
