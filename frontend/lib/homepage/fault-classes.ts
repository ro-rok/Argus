/**
 * M10.3: the three real fault-class breadth cards. Maps
 * `showcase/comparisons/multi_scenario_real_incident_comparison.json`
 * directly -- one representative incident per fault class. Where a fault
 * class has more than one accepted incident (hard_dependency_outage has
 * REAL-INC-001/002/003), the fully-passing run is preferred so the card
 * links to the strongest real example, not merely the first one recorded.
 */

import type { MultiScenarioComparison, MultiScenarioComparisonEntry } from "@/lib/investigation/comparison-types";

export interface FaultClassPreview {
  incidentId: string;
  faultClass: string;
  faultClassLabel: string;
  scenarioId: string;
  rootCauseComponent: string;
  groundingResult: boolean;
}

/** Exported so other corpus-level views (e.g. `lib/incidents/corpus.ts`) can
 * reuse the exact same fault-class label vocabulary instead of redefining it. */
export const FAULT_CLASS_LABELS: Record<string, string> = {
  hard_dependency_outage: "Hard dependency outage",
  downstream_latency_timeout_degradation: "Downstream latency / timeout degradation",
  resource_pressure_saturation: "Resource pressure / saturation",
};

export function buildFaultClassPreview(comparison: MultiScenarioComparison): FaultClassPreview[] {
  const byFaultClass = new Map<string, MultiScenarioComparisonEntry>();

  for (const entry of comparison.entries) {
    const existing = byFaultClass.get(entry.fault_class);
    if (!existing || (entry.v3_overall_result && !existing.v3_overall_result)) {
      byFaultClass.set(entry.fault_class, entry);
    }
  }

  return Array.from(byFaultClass.values()).map((entry) => ({
    incidentId: entry.incident_id,
    faultClass: entry.fault_class,
    faultClassLabel: FAULT_CLASS_LABELS[entry.fault_class] ?? entry.fault_class,
    scenarioId: entry.scenario_id,
    rootCauseComponent: entry.root_cause_component,
    groundingResult: entry.grounding_result,
  }));
}
