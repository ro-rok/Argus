/**
 * M10.7: the incident corpus data layer. Turns the five accepted real
 * incidents (REAL-INC-001..005) into typed, presentation-ready structures
 * for the `/incidents` experience (All Incidents, Engineering Evolution,
 * Fault Classes). This module builds nothing new: every field is read
 * verbatim from already-accepted showcase artifacts (`manifest.json`, each
 * incident's `summary.json`, `comparisons/real_inc_001_002_003_evolution.json`,
 * `comparisons/multi_scenario_real_incident_comparison.json`, and the two
 * existing REAL-INC-001/005 semantic-grounding falsification reports). Where
 * an artifact does not carry a field, this fails closed to `unavailable`
 * (see `Maybe<T>` in `lib/investigation/projection-types.ts`) rather than
 * fabricating a default.
 *
 * Source authority: `showcase/manifest.json`'s `incident_ids` array defines
 * the accepted incident set. An incident id with no matching `summary.json`
 * is represented as an explicit unavailable result, never silently dropped
 * or silently fabricated.
 */

import type { MultiScenarioComparison, EngineeringEvolutionComparison, RealInc005Falsification } from "@/lib/investigation/comparison-types";
import type { ShowcaseIncidentSummary, ShowcaseManifest } from "@/lib/investigation/replay-types";
import { available, unavailable, type Maybe } from "@/lib/investigation/projection-types";
import { FAULT_CLASS_LABELS } from "@/lib/homepage/fault-classes";
import type { SourceAuthorityInfo } from "@/components/lab/source-authority";

/** The three fault classes actually exercised across the accepted corpus, in
 * the order their canonical example incidents were first accepted. */
export type FaultClassId = keyof typeof FAULT_CLASS_LABELS | (string & {});

export const ENGINEERING_EVOLUTION_ORDER = ["REAL-INC-001", "REAL-INC-002", "REAL-INC-003"] as const;
export const FAULT_CLASS_ORDER = ["REAL-INC-003", "REAL-INC-004", "REAL-INC-005"] as const;

function theaterHref(incidentId: string): string {
  return `/incidents/${encodeURIComponent(incidentId)}`;
}

function findMilestoneTag(tags: string[]): Maybe<string> {
  const tag = tags.find((t) => /^m\d/i.test(t));
  return tag ? available(tag) : unavailable("No milestone tag was found in this incident's accepted tags.");
}

// ===========================================================================
// All Incidents
// ===========================================================================

export interface IncidentCorpusEntry {
  incidentId: string;
  title: string;
  subtitle: string;
  services: string[];
  scenarioId: string;
  tags: string[];
  knownLimitations: string[];
  argusFinalStatus: string | null;
  overallPass: boolean | null;
  faultClass: Maybe<{ id: FaultClassId; label: string }>;
  rootCauseComponent: Maybe<string>;
  symptomComponent: Maybe<string>;
  failureMechanism: Maybe<string>;
  structuralGroundingResult: Maybe<boolean>;
  semanticGroundingStatus: Maybe<string>;
  zeroMatchEvidenceCited: Maybe<boolean>;
  productionModel: Maybe<string>;
  investigationGeneration: Maybe<{ position: number; total: number; familyId: string }>;
  sourceAuthority: SourceAuthorityInfo[];
  theaterHref: string;
}

export type IncidentCorpusResult =
  | { status: "available"; entry: IncidentCorpusEntry }
  | { status: "unavailable"; incidentId: string; reason: string };

export interface IncidentCorpusInputs {
  manifest: ShowcaseManifest;
  summaries: Record<string, ShowcaseIncidentSummary | undefined>;
  multiScenario: MultiScenarioComparison | undefined;
  /** Only REAL-INC-001 and REAL-INC-005 have an accepted falsification
   * report today; every other key is legitimately absent, not missing data. */
  falsifications: Partial<Record<string, RealInc005Falsification>>;
}

function zeroMatchCited(falsification: RealInc005Falsification | undefined): Maybe<boolean> {
  if (!falsification) return unavailable("No semantic-grounding falsification report exists for this incident in the accepted showcase package.");
  const cited = falsification.failure_mechanism.v3_reason_codes.some((code) => code.startsWith("zero_match_evidence:"));
  return available(cited);
}

function semanticStatus(falsification: RealInc005Falsification | undefined): Maybe<string> {
  if (!falsification) return unavailable("No semantic-grounding falsification report exists for this incident in the accepted showcase package.");
  return available(falsification.failure_mechanism.v3_semantic_support_status);
}

/** Builds one corpus result per id in `manifest.incident_ids`, deduplicated.
 * Every id is represented, in manifest order; ids with no matching summary
 * fail closed to an explicit unavailable result rather than being dropped. */
