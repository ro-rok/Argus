import { describe, expect, it } from "vitest";
import { buildGroundingCaseStudy } from "@/lib/homepage/grounding-case-study";
import type { ReplayTranscript, ShowcaseEvidenceAppendix } from "@/lib/investigation/replay-types";
import type { RealInc005Falsification } from "@/lib/investigation/comparison-types";
import realInc005Replay from "../public/showcase/incidents/REAL-INC-005/replay.json";
import realInc005Evidence from "../public/showcase/incidents/REAL-INC-005/evidence.json";
import realInc005Falsification from "../public/showcase/semantic-grounding/real-inc-005-falsification.json";

const replay = realInc005Replay as unknown as ReplayTranscript;
const evidence = realInc005Evidence as unknown as ShowcaseEvidenceAppendix;
const falsification = realInc005Falsification as unknown as RealInc005Falsification;

describe("buildGroundingCaseStudy against the real bundled REAL-INC-005 artifacts", () => {
  it("renders the real claim text verbatim", () => {
    const result = buildGroundingCaseStudy(replay, evidence, falsification);
    expect(result.available).toBe(true);
    if (!result.available) throw new Error("unreachable");
    expect(result.value.claimValue).toBe("Cache Layer Failure / Thundering Herd");
  });

  it("never conflates V2 structural grounding with V3 semantic grounding", () => {
    const result = buildGroundingCaseStudy(replay, evidence, falsification);
    if (!result.available) throw new Error("unreachable");
    expect(result.value.structuralGroundingStatus).toMatch(/valid/i);
    expect(result.value.semanticSupportStatus).toBe("unsupported");
    // The two must be genuinely distinct strings, not the same value relabeled.
    expect(result.value.structuralGroundingStatus).not.toBe(result.value.semanticSupportStatus);
  });

  it("reports the real zero-match citation, not an invented match count", () => {
    const result = buildGroundingCaseStudy(replay, evidence, falsification);
    if (!result.available) throw new Error("unreachable");
    expect(result.value.citationMatchCount).toBe(0);
    expect(result.value.citationToolName).toBe("search_logs");
  });

  it("carries the real semantic-judge reason and provenance verbatim", () => {
    const result = buildGroundingCaseStudy(replay, evidence, falsification);
    if (!result.available) throw new Error("unreachable");
    expect(result.value.validatorProvenance).toBe("semantic_judge:gpt-5.5");
    expect(result.value.semanticJudgeReason).toMatch(/does not establish/i);
  });

  it("fails closed to unavailable when the falsification report's claim doesn't match the replay's claim", () => {
    const mismatched: RealInc005Falsification = {
      ...falsification,
      failure_mechanism: { ...falsification.failure_mechanism, asserted_value: "A different claim entirely" },
    };
    const result = buildGroundingCaseStudy(replay, evidence, mismatched);
    expect(result.available).toBe(false);
    if (result.available) throw new Error("unreachable");
    expect(result.reason).toMatch(/does not match/i);
  });

  it("returns unavailable, never a fabricated 'supported'/'unsupported' default, when the cited evidence entry is missing", () => {
    const strippedEvidence: ShowcaseEvidenceAppendix = {
      ...evidence,
      entries: evidence.entries.filter((entry) => entry.evidence_id !== "incident:REAL-INC-005:tool:search_logs:obs-0"),
    };
    const result = buildGroundingCaseStudy(replay, strippedEvidence, falsification);
    expect(result.available).toBe(false);
  });
});
