import { describe, expect, it } from "vitest";
import { buildGroundingLabView } from "@/lib/lab/grounding";
import type { RealInc001Falsification, RealInc005Falsification, SemanticGroundingEvalSummary } from "@/lib/investigation/comparison-types";
import type { LimitationsDocument } from "@/lib/investigation/lab-types";

import evalSummaryJson from "../public/showcase/semantic-grounding/eval-summary.json";
import realInc001FalsificationJson from "../public/showcase/semantic-grounding/real-inc-001-falsification.json";
import realInc005FalsificationJson from "../public/showcase/semantic-grounding/real-inc-005-falsification.json";
import limitationsJson from "../public/showcase/limitations.json";

const evalSummary = evalSummaryJson as unknown as SemanticGroundingEvalSummary;
const realInc001 = realInc001FalsificationJson as unknown as RealInc001Falsification;
const realInc005 = realInc005FalsificationJson as unknown as RealInc005Falsification;
const limitations = limitationsJson as unknown as LimitationsDocument;

describe("buildGroundingLabView against the real bundled artifacts", () => {
  it("derives 0/13 false-support from the real confusion matrix", () => {
    const result = buildGroundingLabView(evalSummary, realInc001, realInc005, limitations);
    expect(result.available).toBe(true);
    if (!result.available) throw new Error("unreachable");
    expect(result.value.frozenSummary.falseSupport).toEqual({ count: 0, denominator: 13 });
  });

  it("derives 4/6 false-rejection", () => {
    const result = buildGroundingLabView(evalSummary, realInc001, realInc005, limitations);
    if (!result.available) throw new Error("unreachable");
    expect(result.value.frozenSummary.falseRejection).toEqual({ count: 4, denominator: 6 });
  });

  it("derives 2/2 contradiction detection", () => {
    const result = buildGroundingLabView(evalSummary, realInc001, realInc005, limitations);
    if (!result.available) throw new Error("unreachable");
    expect(result.value.frozenSummary.contradictionDetection).toEqual({ accuracy: 1.0, assessableCount: 2, correctCount: 2 });
  });

  it("total frozen case count is 19", () => {
    const result = buildGroundingLabView(evalSummary, realInc001, realInc005, limitations);
    if (!result.available) throw new Error("unreachable");
    expect(result.value.frozenSummary.caseCount).toBe(19);
  });

  it("keeps V2 (structural) and V3 (semantic) distinct for REAL-INC-005's failure_mechanism, and V3 remains unsupported", () => {
    const result = buildGroundingLabView(evalSummary, realInc001, realInc005, limitations);
    if (!result.available) throw new Error("unreachable");
    expect(result.value.realInc005.headlineV2Result).toBe("grounded");
    expect(result.value.realInc005.headlineV3Status).toBe("unsupported");
    expect(result.value.realInc005.headlineV2Result).not.toBe(result.value.realInc005.headlineV3Status);
  });

  it("keeps V2 (structural) and V3 (semantic) distinct for REAL-INC-001's failure_mechanism", () => {
    const result = buildGroundingLabView(evalSummary, realInc001, realInc005, limitations);
    if (!result.available) throw new Error("unreachable");
    expect(result.value.realInc001.headlineV2Result).toBe("grounded");
    expect(result.value.realInc001.headlineV3Status).toBe("unsupported");
  });

  it("shows Semantic Grounding V3's opt-in, default-off status honestly, sourced from limitations.json", () => {
    const result = buildGroundingLabView(evalSummary, realInc001, realInc005, limitations);
    if (!result.available) throw new Error("unreachable");
    expect(result.value.v3Status.available).toBe(true);
    if (!result.value.v3Status.available) throw new Error("unreachable");
    expect(result.value.v3Status.value.optIn).toBe(true);
    expect(result.value.v3Status.value.defaultEnabled).toBe(false);
  });

  it("fails closed to unavailable when the limitations document is missing, rather than asserting V3's status without a source", () => {
    const result = buildGroundingLabView(evalSummary, realInc001, realInc005, null);
    if (!result.available) throw new Error("unreachable");
    expect(result.value.v3Status.available).toBe(false);
  });

  it("fails closed when the confusion matrix disagrees with the summary's own reported false_support_rate", () => {
    const tampered: SemanticGroundingEvalSummary = { ...evalSummary, false_support_rate: 0.5 };
    const result = buildGroundingLabView(tampered, realInc001, realInc005, limitations);
    expect(result.available).toBe(false);
    if (result.available) throw new Error("unreachable");
    expect(result.reason).toMatch(/inconsistent/i);
  });

  it("fails closed when contradiction_assessable_count disagrees with the confusion matrix", () => {
    const tampered: SemanticGroundingEvalSummary = { ...evalSummary, contradiction_assessable_count: 99 };
    const result = buildGroundingLabView(tampered, realInc001, realInc005, limitations);
    expect(result.available).toBe(false);
  });
});
