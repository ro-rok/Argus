import { beforeEach, describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { TimelinePanel } from "@/components/theater/timeline-panel";
import { useInvestigationTheaterStore } from "@/stores/investigation-theater";
import type { TimelineEntryPresentation } from "@/lib/investigation/projection-types";

function entry(overrides: Partial<TimelineEntryPresentation>): TimelineEntryPresentation {
  return {
    id: "evt-0",
    sequence: 0,
    title: "Step",
    summary: "Something happened.",
    status: "observed",
    actor: "argus_agent",
    phaseOrEventType: "node.completed",
    provenanceClass: "runtime_observed",
    occurredAt: null,
    timestampRelativeMs: null,
    nodeName: null,
    evidenceIds: [],
    historicalUnavailableReason: null,
    raw: null,
    ...overrides,
  };
}

describe("TimelinePanel", () => {
  beforeEach(() => {
    useInvestigationTheaterStore.setState({ cursorIndex: null });
  });

  it("renders an honest empty state with no fabricated timeline entries", () => {
    render(<TimelinePanel entries={[]} />);
    expect(screen.getByText("No timeline events yet")).toBeInTheDocument();
  });

  it("renders every real timeline entry's title and summary", () => {
    render(
      <TimelinePanel
        entries={[
          entry({ id: "evt-0", sequence: 0, title: "Investigation started", summary: "Execution began." }),
          entry({ id: "evt-1", sequence: 1, title: "Step completed", summary: "Triage finished." }),
        ]}
      />,
    );
    expect(screen.getByText("Investigation started")).toBeInTheDocument();
    expect(screen.getByText("Step completed")).toBeInTheDocument();
    expect(screen.getByText("Triage finished.")).toBeInTheDocument();
  });

  it("surfaces a historical_unavailable reason honestly instead of omitting the entry", () => {
    render(
      <TimelinePanel
        entries={[
          entry({
            id: "evt-0",
            provenanceClass: "historical_unavailable",
            historicalUnavailableReason: "TriageResult is not persisted in this run's artifact schema.",
          }),
        ]}
      />,
    );
    expect(screen.getByText("TriageResult is not persisted in this run's artifact schema.")).toBeInTheDocument();
  });

  it("clicking a timeline entry sets the scrub cursor to that index", async () => {
    const user = userEvent.setup();
    render(
      <TimelinePanel
        entries={[
          entry({ id: "evt-0", sequence: 0, title: "First" }),
          entry({ id: "evt-1", sequence: 1, title: "Second" }),
          entry({ id: "evt-2", sequence: 2, title: "Third" }),
        ]}
      />,
    );
    await user.click(screen.getByText("First"));
    expect(useInvestigationTheaterStore.getState().cursorIndex).toBe(0);
  });

  it("clicking the last entry jumps back to the live tip (null cursor)", async () => {
    const user = userEvent.setup();
    useInvestigationTheaterStore.setState({ cursorIndex: 0 });
    render(
      <TimelinePanel
        entries={[entry({ id: "evt-0", sequence: 0, title: "First" }), entry({ id: "evt-1", sequence: 1, title: "Second" })]}
      />,
    );
    await user.click(screen.getByText("Second"));
    expect(useInvestigationTheaterStore.getState().cursorIndex).toBeNull();
  });
});
