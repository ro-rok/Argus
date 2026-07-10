/**
 * M10.2 Phase C (showcase track): typed fetchers for the static,
 * hash-verified `ARGUS_SHOWCASE_PACKAGE_V1` demo assets bundled at
 * `public/showcase/` (see `scripts/sync-showcase-assets.mjs`). These are
 * same-origin `fetch()` calls against Next.js static file serving --
 * genuinely zero backend calls, per the original M9 "Demo & Showcase"
 * architecture.
 */

import type { ReplayTranscript, ShowcaseEvidenceAppendix, ShowcaseIncidentSummary, ShowcaseManifest } from "@/lib/investigation/replay-types";
import type {
  EngineeringEvolutionComparison,
  MultiScenarioComparison,
  RealInc005Falsification,
  SemanticGroundingEvalSummary,
} from "@/lib/investigation/comparison-types";

export class ShowcaseAssetError extends Error {
  constructor(
    message: string,
    public readonly path: string,
  ) {
    super(message);
    this.name = "ShowcaseAssetError";
  }
}

async function requestStaticJson<T>(path: string): Promise<T> {
  let response: Response;
  try {
    response = await fetch(path, { cache: "force-cache" });
  } catch {
    throw new ShowcaseAssetError(`Network request for ${path} failed.`, path);
  }
  if (!response.ok) {
    throw new ShowcaseAssetError(`Showcase asset ${path} responded with status ${response.status}.`, path);
  }
  return (await response.json()) as T;
}

export async function listShowcaseIncidents(): Promise<ShowcaseManifest> {
  return requestStaticJson<ShowcaseManifest>("/showcase/manifest.json");
}

export async function getShowcaseSummary(incidentId: string): Promise<ShowcaseIncidentSummary> {
  return requestStaticJson<ShowcaseIncidentSummary>(`/showcase/incidents/${encodeURIComponent(incidentId)}/summary.json`);
}

export async function getShowcaseReplay(incidentId: string): Promise<ReplayTranscript> {
  return requestStaticJson<ReplayTranscript>(`/showcase/incidents/${encodeURIComponent(incidentId)}/replay.json`);
}

export async function getShowcaseEvidence(incidentId: string): Promise<ShowcaseEvidenceAppendix> {
  return requestStaticJson<ShowcaseEvidenceAppendix>(`/showcase/incidents/${encodeURIComponent(incidentId)}/evidence.json`);
}

/** M10.3: `showcase/comparisons/multi_scenario_real_incident_comparison.json` -- the 3 real fault classes across REAL-INC-001..005. */
export async function getMultiScenarioComparison(): Promise<MultiScenarioComparison> {
  return requestStaticJson<MultiScenarioComparison>("/showcase/comparisons/multi_scenario_real_incident_comparison.json");
}

/** M10.3: `showcase/comparisons/real_inc_001_002_003_evolution.json` -- the REAL-INC-001->002->003 engineering arc. */
export async function getEngineeringEvolution(): Promise<EngineeringEvolutionComparison> {
  return requestStaticJson<EngineeringEvolutionComparison>("/showcase/comparisons/real_inc_001_002_003_evolution.json");
}

/** M10.3: `showcase/semantic-grounding/eval-summary.json` -- the frozen 19-case V2-vs-V3 result (false_support_count=0). */
export async function getSemanticGroundingEvalSummary(): Promise<SemanticGroundingEvalSummary> {
  return requestStaticJson<SemanticGroundingEvalSummary>("/showcase/semantic-grounding/eval-summary.json");
}

/** M10.3: `showcase/semantic-grounding/real-inc-005-falsification.json` -- the real V3 "unsupported" verdict for REAL-INC-005's failure_mechanism claim. */
export async function getRealInc005Falsification(): Promise<RealInc005Falsification> {
  return requestStaticJson<RealInc005Falsification>("/showcase/semantic-grounding/real-inc-005-falsification.json");
}
