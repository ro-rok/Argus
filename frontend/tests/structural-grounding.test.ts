import { describe, expect, it } from "vitest";
import { deriveStructuralGroundingStatusValue, STRUCTURAL_GROUNDING_STATUS_LABELS } from "@/lib/investigation/structural-grounding";

describe("deriveStructuralGroundingStatusValue (shared M10.3/M10.4 normalizer)", () => {
  it("maps a 'valid (...)' backend encoding to the supported status value", () => {
    expect(deriveStructuralGroundingStatusValue("valid (ARGUS_CAUSAL_GROUNDING_V2)")).toBe("supported");
  });

  it("maps an 'invalid (...)' backend encoding to the failed status value", () => {
    expect(deriveStructuralGroundingStatusValue("invalid (ARGUS_CAUSAL_GROUNDING_V2: missing supports reference)")).toBe("failed");
  });

  it("fails safe to unavailable for an unrecognized encoding, never a positive-looking default", () => {
    expect(deriveStructuralGroundingStatusValue("some unrecognized encoding")).toBe("unavailable");
    expect(deriveStructuralGroundingStatusValue("")).toBe("unavailable");
  });

  it("has a presentation label for every status value it can produce", () => {
    expect(STRUCTURAL_GROUNDING_STATUS_LABELS.supported).toBe("Structurally grounded");
    expect(STRUCTURAL_GROUNDING_STATUS_LABELS.failed).toBe("Structurally invalid");
    expect(STRUCTURAL_GROUNDING_STATUS_LABELS.unavailable).toBe("Structural grounding not assessable");
  });
});
