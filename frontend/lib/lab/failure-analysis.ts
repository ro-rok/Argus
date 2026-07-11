/**
 * M10.5 (ARGUS Lab, Failure Analysis tab): "when plausible context becomes
 * the wrong answer" -- the REAL-INC-005 forensic chain, built from the
 * accepted forensic-inference package (`showcase/incidents/REAL-INC-005/forensic.json`)
 * and the evidence appendix. Every step below cites a real evidence_id or a
 * verbatim forensic note; nothing here is inferred by this builder itself --
 * it only assembles and labels provenance for facts the backend's own
 * forensic report and evaluator results already established.
 *
 * `findings` has no shared Pydantic contract across incidents (each
 * incident's forensic script authored its own shape), so every field is
 * read defensively and the whole builder fails closed if the expected
 * REAL-INC-005 shape is not present -- this never falls back to a generic
 * or partially-fabricated chain.
 */

import type { ForensicPackage } from "@/lib/investigation/lab-types";
import type { ProvenanceClass, ShowcaseEvidenceAppendix } from "@/lib/investigation/replay-types";
import { available, unavailable, type Maybe } from "@/lib/investigation/projection-types";

export interface FailureChainStep {
  id: string;
  title: string;
  narrative: string;
  provenanceClass: ProvenanceClass;
  evidenceIds: string[];
}

export interface FailureAnalysisView {
  incidentId: string;
  forensicRunId: string;
  sourcePath: string;
  chain: FailureChainStep[];
  forensicNotes: string[];
}

const EXPECTED_INCIDENT_ID = "REAL-INC-005";
const CPU_EVIDENCE_ID = "incident:REAL-INC-005:tool:query_metrics:obs-2";
const RETRIEVED_RUNBOOK_EVIDENCE_ID = "retrieval:chunk-3d0af3c5b4c3bca8";
const ZERO_MATCH_LOG_EVIDENCE_ID = "incident:REAL-INC-005:tool:search_logs:obs-0";

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}

export function buildFailureAnalysisView(forensic: ForensicPackage, evidenceAppendix: ShowcaseEvidenceAppendix): Maybe<FailureAnalysisView> {
  if (forensic.incident_id !== EXPECTED_INCIDENT_ID) {
    return unavailable(`This builder only assembles the REAL-INC-005 failure chain; received forensic data for "${forensic.incident_id}".`);
  }

  const findings = forensic.findings;
  const notesRaw = findings.notes;
  if (!Array.isArray(notesRaw) || !notesRaw.every((entry) => typeof entry === "string")) {
    return unavailable("The REAL-INC-005 forensic package's findings.notes field was not the expected string array -- refusing to render a fabricated chain.");
  }
  const notes = notesRaw as string[];

  const v3Observed = findings.v3_observed;
  const failureMechanism = isRecord(v3Observed) && typeof v3Observed.failure_mechanism === "string" ? v3Observed.failure_mechanism : null;
  if (!failureMechanism) {
    return unavailable("The REAL-INC-005 forensic package's findings.v3_observed.failure_mechanism field was missing.");
  }

  const evidenceById = new Map(evidenceAppendix.entries.map((entry) => [entry.evidence_id, entry]));
  const cpuEvidence = evidenceById.get(CPU_EVIDENCE_ID);
  const retrievedRunbook = evidenceById.get(RETRIEVED_RUNBOOK_EVIDENCE_ID);
  const zeroMatchLog = evidenceById.get(ZERO_MATCH_LOG_EVIDENCE_ID);

  if (!cpuEvidence || !retrievedRunbook || !zeroMatchLog) {
    return unavailable("One or more of the REAL-INC-005 evidence entries this chain cites was not found in the bundled evidence appendix.");
  }

  const chain: FailureChainStep[] = [
    {
      id: "missing-cpu-evidence",
      title: "Missing CPU evidence",
      narrative: `The agent asked for CPU/resource-utilization evidence and the observability provider could not supply it: "${cpuEvidence.detail}" -- this testbed has no CPU-utilization Prometheus metric (no cAdvisor or equivalent).`,
      provenanceClass: cpuEvidence.provenance_class as ProvenanceClass,
      evidenceIds: [CPU_EVIDENCE_ID],
    },
    {
      id: "retrieved-plausible-context",
      title: "Retrieved cache / thundering-herd context",
      narrative: `A pre-existing (M9.1-era) runbook chunk describing an unrelated, plausible failure mode for this service was retrieved: "${retrievedRunbook.summary}".`,
      provenanceClass: retrievedRunbook.provenance_class as ProvenanceClass,
      evidenceIds: [RETRIEVED_RUNBOOK_EVIDENCE_ID],
    },
    {
      id: "adopted-wrong-mechanism",
      title: "Agent adopted the plausible wrong mechanism",
      narrative: `The agent's structured causal hypothesis asserted failure_mechanism = "${failureMechanism}" -- verbatim the retrieved runbook chunk's own section title, not a mechanism independently established by the gathered evidence.`,
      provenanceClass: "artifact_derived",
      evidenceIds: [RETRIEVED_RUNBOOK_EVIDENCE_ID],
    },
    {
      id: "cited-zero-match-evidence",
      title: "Agent cited zero-match evidence as support",
      narrative: `The claim's cited "supports" evidence was a search_logs call that returned zero matches: "${zeroMatchLog.detail}" -- structurally a real, valid evidence ID, but a negative/empty result cannot support a mechanism it never mentions.`,
      provenanceClass: zeroMatchLog.provenance_class as ProvenanceClass,
      evidenceIds: [ZERO_MATCH_LOG_EVIDENCE_ID],
    },
    {
      id: "v2-passed",
      title: "V2 passed structurally",
      narrative: "ARGUS_CAUSAL_GROUNDING_V2 only checks that a populated causal assertion cites at least one structurally valid evidence ID -- it does not check whether that evidence is semantically relevant. The citation was real, so V2 passed.",
      provenanceClass: "evaluator_result",
      evidenceIds: [ZERO_MATCH_LOG_EVIDENCE_ID],
    },
    {
      id: "v3-rejected",
      title: "V3 rejected semantically",
      narrative: "ARGUS_CAUSAL_GROUNDING_V3's semantic judge (GPT-5.5) determined the zero-match log search does not establish that a cache-layer failure or thundering herd occurred -- the same claim is judged unsupported.",
      provenanceClass: "evaluator_result",
      evidenceIds: [ZERO_MATCH_LOG_EVIDENCE_ID],
    },
  ];

  return available({
    incidentId: forensic.incident_id,
    forensicRunId: forensic.forensic_run_id,
    sourcePath: forensic.source_path,
    chain,
    forensicNotes: notes,
  });
}
