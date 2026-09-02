import { describe, expect, it } from "vitest";
import { available, unavailable } from "@/lib/investigation/projection-types";
import { resolveSemanticRole } from "@/lib/design/semantics";
import {
  CITATION_MEANING,
  describeAggregateStructuralStatus,
  describeCitation,
  describeCurrentPolicy,
  describeHistoricalDecision,
  describeSemantic,
  describeStructural,
  isGroundingUnavailable,
} from "@/lib/investigation/grounding-presentation";
import type {
  EvidenceGraphEdge,
  SemanticGroundingResult,
  StructuralGroundingResult,
} from "@/lib/investigation/evidence-graph-types";

/**
 * Phase 3 Pass 1: the shared grounding-presentation adapter. These tests
 * pin the seven epistemic concepts apart -- a citation is not support, V2
 * is not V3, "unsupported" is not "contradicted", unavailable is exact and
 * never a failure, and a policy block is its own determination.
 */

describe("describeCitation", () => {
  it("means only 'this claim cited this evidence', never support", () => {
    const edge: EvidenceGraphEdge = {
      claimField: "failure_mechanism",
      evidenceId: "e-1",
      relationship: "cites",
      evidenceAvailable: true,
      evidenceUnavailableReason: null,
    };
    const c = describeCitation(edge);
    expect(c.headline).toBe("Cites");
    expect(c.meaning).toBe(CITATION_MEANING);
    expect(c.meaning).toMatch(/not a judgement that the evidence supports/i);
    expect(c.targetAvailable).toBe(true);
  });

  it("carries the exact unavailable reason forward when the cited evidence node is missing", () => {
    const edge: EvidenceGraphEdge = {
      claimField: "failure_mechanism",
      evidenceId: "e-missing",
      relationship: "cites",
      evidenceAvailable: false,
      evidenceUnavailableReason: 'Evidence "e-missing" was not found in the bundled evidence appendix.',
    };
    const c = describeCitation(edge);
    expect(c.targetAvailable).toBe(false);
    expect(c.targetUnavailableReason).toBe('Evidence "e-missing" was not found in the bundled evidence appendix.');
  });
});

describe("describeStructural (V2)", () => {
  const structural = (statusValue: StructuralGroundingResult["statusValue"], rawStatus: string): StructuralGroundingResult => ({
    rawStatus,
    statusValue,
    contractVersion: "ARGUS_CAUSAL_GROUNDING_V2",
  });

  it("maps a valid structural result to the concise 'Valid' headline and the supported role, keeping the canonical statement", () => {
    const d = describeStructural(available(structural("supported", "valid (ARGUS_CAUSAL_GROUNDING_V2 applied to V3 fields)")));
    expect(isGroundingUnavailable(d)).toBe(false);
    if (isGroundingUnavailable(d)) return;
    expect(d.headline).toBe("Valid");
    expect(d.role).toBe("supported");
    expect(d.contract).toBe("ARGUS_CAUSAL_GROUNDING_V2");
    expect(d.statement).toBe("Structurally grounded");
    expect(d.sourceText).toBe("valid (ARGUS_CAUSAL_GROUNDING_V2 applied to V3 fields)");
  });

  it("maps an invalid structural result to 'Invalid' + failed role", () => {
    const d = describeStructural(available(structural("failed", "invalid (schema mismatch)")));
    if (isGroundingUnavailable(d)) throw new Error("expected a presentation");
    expect(d.headline).toBe("Invalid");
    expect(d.role).toBe("failed");
  });

  it("maps an unrecognised structural encoding to 'Not assessable' + unavailable role, never a positive default", () => {
    const d = describeStructural(available(structural("unavailable", "??? (unknown encoding)")));
    if (isGroundingUnavailable(d)) throw new Error("expected a presentation");
    expect(d.headline).toBe("Not assessable");
    expect(d.role).toBe("unavailable");
  });

  it("passes an unavailable Maybe straight through with its exact reason", () => {
    const d = describeStructural(unavailable("No V2 structural-grounding status was recorded for event evt-9."));
    expect(isGroundingUnavailable(d)).toBe(true);
    if (!isGroundingUnavailable(d)) return;
    expect(d.reason).toBe("No V2 structural-grounding status was recorded for event evt-9.");
  });
});

