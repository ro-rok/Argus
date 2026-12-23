/**
 * Server only: bundles the showcase package into the prerendered homepage, so
 * it ships its recorded data as HTML and makes no request for it.
 */

import inc001Check from "@/public/showcase/semantic-grounding/real-inc-001-falsification.json";
import inc005Check from "@/public/showcase/semantic-grounding/real-inc-005-falsification.json";
import inc001Summary from "@/public/showcase/incidents/REAL-INC-001/summary.json";
import inc001Replay from "@/public/showcase/incidents/REAL-INC-001/replay.json";
import inc001Evidence from "@/public/showcase/incidents/REAL-INC-001/evidence.json";
import inc002Summary from "@/public/showcase/incidents/REAL-INC-002/summary.json";
import inc002Replay from "@/public/showcase/incidents/REAL-INC-002/replay.json";
import inc002Evidence from "@/public/showcase/incidents/REAL-INC-002/evidence.json";
import inc003Summary from "@/public/showcase/incidents/REAL-INC-003/summary.json";
import inc003Replay from "@/public/showcase/incidents/REAL-INC-003/replay.json";
import inc003Evidence from "@/public/showcase/incidents/REAL-INC-003/evidence.json";
import inc004Summary from "@/public/showcase/incidents/REAL-INC-004/summary.json";
import inc004Replay from "@/public/showcase/incidents/REAL-INC-004/replay.json";
import inc004Evidence from "@/public/showcase/incidents/REAL-INC-004/evidence.json";
import inc005Summary from "@/public/showcase/incidents/REAL-INC-005/summary.json";
import inc005Replay from "@/public/showcase/incidents/REAL-INC-005/replay.json";
import inc005Evidence from "@/public/showcase/incidents/REAL-INC-005/evidence.json";
import { RECORDED_INCIDENT_IDS, type RecordedIncidentId } from "./accounts";
import { buildRecordedRun, type RecordedRun, type RunSources, type SemanticAssertion } from "./recorded-run";

interface Falsification {
  all_assertions: SemanticAssertion[];
}

export interface RecordedHome {
  runs: RecordedRun[];
  /** The one checked citation in the package that held. */
  heldValue: string | null;
}

/** The package's JSON is the same shape the client loader reads over HTTP;
 * inferred JSON types are too narrow to say so. */
const SOURCES = {
  "REAL-INC-001": { summary: inc001Summary, replay: inc001Replay, evidence: inc001Evidence, semantic: inc001Check },
  "REAL-INC-002": { summary: inc002Summary, replay: inc002Replay, evidence: inc002Evidence, semantic: null },
  "REAL-INC-003": { summary: inc003Summary, replay: inc003Replay, evidence: inc003Evidence, semantic: null },
  "REAL-INC-004": { summary: inc004Summary, replay: inc004Replay, evidence: inc004Evidence, semantic: null },
  "REAL-INC-005": { summary: inc005Summary, replay: inc005Replay, evidence: inc005Evidence, semantic: inc005Check },
} as unknown as Record<RecordedIncidentId, RunSources>;

export function loadRecordedHome(): RecordedHome {
  const checked = (inc001Check as unknown as Falsification).all_assertions;
  return {
    runs: RECORDED_INCIDENT_IDS.map((id) => buildRecordedRun(SOURCES[id])),
    heldValue: checked.find((assertion) => assertion.semantic_support_status === "supported")?.assertion_value ?? null,
  };
}
