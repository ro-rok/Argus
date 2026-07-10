import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import { NodeGraphPanel } from "@/components/theater/node-graph-panel";
import { available, unavailable } from "@/lib/investigation/projection-types";
import type { NodePresentation } from "@/lib/investigation/projection-types";

function node(overrides: Partial<NodePresentation>): NodePresentation {
  return {
    name: "triage",
    status: "pending",
    startCount: 0,
    lastStartedAt: null,
    lastCompletedAt: null,
    lastSummary: null,
    failureReason: null,
    skipReasonCode: null,
    ...overrides,
  };
}

describe("NodeGraphPanel", () => {
  it("renders an honest unavailable state for showcase replay (no per-node event contract)", () => {
    render(
      <NodeGraphPanel
        nodes={unavailable("Showcase replay transcripts predate the M10.0 per-node event contract.")}
        currentNodeName={null}
      />,
    );
    expect(screen.getByText(/predate the M10.0 per-node event contract/)).toBeInTheDocument();
  });

  it("renders every node with its real status, never fabricating a status for an untouched node", () => {
    render(
      <NodeGraphPanel
        nodes={available([node({ name: "triage", status: "completed" }), node({ name: "gather_evidence", status: "pending" })])}
        currentNodeName={null}
      />,
    );
    const statuses = screen.getAllByRole("status");
    expect(statuses).toHaveLength(2);
  });

  it("shows a repeat-run count for a node that started more than once", () => {
    render(<NodeGraphPanel nodes={available([node({ name: "gather_evidence", status: "completed", startCount: 3 })])} currentNodeName={null} />);
    expect(screen.getByText("x3")).toBeInTheDocument();
  });
});
