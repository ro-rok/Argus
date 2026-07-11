import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import { ClaimDetailChain } from "@/components/theater/evidence-graph/evidence-graph-detail";
import { available, unavailable } from "@/lib/investigation/projection-types";
import type { EvidenceGraphProjection } from "@/lib/investigation/evidence-graph-types";

/**
 * M10.6 Phase D regression: a deterministic policy block is a machine
 * decision, not a human-approval boundary; it must never resolve to the
 * gold "pending_human" semantic role. This constructs a synthetic
 * projection with both a blocked historical decision and a blocked current
 * policy evaluation, and asserts the rendered badge carries the red
 * "failed" role classes, never the gold "human" ones, while the visible
 * label still literally reads "Blocked".
 */

function buildProjection(): EvidenceGraphProjection {
  return {
    metadata: {
      incidentId: "TEST-INC",
      source: "showcase_replay",
      claimLevelDataAvailable: true,
      unavailableReason: null,
      sourceEventId: "evt-1",
    },
    claims: [
      {
        assertionField: "failure_mechanism",
        value: "Test claim value",
        evidenceIds: [],
        uncertainty: null,
        sourceEventId: "evt-1",
        contractVersion: "causal_hypothesis_v3",
      },
    ],
    evidence: [],
    edges: [],
    groundingResults: [
      {
        claimField: "failure_mechanism",
        structural: unavailable("not evaluated"),
        semantic: unavailable("not evaluated"),
      },
    ],
    safetyDecisions: [
      {
        claimField: "failure_mechanism",
        historicalDecision: available({ blocked: true, reason: "Historical remediation was blocked." }),
        policyEvaluation: available({ blocked: true, policyName: "semantic_grounding_remediation_block_reason", reason: "Current policy blocks this claim." }),
      },
    ],
  };
}

describe("ClaimDetailChain: deterministic policy block semantic color", () => {
  it("renders a blocked historical decision and blocked policy evaluation with the failed (red) role, never the human (gold) role", () => {
    const graph = buildProjection();
    render(<ClaimDetailChain graph={graph} claimField="failure_mechanism" isEngineering={false} />);

    const blockedBadges = screen.getAllByText("Blocked");
    expect(blockedBadges).toHaveLength(2);

    for (const badge of blockedBadges) {
      const pill = badge.closest('[role="status"]');
      expect(pill).not.toBeNull();
      expect(pill!.className).toContain("text-semantic-failed");
      expect(pill!.className).not.toContain("text-semantic-human");
    }
  });

  it("renders a non-blocked policy evaluation with the supported (emerald) role and the literal label 'Not blocked'", () => {
    const graph = buildProjection();
    graph.safetyDecisions[0] = {
      claimField: "failure_mechanism",
      historicalDecision: available({ blocked: false, reason: "Historical remediation was not blocked." }),
      policyEvaluation: available({ blocked: false, policyName: "semantic_grounding_remediation_block_reason", reason: "Current policy does not block this claim." }),
    };

    render(<ClaimDetailChain graph={graph} claimField="failure_mechanism" isEngineering={false} />);

    const notBlockedBadges = screen.getAllByText("Not blocked");
    expect(notBlockedBadges).toHaveLength(2);
    for (const badge of notBlockedBadges) {
      const pill = badge.closest('[role="status"]');
      expect(pill!.className).toContain("text-semantic-supported");
    }
  });
});
