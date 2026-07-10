import { describe, expect, it, vi, afterEach } from "vitest";
import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { renderWithQueryClient } from "./test-utils";
import { GroundingCaseStudySection } from "@/components/homepage/grounding-case-study-section";
import { fixtures } from "./homepage-fixtures";

/** Component-level proof that `GroundingCaseStudySection` renders whatever
 * `buildGroundingCaseStudy` derives -- never a hardcoded verdict -- by
 * mutating the real bundled REAL-INC-005 artifacts and observing the
 * rendered badge change accordingly. */
function mockGroundingRoutes(overrides: Record<string, unknown> = {}) {
  const routes: Record<string, unknown> = {
    "/showcase/incidents/REAL-INC-005/replay.json": fixtures.realInc005Replay,
    "/showcase/incidents/REAL-INC-005/evidence.json": fixtures.realInc005Evidence,
    "/showcase/semantic-grounding/real-inc-005-falsification.json": fixtures.realInc005Falsification,
    ...overrides,
  };
  vi.stubGlobal(
    "fetch",
    vi.fn().mockImplementation(async (input: string | URL) => {
      const path = typeof input === "string" ? input : input.toString();
      const body = routes[path];
      if (body === undefined) return { ok: false, status: 404, json: async () => ({}) };
      return { ok: true, status: 200, json: async () => body };
    }),
  );
}

function withMutatedGroundingStatus(newGroundingStatus: string) {
  return {
    ...fixtures.realInc005Replay,
    timeline_events: fixtures.realInc005Replay.timeline_events.map((event) =>
      event.event_id === "evt-16" ? { ...event, grounding_status: newGroundingStatus } : event,
    ),
  };
}

async function advanceToSemanticStep() {
  const user = userEvent.setup();
  await user.click(await screen.findByRole("button", { name: /Show cited evidence/i }));
  await user.click(await screen.findByRole("button", { name: /Run structural check/i }));
  await user.click(await screen.findByRole("button", { name: /Run semantic check/i }));
}

describe("GroundingCaseStudySection badge semantics", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("renders the current accepted case as structurally grounded (V2) and unsupported (V3)", async () => {
    mockGroundingRoutes();
    renderWithQueryClient(<GroundingCaseStudySection />);
    await advanceToSemanticStep();

    expect(await screen.findByText("Structurally grounded")).toBeInTheDocument();
    expect(screen.getByText("Unsupported")).toBeInTheDocument();
  });

  it("changing the real V2 grounding_status input to 'invalid' changes the rendered V2 badge to 'Structurally invalid'", async () => {
    mockGroundingRoutes({
      "/showcase/incidents/REAL-INC-005/replay.json": withMutatedGroundingStatus("invalid (ARGUS_CAUSAL_GROUNDING_V2)"),
    });
    renderWithQueryClient(<GroundingCaseStudySection />);
    await advanceToSemanticStep();

    expect(await screen.findByText("Structurally invalid")).toBeInTheDocument();
    expect(screen.queryByText("Structurally grounded")).not.toBeInTheDocument();
  });

  it("an unrecognized grounding_status encoding fails safe in the UI, never rendering a positive-looking default", async () => {
    mockGroundingRoutes({
      "/showcase/incidents/REAL-INC-005/replay.json": withMutatedGroundingStatus("some unrecognized encoding"),
    });
    renderWithQueryClient(<GroundingCaseStudySection />);
    await advanceToSemanticStep();

    expect(await screen.findByText("Structural grounding not assessable")).toBeInTheDocument();
    expect(screen.queryByText("Structurally grounded")).not.toBeInTheDocument();
  });

  it("changing the real V3 semantic-support-status input changes the rendered V3 badge from 'Unsupported' to 'Supported'", async () => {
    mockGroundingRoutes({
      "/showcase/semantic-grounding/real-inc-005-falsification.json": {
        ...fixtures.realInc005Falsification,
        failure_mechanism: {
          ...fixtures.realInc005Falsification.failure_mechanism,
          v3_semantic_support_status: "supported",
        },
      },
    });
    renderWithQueryClient(<GroundingCaseStudySection />);
    await advanceToSemanticStep();

    expect(await screen.findByText("Supported")).toBeInTheDocument();
    expect(screen.queryByText("Unsupported")).not.toBeInTheDocument();
  });
});