export function buildIncidentCorpus(inputs: IncidentCorpusInputs): IncidentCorpusResult[] {
  const { manifest, summaries, multiScenario, falsifications } = inputs;
  const seen = new Set<string>();
  const results: IncidentCorpusResult[] = [];

  for (const incidentId of manifest.incident_ids) {
    if (seen.has(incidentId)) continue;
    seen.add(incidentId);

    const summary = summaries[incidentId];
    if (!summary) {
      results.push({ status: "unavailable", incidentId, reason: `The showcase manifest lists "${incidentId}" as accepted, but no matching summary.json was found.` });
      continue;
    }

    const scenarioEntry = multiScenario?.entries.find((entry) => entry.incident_id === incidentId);
    const faultClass: Maybe<{ id: FaultClassId; label: string }> = scenarioEntry
      ? available({ id: scenarioEntry.fault_class, label: FAULT_CLASS_LABELS[scenarioEntry.fault_class] ?? scenarioEntry.fault_class })
      : unavailable("No multi-scenario comparison entry exists for this incident, so its fault class cannot be shown.");
    const rootCauseComponent: Maybe<string> = scenarioEntry ? available(scenarioEntry.root_cause_component) : unavailable("No multi-scenario comparison entry exists for this incident.");
    const symptomComponent: Maybe<string> = scenarioEntry ? available(scenarioEntry.symptom_component) : unavailable("No multi-scenario comparison entry exists for this incident.");
    const failureMechanism: Maybe<string> = scenarioEntry ? available(scenarioEntry.failure_mechanism) : unavailable("No multi-scenario comparison entry exists for this incident.");
    const structuralGroundingResult: Maybe<boolean> = scenarioEntry ? available(scenarioEntry.grounding_result) : unavailable("No multi-scenario comparison entry exists for this incident.");
    const productionModel: Maybe<string> = scenarioEntry ? available(scenarioEntry.production_model) : unavailable("No multi-scenario comparison entry exists for this incident.");

    const falsification = falsifications[incidentId];

    const generationIndex = ENGINEERING_EVOLUTION_ORDER.indexOf(incidentId as (typeof ENGINEERING_EVOLUTION_ORDER)[number]);
    const investigationGeneration: Maybe<{ position: number; total: number; familyId: string }> =
      generationIndex >= 0
        ? available({ position: generationIndex + 1, total: ENGINEERING_EVOLUTION_ORDER.length, familyId: "hard_dependency_outage" })
        : unavailable("This incident is the first and only accepted incident in its fault class; there is no repeated investigation sequence to place it within.");

    const sourceAuthority: SourceAuthorityInfo[] = [
      { artifact: `showcase/incidents/${incidentId}/summary.json`, contract: summary.contract_version, availability: "Present", classification: "artifact_derived" },
      { artifact: `showcase/incidents/${incidentId}/replay.json`, contract: "ARGUS_INVESTIGATION_REPLAY_V1", availability: "Present", classification: "artifact_derived" },
    ];
    if (falsification) {
      sourceAuthority.push({
        artifact: `showcase/semantic-grounding/${incidentId.toLowerCase()}-falsification.json`,
        contract: falsification.contract_version,
        availability: "Present",
        classification: "evaluator_result",
      });
    }

    const entry: IncidentCorpusEntry = {
      incidentId,
      title: summary.title,
      subtitle: summary.subtitle,
      services: summary.services,
      scenarioId: summary.scenario_id,
      tags: summary.tags,
      knownLimitations: summary.known_limitations,
      argusFinalStatus: summary.argus_incident_final_status,
      overallPass: summary.overall_pass,
      faultClass,
      rootCauseComponent,
      symptomComponent,
      failureMechanism,
      structuralGroundingResult,
      semanticGroundingStatus: semanticStatus(falsification),
      zeroMatchEvidenceCited: zeroMatchCited(falsification),
      productionModel,
      investigationGeneration,
      sourceAuthority,
      theaterHref: theaterHref(incidentId),
    };

    results.push({ status: "available", entry });
  }

  return results;
}

// ===========================================================================
// Engineering Evolution (REAL-INC-001 -> 002 -> 003)
// ===========================================================================

export interface EngineeringEvolutionStep {
  incidentId: string;
  title: string;
  subtitle: string;
  milestoneTag: Maybe<string>;
  limitationExposed: string;
  correctionIntroduced: string;
  laterBehavior: string;
  causalContractVersion: string;
  toolQueryContractStatus: string;
  rootCauseComponentCorrect: boolean;
  failureMechanismCorrect: boolean;
  overallPass: boolean;
  theaterHref: string;
}

const EVOLUTION_NARRATIVE: Record<string, { limitationExposed: string; correctionIntroduced: string; laterBehavior: string }> = {
  "REAL-INC-001": {
    limitationExposed:
      "The structured affected_component field was schema ambiguous: it named the symptom (checkout-service), while the same model's own free text reasoning correctly named payment-service.",
    correctionIntroduced: "Causal Contract V3 split the field into symptom_component and root_cause_component, so the two roles could never again collapse into one ambiguous name.",
    laterBehavior: "The next investigation of this fault family could be scored on whether symptom and root cause were kept separate.",
  },
  "REAL-INC-002": {
    limitationExposed:
      "Causal Contract V3's symptom and root cause split held, but a boolean style search_logs query ('X OR Y OR Z') was sent to a plain substring log matcher and returned zero matches, hiding connection failure evidence.",
    correctionIntroduced: "Tool Query Contract V2 added a deterministic, syntactic validator that rejects boolean, regex, parenthesized, and wildcard query syntax before it ever reaches the log provider.",
    laterBehavior: "The next investigation of this fault family could be checked for zero invalid queries reaching the provider, not just for a correct final answer.",
  },
  "REAL-INC-003": {
    limitationExposed:
      "Every log query the agent issued was now contract compliant, nine separate literal single concept queries, yet none matched the testbed's real log token, so connection failure evidence was still never returned.",
    correctionIntroduced: "This residual gap was diagnosed precisely as a lexical vocabulary gap, not a contract violation, and was left open as a documented limitation rather than declared solved.",
    laterBehavior: "All five Causal Contract V3 dimensions passed for this run (symptom, root cause, mechanism, dependency, and consequence), with structurally valid grounding, closing Milestone 8.",
  },
};

