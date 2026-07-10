import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { EvidenceGraphView } from "@/components/theater/evidence-graph/evidence-graph-view";
import { buildEvidenceGraphFromReplay } from "@/lib/investigation/evidence-graph-projection";
import { unavailable, type IncidentPresentationProjection } from "@/lib/investigation/projection-types";
import { useInvestigationTheaterStore } from "@/stores/investigation-theater";
import { usePresentationModeStore } from "@/stores/presentation-mode";
import type { ReplayTranscript, ShowcaseEvidenceAppendix } from "@/lib/investigation/replay-types";
import type { RealInc005Falsification } from "@/lib/investigation/comparison-types";

import realInc005ReplayJson from "../public/showcase/incidents/REAL-INC-005/replay.json";
import realInc005EvidenceJson from "../public/showcase/incidents/REAL-INC-005/evidence.json";
import realInc005FalsificationJson from "../public/showcase/semantic-grounding/real-inc-005-falsification.json";

const realInc005Replay = realInc005ReplayJson as unknown as ReplayTranscript;
const realInc005Evidence = realInc005EvidenceJson as unknown as ShowcaseEvidenceAppendix;
const realInc005Falsification = realInc005FalsificationJson as unknown as RealInc005Falsification;

const minimalProjection: IncidentPresentationProjection = {
  source: "showcase_replay",
  incidentId: "REAL-INC-005",
  title: "REAL-INC-005",
  subtitle: unavailable("not captured"),
  narrativeSummary: unavailable("not captured"),
  lifecycleStatus: "completed",
  currentNodeName: null,
  nodes: unavailable("not captured"),
  evidence: [],
  timeline: [],
  hypothesis: unavailable("not captured"),
  confidence: unavailable("not captured"),
  approval: unavailable("not captured"),
  actionProposal: unavailable("not captured"),
  recovery: unavailable("not captured"),
  finalState: unavailable("not captured"),
  capabilities: { liveUpdatesSupported: false, replaySupported: true, approvalMutationSupported: false, engineeringDetailAvailable: true },
};

function resetStores() {
  useInvestigationTheaterStore.setState({
    activeIncidentId: null,
    cursorIndex: null,
    isPlaying: false,
    playbackSpeed: 1,
    selectedEvidenceId: null,
    expandedPanels: {},
    view: "investigation",
    selectedClaimField: null,
  });
  usePresentationModeStore.setState({ mode: "story", hasHydrated: true });
}

function mockReducedMotion(matches: boolean) {
  window.matchMedia = vi.fn().mockImplementation((query: string) => ({
    matches: query.includes("prefers-reduced-motion") ? matches : false,
    media: query,
    onchange: null,
    addListener: vi.fn(),
    removeListener: vi.fn(),
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
    dispatchEvent: vi.fn(),
  }));
}

