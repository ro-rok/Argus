import { vi } from "vitest";

import manifest from "../public/showcase/manifest.json";
import realInc001Summary from "../public/showcase/incidents/REAL-INC-001/summary.json";
import realInc001Replay from "../public/showcase/incidents/REAL-INC-001/replay.json";
import realInc002Summary from "../public/showcase/incidents/REAL-INC-002/summary.json";
import realInc003Summary from "../public/showcase/incidents/REAL-INC-003/summary.json";
import realInc003Replay from "../public/showcase/incidents/REAL-INC-003/replay.json";
import realInc003Evidence from "../public/showcase/incidents/REAL-INC-003/evidence.json";
import realInc004Summary from "../public/showcase/incidents/REAL-INC-004/summary.json";
import realInc005Summary from "../public/showcase/incidents/REAL-INC-005/summary.json";
import realInc005Replay from "../public/showcase/incidents/REAL-INC-005/replay.json";
import realInc005Evidence from "../public/showcase/incidents/REAL-INC-005/evidence.json";
import multiScenarioComparison from "../public/showcase/comparisons/multi_scenario_real_incident_comparison.json";
import engineeringEvolution from "../public/showcase/comparisons/real_inc_001_002_003_evolution.json";
import semanticGroundingEvalSummary from "../public/showcase/semantic-grounding/eval-summary.json";
import realInc005Falsification from "../public/showcase/semantic-grounding/real-inc-005-falsification.json";

/** The real, bundled REAL-INC-003 and REAL-INC-005 artifacts, imported
 * directly -- every homepage test exercises this exact data, never a
 * synthetic stand-in. */
export const fixtures = {
  manifest,
  realInc001Summary,
  realInc001Replay,
  realInc002Summary,
  realInc003Summary,
  realInc003Replay,
  realInc003Evidence,
  realInc004Summary,
  realInc005Summary,
  realInc005Replay,
  realInc005Evidence,
  multiScenarioComparison,
  engineeringEvolution,
  semanticGroundingEvalSummary,
  realInc005Falsification,
};

const ROUTES: Record<string, unknown> = {
  "/showcase/manifest.json": manifest,
  "/showcase/incidents/REAL-INC-001/summary.json": realInc001Summary,
  "/showcase/incidents/REAL-INC-001/replay.json": realInc001Replay,
  "/showcase/incidents/REAL-INC-002/summary.json": realInc002Summary,
  "/showcase/incidents/REAL-INC-003/summary.json": realInc003Summary,
  "/showcase/incidents/REAL-INC-003/replay.json": realInc003Replay,
  "/showcase/incidents/REAL-INC-003/evidence.json": realInc003Evidence,
  "/showcase/incidents/REAL-INC-004/summary.json": realInc004Summary,
  "/showcase/incidents/REAL-INC-005/summary.json": realInc005Summary,
  "/showcase/incidents/REAL-INC-005/replay.json": realInc005Replay,
  "/showcase/incidents/REAL-INC-005/evidence.json": realInc005Evidence,
  "/showcase/comparisons/multi_scenario_real_incident_comparison.json": multiScenarioComparison,
  "/showcase/comparisons/real_inc_001_002_003_evolution.json": engineeringEvolution,
  "/showcase/semantic-grounding/eval-summary.json": semanticGroundingEvalSummary,
  "/showcase/semantic-grounding/real-inc-005-falsification.json": realInc005Falsification,
};

/** Stubs `fetch` to serve the real bundled showcase JSON by path -- the same
 * static assets the browser would request, never a synthetic mock payload. */
export function mockShowcaseFetch() {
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