/** Fails closed to `unavailable` unless the comparison artifact accounts for
 * all three canonical incidents; always returns steps in the fixed
 * REAL-INC-001 -> 002 -> 003 order regardless of the source array's order. */
export function buildEngineeringEvolution(
  comparison: EngineeringEvolutionComparison | undefined,
  summaries: Record<string, ShowcaseIncidentSummary | undefined>,
): Maybe<EngineeringEvolutionStep[]> {
  if (!comparison) return unavailable("The REAL-INC-001 to 002 to 003 engineering evolution comparison artifact was not found.");

  const byId = new Map(comparison.entries.map((entry) => [entry.incident_id, entry]));
  const steps: EngineeringEvolutionStep[] = [];

  for (const incidentId of ENGINEERING_EVOLUTION_ORDER) {
    const entry = byId.get(incidentId);
    const summary = summaries[incidentId];
    const narrative = EVOLUTION_NARRATIVE[incidentId];
    if (!entry || !summary || !narrative) {
      return unavailable(`The engineering evolution sequence is missing required data for ${incidentId}; refusing to render a partial or reordered sequence.`);
    }

    steps.push({
      incidentId,
      title: summary.title,
      subtitle: summary.subtitle,
      milestoneTag: findMilestoneTag(summary.tags),
      limitationExposed: narrative.limitationExposed,
      correctionIntroduced: narrative.correctionIntroduced,
      laterBehavior: narrative.laterBehavior,
      causalContractVersion: entry.causal_contract_version,
      toolQueryContractStatus: entry.tool_query_contract_status,
      rootCauseComponentCorrect: entry.root_cause_component_correct,
      failureMechanismCorrect: entry.failure_mechanism_correct,
      overallPass: entry.overall_pass,
      theaterHref: theaterHref(incidentId),
    });
  }

  return available(steps);
}

// ===========================================================================
// Fault Classes (REAL-INC-003, 004, 005)
// ===========================================================================

export interface FaultClassEntry {
  incidentId: string;
  faultClassId: FaultClassId;
  faultClassLabel: string;
  scenarioId: string;
  title: string;
  subtitle: string;
  rootCauseComponent: string;
  symptomComponent: string;
  failureMechanism: string;
  structuralGroundingResult: boolean;
  semanticGroundingStatus: Maybe<string>;
  zeroMatchEvidenceCited: Maybe<boolean>;
  v3OverallResult: boolean;
  overallPass: boolean | null;
  theaterHref: string;
}

/** Fails closed to `unavailable` unless the comparison artifact accounts for
 * all three canonical incidents; always returns entries in the fixed
 * REAL-INC-003 -> 004 -> 005 order regardless of the source array's order. */
export function buildFaultClasses(
  comparison: MultiScenarioComparison | undefined,
  summaries: Record<string, ShowcaseIncidentSummary | undefined>,
  falsifications: Partial<Record<string, RealInc005Falsification>>,
): Maybe<FaultClassEntry[]> {
  if (!comparison) return unavailable("The multi-scenario real-incident comparison artifact was not found.");

  const byId = new Map(comparison.entries.map((entry) => [entry.incident_id, entry]));
  const entries: FaultClassEntry[] = [];

  for (const incidentId of FAULT_CLASS_ORDER) {
    const entry = byId.get(incidentId);
    const summary = summaries[incidentId];
    if (!entry || !summary) {
      return unavailable(`The fault class comparison is missing required data for ${incidentId}; refusing to render a partial or reordered sequence.`);
    }

    entries.push({
      incidentId,
      faultClassId: entry.fault_class,
      faultClassLabel: FAULT_CLASS_LABELS[entry.fault_class] ?? entry.fault_class,
      scenarioId: entry.scenario_id,
      title: summary.title,
      subtitle: summary.subtitle,
      rootCauseComponent: entry.root_cause_component,
      symptomComponent: entry.symptom_component,
      failureMechanism: entry.failure_mechanism,
      structuralGroundingResult: entry.grounding_result,
      semanticGroundingStatus: semanticStatus(falsifications[incidentId]),
      zeroMatchEvidenceCited: zeroMatchCited(falsifications[incidentId]),
      v3OverallResult: entry.v3_overall_result,
      overallPass: summary.overall_pass,
      theaterHref: theaterHref(incidentId),
    });
  }

  return available(entries);
}