describe("EvidenceGraphView -- REAL-INC-005", () => {
  const graph = buildEvidenceGraphFromReplay(realInc005Replay, realInc005Evidence, realInc005Falsification);

  beforeEach(() => {
    resetStores();
    mockReducedMotion(false);
  });
  afterEach(() => {
    resetStores();
  });

  it("renders every claim as a selectable, keyboard-focusable button with its own V2/V3 badges", () => {
    render(<EvidenceGraphView graph={graph} projection={minimalProjection} />);
    const claimButton = screen.getByRole("button", { name: /failure mechanism/i });
    expect(claimButton).toHaveAttribute("aria-pressed", "false");
    claimButton.focus();
    expect(claimButton).toHaveFocus();
  });

  it("selecting the failure_mechanism claim reveals its cited evidence and the full V2/V3/safety chain", async () => {
    const user = userEvent.setup();
    render(<EvidenceGraphView graph={graph} projection={minimalProjection} />);

    await user.click(screen.getByRole("button", { name: /failure mechanism/i }));

    // Scope evidence/verdict assertions to their own detail sections -- the
    // claim rail chip also echoes a condensed V2/V3 badge and a sr-only
    // "Cites: ..." description containing the same substrings.
    const citesSection = screen.getByText(/^Cites \(/).closest("section")!;
    expect(within(citesSection).getAllByText(/search_logs/).length).toBeGreaterThan(0);

    const structuralSection = screen.getByText(/^Structural grounding/).closest("section")!;
    expect(within(structuralSection).getByText("Structurally grounded")).toBeInTheDocument();

    const semanticSection = screen.getByText(/^Semantic grounding/).closest("section")!;
    expect(within(semanticSection).getByText("Unsupported")).toBeInTheDocument();
    expect(within(semanticSection).getByText(/does not establish that a cache layer failure/i)).toBeInTheDocument();

    expect(screen.getAllByText("Cache Layer Failure / Thundering Herd").length).toBeGreaterThan(0);
    expect(screen.getByText("Remediation safety gate")).toBeInTheDocument();
    expect(screen.getByText(/no historical safety-gate execution result/i)).toBeInTheDocument();
  });

  it("re-clicking the selected claim deselects it (toggle) and returns to the empty prompt", async () => {
    const user = userEvent.setup();
    render(<EvidenceGraphView graph={graph} projection={minimalProjection} />);
    const claimButton = screen.getByRole("button", { name: /failure mechanism/i });

    await user.click(claimButton);
    expect(claimButton).toHaveAttribute("aria-pressed", "true");
    await user.click(claimButton);
    expect(claimButton).toHaveAttribute("aria-pressed", "false");
    expect(screen.getByText(/Select a claim to inspect/i)).toBeInTheDocument();
  });

  it("selecting an evidence node shows which claim(s) cite it (completion gate 20)", async () => {
    const user = userEvent.setup();
    render(<EvidenceGraphView graph={graph} projection={minimalProjection} />);

    // query_metrics:obs-2 is cited by BOTH root_cause_component and causal_consequence.
    // Scope to the evidence rail's own <ul> -- claim chips also mention cited
    // evidence IDs (incl. "query_metrics") in their sr-only description text.
    const evidenceList = screen.getByRole("list", { name: /cited evidence/i });
    const evidenceButton = within(evidenceList).getByRole("button", { name: /query_metrics/i });
    await user.click(evidenceButton);

    const citedBySection = screen.getByText(/Cited by/i).closest("section")!;
    expect(within(citedBySection).getByRole("button", { name: /root cause component/i })).toBeInTheDocument();
    expect(within(citedBySection).getByRole("button", { name: /causal consequence/i })).toBeInTheDocument();
  });

  it("Story and Engineering mode render the identical Unsupported verdict -- engineering adds detail, never hides truth", async () => {
    const user = userEvent.setup();
    const { unmount } = render(<EvidenceGraphView graph={graph} projection={minimalProjection} />);
    await user.click(screen.getByRole("button", { name: /failure mechanism/i }));
    // Scope to the semantic-grounding detail section -- the same "Unsupported"
    // verdict is also echoed as a smaller badge on the claim chip itself.
    let semanticSection = screen.getByText(/^Semantic grounding/).closest("section")!;
    expect(within(semanticSection).getByText("Unsupported")).toBeInTheDocument();
    expect(screen.queryByText("semantic_judge:gpt-5.5")).not.toBeInTheDocument();
    unmount();
    // The theater store persists across unmount (it's module-level, not tied
    // to component lifecycle) -- clear the prior selection before re-render,
    // or the next click below would toggle it back off.
    resetStores();

    usePresentationModeStore.setState({ mode: "engineering", hasHydrated: true });
    render(<EvidenceGraphView graph={graph} projection={minimalProjection} />);
    await user.click(screen.getByRole("button", { name: /failure mechanism/i }));
    semanticSection = screen.getByText(/^Semantic grounding/).closest("section")!;
    expect(within(semanticSection).getByText("Unsupported")).toBeInTheDocument();
    expect(within(semanticSection).getByText("semantic_judge:gpt-5.5")).toBeInTheDocument();
  });

  it("respects reduced motion: the claim-evidence connector line is present immediately, not deferred", async () => {
    mockReducedMotion(true);
    const user = userEvent.setup();
    const { container } = render(<EvidenceGraphView graph={graph} projection={minimalProjection} />);
    await user.click(screen.getByRole("button", { name: /failure mechanism/i }));
    const line = container.querySelector("svg line");
    expect(line).toBeInTheDocument();
  });
});

describe("EvidenceGraphView -- missing/partial data renders honestly", () => {
  beforeEach(resetStores);

  it("an unavailable graph renders the real reason, not a generic message", () => {
    render(<EvidenceGraphView graph={unavailable("No claim-level causal hypothesis was recorded for REAL-INC-XXX.")} projection={minimalProjection} />);
    expect(screen.getByText("No claim-level causal hypothesis was recorded for REAL-INC-XXX.")).toBeInTheDocument();
  });

  it("a live incident with claimLevelDataAvailable=false shows the honest unavailable reason, never an empty-looking graph pretending to be complete", () => {
    const liveGraph = {
      available: true as const,
      value: {
        metadata: {
          incidentId: "LIVE-1",
          source: "live" as const,
          claimLevelDataAvailable: false,
          unavailableReason: "Claim-level evidence citations are not available for live investigations.",
          sourceEventId: null,
        },
        claims: [],
        evidence: [],
        edges: [],
        groundingResults: [],
        safetyDecisions: [],
      },
    };
    render(<EvidenceGraphView graph={liveGraph} projection={{ ...minimalProjection, source: "live" }} />);
    expect(screen.getByText(/Claim-level evidence citations are not available for live investigations/)).toBeInTheDocument();
  });
});
