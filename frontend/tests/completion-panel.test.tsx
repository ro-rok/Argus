import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import { CompletionPanel } from "@/components/theater/completion-panel";
import { available, unavailable } from "@/lib/investigation/projection-types";

describe("CompletionPanel", () => {
  it("surfaces the bounded failure reason from a live investigation's terminal event payload", () => {
    render(
      <CompletionPanel
        finalState={available({
          status: "failed",
          resolutionStatus: null,
          trustLevel: null,
          postmortem: null,
          eventPayload: { safe_failure_reason: "investigation_failed" },
        })}
        recovery={unavailable("No recovery criteria were defined before this investigation failed.")}
      />,
    );
    expect(screen.getByText("Why it stopped")).toBeInTheDocument();
    expect(screen.getByText("investigation_failed")).toBeInTheDocument();
  });

  it("surfaces the bounded escalation reason", () => {
    render(
      <CompletionPanel
        finalState={available({
          status: "escalated",
          resolutionStatus: null,
          trustLevel: null,
          postmortem: null,
          eventPayload: { reason: "Confidence remained below the escalation threshold after three evidence rounds." },
        })}
        recovery={unavailable("Recovery was not verified before escalation.")}
      />,
    );
    expect(screen.getByText("Why it stopped")).toBeInTheDocument();
    expect(screen.getByText(/Confidence remained below the escalation threshold/)).toBeInTheDocument();
  });

  it("renders no 'Why it stopped' block when no reason text is present, never fabricating one", () => {
    render(
      <CompletionPanel
        finalState={available({ status: "completed", resolutionStatus: "verified_resolution", trustLevel: "high", postmortem: "text", eventPayload: { final_status: "completed" } })}
        recovery={unavailable("Recovery check pending.")}
      />,
    );
    expect(screen.queryByText("Why it stopped")).not.toBeInTheDocument();
  });

  it("renders showcase replay's differently-shaped finalState without crashing and without inventing a reason", () => {
    render(
      <CompletionPanel
        finalState={available({ finalState: { status: "completed" }, evaluationSummary: {}, forensicSummary: {}, knownLimitations: [], historicalLimitations: [] })}
        recovery={unavailable("Not applicable to this replay.")}
      />,
    );
    expect(screen.queryByText("Why it stopped")).not.toBeInTheDocument();
  });

  it("renders an honest unavailable state when the investigation has not reached a terminal state", () => {
    render(<CompletionPanel finalState={unavailable("This investigation has not reached a terminal state yet.")} recovery={unavailable("Recovery has not been evaluated yet.")} />);
    expect(screen.getByText("This investigation has not reached a terminal state yet.")).toBeInTheDocument();
  });
});
