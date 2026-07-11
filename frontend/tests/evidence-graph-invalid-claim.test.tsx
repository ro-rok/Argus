import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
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

/**
 * M10.6 Phase E regression: `?claim=` deep links must never leave the
 * Evidence Graph store pointing at a nonexistent claim. Covers both the
 * `EvidenceGraphView` render-time cleanup effect and the `?claim=`<->store
 * URL sync hook it composes with, per the milestone's four required cases:
 * valid claim restores correctly, invalid claim clears safely, switching
 * incident resets a stale claim, and a valid deep link still works after
 * hardening.
 */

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

describe("EvidenceGraphView: invalid ?claim= deep link recovery", () => {
  const graph = buildEvidenceGraphFromReplay(realInc005Replay, realInc005Evidence, realInc005Falsification);

  beforeEach(resetStores);
  afterEach(resetStores);

  it("an invalid pre-selected claim clears itself and falls back to the empty-state prompt, never a misleading selected state", async () => {
    useInvestigationTheaterStore.setState({ selectedClaimField: "not_a_real_claim" });
    render(<EvidenceGraphView graph={graph} projection={minimalProjection} />);

    await waitFor(() => {
      expect(useInvestigationTheaterStore.getState().selectedClaimField).toBeNull();
    });
    expect(screen.getByText(/Select a claim to inspect/i)).toBeInTheDocument();
    expect(screen.queryByText(/^Cites \(/)).not.toBeInTheDocument();
  });

  it("a valid pre-selected claim (failure_mechanism) is preserved and renders its full detail chain; the fix does not clear real selections", async () => {
    useInvestigationTheaterStore.setState({ selectedClaimField: "failure_mechanism" });
    render(<EvidenceGraphView graph={graph} projection={minimalProjection} />);

    await waitFor(() => {
      expect(screen.getByText(/^Cites \(/)).toBeInTheDocument();
    });
    expect(useInvestigationTheaterStore.getState().selectedClaimField).toBe("failure_mechanism");
    const claimButton = screen.getByRole("button", { name: /failure mechanism/i });
    expect(claimButton).toHaveAttribute("aria-pressed", "true");
  });
});

describe("Investigation Theater store: switching incident resets a stale claim selection", () => {
  beforeEach(resetStores);
  afterEach(resetStores);

  it("setActiveIncident clears a stale (including invalid) selectedClaimField when the incident actually changes", () => {
    const store = useInvestigationTheaterStore.getState();
    store.setActiveIncident("REAL-INC-005");
    store.selectClaim("not_a_real_claim");
    expect(useInvestigationTheaterStore.getState().selectedClaimField).toBe("not_a_real_claim");

    store.setActiveIncident("REAL-INC-003");
    expect(useInvestigationTheaterStore.getState().selectedClaimField).toBeNull();
  });

  it("re-calling setActiveIncident with the SAME incident id is a no-op and does not clear an existing valid selection", () => {
    const store = useInvestigationTheaterStore.getState();
    store.setActiveIncident("REAL-INC-005");
    store.selectClaim("failure_mechanism");

    store.setActiveIncident("REAL-INC-005");
    expect(useInvestigationTheaterStore.getState().selectedClaimField).toBe("failure_mechanism");
  });
});

const routerReplace = vi.fn();
let mockSearchParamsString = "";

vi.mock("next/navigation", () => ({
  usePathname: () => "/incidents/REAL-INC-005",
  useRouter: () => ({ replace: routerReplace }),
  useSearchParams: () => new URLSearchParams(mockSearchParamsString),
}));

describe("useEvidenceGraphUrlState: URL<->store sync composes with the invalid-claim cleanup", () => {
  it("hydrates a valid ?claim= from the URL into the store on mount", async () => {
    resetStores();
    routerReplace.mockClear();
    mockSearchParamsString = "view=evidence-graph&claim=failure_mechanism";
    const { useEvidenceGraphUrlState } = await import("@/lib/hooks/use-evidence-graph-url-state");

    function Harness() {
      useEvidenceGraphUrlState("REAL-INC-005");
      return null;
    }
    render(<Harness />);

    await waitFor(() => {
      expect(useInvestigationTheaterStore.getState().selectedClaimField).toBe("failure_mechanism");
    });
    expect(useInvestigationTheaterStore.getState().view).toBe("evidence_graph");
  });

  it("once an invalid claim is cleared in the store, the URL sync strips ?claim= from the address bar", async () => {
    resetStores();
    routerReplace.mockClear();
    mockSearchParamsString = "view=evidence-graph&claim=not_a_real_claim";
    const { useEvidenceGraphUrlState } = await import("@/lib/hooks/use-evidence-graph-url-state");

    function Harness() {
      useEvidenceGraphUrlState("REAL-INC-005");
      return null;
    }
    render(<Harness />);

    await waitFor(() => {
      expect(useInvestigationTheaterStore.getState().selectedClaimField).toBe("not_a_real_claim");
    });

    // Simulate EvidenceGraphView's cleanup effect discovering the claim
    // does not exist on the real graph and clearing it.
    useInvestigationTheaterStore.getState().selectClaim(null);

    await waitFor(() => {
      const lastCall = routerReplace.mock.calls.at(-1);
      expect(lastCall).toBeDefined();
      const [nextUrl] = lastCall as [string, unknown];
      expect(nextUrl).not.toContain("claim=");
      expect(nextUrl).toContain("view=evidence-graph");
    });
  });
});