describe("describeSemantic (V3)", () => {
  const semantic = (status: string, over: Partial<SemanticGroundingResult> = {}): SemanticGroundingResult => ({
    status,
    reasonCodes: [],
    judgeReason: null,
    validatorProvenance: "semantic_judge:gpt-5.5",
    structuralValidity: true,
    ...over,
  });

  it("keeps 'unsupported' distinct from 'contradicted' -- different statement, both the failed role", () => {
    const unsup = describeSemantic(available(semantic("unsupported", { judgeReason: "does not establish that a cache layer failure occurred" })));
    const contra = describeSemantic(available(semantic("contradicted")));
    if (isGroundingUnavailable(unsup) || isGroundingUnavailable(contra)) throw new Error("expected presentations");

    expect(unsup.headline).toBe("Unsupported");
    expect(unsup.supportKind).toBe("unsupported");
    expect(unsup.statement).toMatch(/does not establish this claim/i);
    expect(unsup.statement).toMatch(/not a finding that the claim is false/i);
    expect(unsup.judgeReason).toBe("does not establish that a cache layer failure occurred");

    expect(contra.headline).toBe("Contradicted");
    expect(contra.supportKind).toBe("contradicted");
    expect(contra.statement).toMatch(/challenges this claim/i);
    expect(contra.statement).not.toEqual(unsup.statement);

    // `role` is the StatusValue handed to StatusBadge (the raw literal);
    // both then resolve through the ONE canonical colour map to `failed`.
    // Colour alone therefore never separates them -- the statement does.
    expect(unsup.role).toBe("unsupported");
    expect(contra.role).toBe("contradicted");
    expect(resolveSemanticRole(unsup.role)).toBe("failed");
    expect(resolveSemanticRole(contra.role)).toBe("failed");
  });

  it("maps 'insufficient_evidence' to the insufficient colour role and its own statement (neither support nor contradiction)", () => {
    const d = describeSemantic(available(semantic("insufficient_evidence")));
    if (isGroundingUnavailable(d)) throw new Error("expected a presentation");
    expect(d.headline).toBe("Insufficient evidence");
    expect(d.supportKind).toBe("insufficient");
    expect(d.role).toBe("insufficient_evidence");
    expect(resolveSemanticRole(d.role)).toBe("insufficient");
    expect(d.statement).toMatch(/not enough evidence/i);
  });

  it("maps 'supported' to the supported role", () => {
    const d = describeSemantic(available(semantic("supported")));
    if (isGroundingUnavailable(d)) throw new Error("expected a presentation");
    expect(d.headline).toBe("Supported");
    expect(d.role).toBe("supported");
    expect(resolveSemanticRole(d.role)).toBe("supported");
  });

  it("exposes verbatim backend fields for Engineering mode without collapsing them into the headline", () => {
    const d = describeSemantic(
      available(semantic("unsupported", { validatorProvenance: "semantic_judge:gpt-5.5", reasonCodes: ["semantic_judge_reason:x", "low_overlap"] })),
    );
    if (isGroundingUnavailable(d)) throw new Error("expected a presentation");
    expect(d.validatorProvenance).toBe("semantic_judge:gpt-5.5");
    expect(d.sourceStatus).toBe("unsupported");
    expect(d.reasonCodes).toEqual(["semantic_judge_reason:x", "low_overlap"]);
  });

  it("passes an unavailable Maybe straight through with its exact reason (never a failure)", () => {
    const d = describeSemantic(unavailable("Semantic grounding was not captured for this historical artifact."));
    expect(isGroundingUnavailable(d)).toBe(true);
    if (!isGroundingUnavailable(d)) return;
    expect(d.reason).toBe("Semantic grounding was not captured for this historical artifact.");
  });
});

