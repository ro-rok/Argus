import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { screen } from "@testing-library/react";
import { renderWithQueryClient } from "@/tests/test-utils";
import { useInvestigationTheaterStore } from "@/stores/investigation-theater";
import { usePresentationModeStore } from "@/stores/presentation-mode";

import { GroundingTab } from "@/components/lab/grounding-tab";
import { ModelsTab } from "@/components/lab/models-tab";
import { RetrievalTab } from "@/components/lab/retrieval-tab";
import { EvaluationTab } from "@/components/lab/evaluation-tab";
import { FailureAnalysisTab } from "@/components/lab/failure-analysis-tab";

import manifest from "../public/showcase/manifest.json";
import inc003Summary from "../public/showcase/incidents/REAL-INC-003/summary.json";
import inc003Replay from "../public/showcase/incidents/REAL-INC-003/replay.json";
import inc003Evidence from "../public/showcase/incidents/REAL-INC-003/evidence.json";
import inc005Summary from "../public/showcase/incidents/REAL-INC-005/summary.json";
import inc005Replay from "../public/showcase/incidents/REAL-INC-005/replay.json";
import inc005Evidence from "../public/showcase/incidents/REAL-INC-005/evidence.json";
import inc005Forensic from "../public/showcase/incidents/REAL-INC-005/forensic.json";
import evalSummary from "../public/showcase/semantic-grounding/eval-summary.json";
import inc001Falsification from "../public/showcase/semantic-grounding/real-inc-001-falsification.json";
import inc005Falsification from "../public/showcase/semantic-grounding/real-inc-005-falsification.json";
import limitations from "../public/showcase/limitations.json";
import modelValidationSummary from "../public/showcase/model-validation/summary.json";
import m96ShadowSummary from "../public/showcase/model-validation/m9_6_shadow_summary.json";
import m96ShadowComparison from "../public/showcase/comparisons/model_comparison_by_incident_m9_6.json";
import embeddingSummary from "../public/showcase/model-validation/embedding_summary.json";
import phaseBEvidence from "../public/showcase/retrieval/retrieval_examples.json";
import multiScenarioComparison from "../public/showcase/comparisons/multi_scenario_real_incident_comparison.json";

/** Every real showcase route the five Lab tabs collectively fetch --
 * extends the homepage's `mockShowcaseFetch` pattern with the M10.5 routes,
 * always serving the real bundled JSON, never a synthetic payload. */
const ROUTES: Record<string, unknown> = {
  "/showcase/manifest.json": manifest,
  "/showcase/incidents/REAL-INC-003/summary.json": inc003Summary,
  "/showcase/incidents/REAL-INC-003/replay.json": inc003Replay,
  "/showcase/incidents/REAL-INC-003/evidence.json": inc003Evidence,
  "/showcase/incidents/REAL-INC-005/summary.json": inc005Summary,
  "/showcase/incidents/REAL-INC-005/replay.json": inc005Replay,
  "/showcase/incidents/REAL-INC-005/evidence.json": inc005Evidence,
  "/showcase/incidents/REAL-INC-005/forensic.json": inc005Forensic,
  "/showcase/semantic-grounding/eval-summary.json": evalSummary,
  "/showcase/semantic-grounding/real-inc-001-falsification.json": inc001Falsification,
  "/showcase/semantic-grounding/real-inc-005-falsification.json": inc005Falsification,
  "/showcase/limitations.json": limitations,
  "/showcase/model-validation/summary.json": modelValidationSummary,
  "/showcase/model-validation/m9_6_shadow_summary.json": m96ShadowSummary,
  "/showcase/comparisons/model_comparison_by_incident_m9_6.json": m96ShadowComparison,
  "/showcase/model-validation/embedding_summary.json": embeddingSummary,
  "/showcase/retrieval/retrieval_examples.json": phaseBEvidence,
  "/showcase/comparisons/multi_scenario_real_incident_comparison.json": multiScenarioComparison,
};

function mockAllLabFetch() {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockImplementation(async (input: string | URL) => {
      const path = typeof input === "string" ? input : input.toString();
      const body = ROUTES[path];
      if (body === undefined) {
        return { ok: false, status: 404, json: async () => ({}) };
      }
      return { ok: true, status: 200, json: async () => body };
    }),
  );
}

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

function mockReducedMotion() {
  window.matchMedia = vi.fn().mockImplementation((query: string) => ({
    matches: query.includes("prefers-reduced-motion"),
    media: query,
    onchange: null,
    addListener: vi.fn(),
    removeListener: vi.fn(),
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
    dispatchEvent: vi.fn(),
  }));
}

describe("Engineering takeaways -- each technical Lab section carries its own", () => {
  beforeEach(() => {
    mockAllLabFetch();
    resetStores();
    mockReducedMotion();
  });
  afterEach(() => {
    vi.unstubAllGlobals();
    resetStores();
  });

  it("Grounding: structural validity is not semantic support", async () => {
    renderWithQueryClient(<GroundingTab />);
    const takeaway = await screen.findByLabelText("Engineering takeaway", {}, { timeout: 5000 });
    expect(takeaway).toHaveTextContent(/structural guarantee/i);
    expect(takeaway).toHaveTextContent(/semantic grounding is required/i);
  });

  it("Models: no single leaderboard score", async () => {
    renderWithQueryClient(<ModelsTab />);
    const takeaway = await screen.findByLabelText("Engineering takeaway", {}, { timeout: 5000 });
    expect(takeaway).toHaveTextContent(/cannot be reduced to one leaderboard score/i);
  });

  it("Retrieval: hybrid RRF retained for strongest recall@3", async () => {
    renderWithQueryClient(<RetrievalTab />);
    const takeaway = await screen.findByLabelText("Engineering takeaway", {}, { timeout: 5000 });
    expect(takeaway).toHaveTextContent(/hybrid rrf was retained/i);
    expect(takeaway).toHaveTextContent(/strongest recall@3/i);
  });

  it("Evaluation: metrics are not collapsed into one accuracy number", async () => {
    renderWithQueryClient(<EvaluationTab />);
    const takeaway = await screen.findByLabelText("Engineering takeaway", {}, { timeout: 5000 });
    expect(takeaway).toHaveTextContent(/does not collapse/i);
    expect(takeaway).toHaveTextContent(/not_assessable/i);
  });

  it("Failure Analysis: missing observability can produce plausible wrong reasoning", async () => {
    renderWithQueryClient(<FailureAnalysisTab />);
    const takeaway = await screen.findByLabelText("Engineering takeaway", {}, { timeout: 5000 });
    expect(takeaway).toHaveTextContent(/missing observability/i);
    expect(takeaway).toHaveTextContent(/inspectable instead of invisible/i);
  });
});