describe("describeCurrentPolicy / describeHistoricalDecision", () => {
  it("a deterministic block is the failed role and the literal label 'Blocked', never the human role", () => {
    const d = describeCurrentPolicy(
      available({ blocked: true, policyName: "ARGUS semantic remediation gate", reason: "V3: failure_mechanism is 'unsupported'." }),
    );
    if (isGroundingUnavailable(d)) throw new Error("expected a presentation");
    expect(d.headline).toBe("Blocked");
    expect(d.verb).toBe("Action blocked");
    expect(d.role).toBe("failed");
    expect(d.gate).toBe("current-policy");
    expect(d.policyName).toBe("ARGUS semantic remediation gate");
    expect(d.note).toMatch(/separate decision gate/i);
  });

  it("a non-block is the supported role and the literal label 'Not blocked'", () => {
    const d = describeCurrentPolicy(available({ blocked: false, policyName: "ARGUS semantic remediation gate", reason: "supported" }));
    if (isGroundingUnavailable(d)) throw new Error("expected a presentation");
    expect(d.headline).toBe("Not blocked");
    expect(d.role).toBe("supported");
  });

  it("the historical decision is labelled a distinct gate and carries no policy name", () => {
    const d = describeHistoricalDecision(available({ blocked: true, reason: "Historical remediation was blocked." }));
    if (isGroundingUnavailable(d)) throw new Error("expected a presentation");
    expect(d.gate).toBe("historical");
    expect(d.policyName).toBeNull();
  });

  it("an unavailable policy Maybe passes its exact reason through", () => {
    const d = describeCurrentPolicy(unavailable("A current policy evaluation requires a semantic grounding (V3) verdict for this assertion, which is not available."));
    expect(isGroundingUnavailable(d)).toBe(true);
    if (!isGroundingUnavailable(d)) return;
    expect(d.reason).toMatch(/requires a semantic grounding \(V3\) verdict/);
  });
});

describe("describeAggregateStructuralStatus (Theater Inspector)", () => {
  it("null in, null out (caller renders nothing)", () => {
    expect(describeAggregateStructuralStatus(null)).toBeNull();
  });

  it("normalises the verbatim showcase grounding_status string via the shared V2 normalizer", () => {
    const d = describeAggregateStructuralStatus("valid (ARGUS_CAUSAL_GROUNDING_V2 applied to V3 fields)");
    expect(d).toEqual({
      headline: "Structurally valid",
      role: "supported",
      sourceText: "valid (ARGUS_CAUSAL_GROUNDING_V2 applied to V3 fields)",
    });
  });

  it("maps the live 'ok' token to structurally valid and 'grounding_invalid' to structurally invalid", () => {
    expect(describeAggregateStructuralStatus("ok")?.role).toBe("supported");
    expect(describeAggregateStructuralStatus("ok")?.headline).toBe("Structurally valid");
    expect(describeAggregateStructuralStatus("grounding_invalid")?.role).toBe("failed");
    expect(describeAggregateStructuralStatus("grounding_invalid")?.headline).toBe("Structurally invalid");
  });

  it("keeps 'generation_failed' and 'skipped_*' as calm unavailable, never a failure or a positive default", () => {
    expect(describeAggregateStructuralStatus("generation_failed")).toMatchObject({ role: "unavailable", headline: "Hypothesis not generated" });
    expect(describeAggregateStructuralStatus("skipped_disabled")).toMatchObject({ role: "unavailable", headline: "Not evaluated" });
    expect(describeAggregateStructuralStatus("skipped_no_v3_hypothesis")).toMatchObject({ role: "unavailable", headline: "Not evaluated" });
  });

  it("an unrecognised encoding falls safe to unavailable / 'Not assessable', preserving the raw string", () => {
    const d = describeAggregateStructuralStatus("wat");
    expect(d).toEqual({ headline: "Not assessable", role: "unavailable", sourceText: "wat" });
  });
});
