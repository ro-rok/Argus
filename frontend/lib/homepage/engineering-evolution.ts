/**
 * M10.3: the REAL-INC-001 -> 002 -> 003 engineering evolution preview.
 * Maps `showcase/comparisons/real_inc_001_002_003_evolution.json` (already
 * structured exactly as this narrative needs) directly into display steps --
 * only straightforward relabeling of existing enum values, no new facts.
 */

import type { EngineeringEvolutionComparison, EngineeringEvolutionEntry } from "@/lib/investigation/comparison-types";

export interface EvolutionStep {
  incidentId: string;
  headline: string;
  detail: string;
  overallPass: boolean;
}

const CONTRACT_STATUS_LABELS: Record<string, string> = {
  predates_tool_query_contract: "Predates the tool-query contract",
  boolean_style_query_invoked_pre_contract: "Boolean-style query invoked (pre-contract)",
  fully_compliant_zero_rejections: "Fully compliant, zero contract rejections",
};

function describeStep(entry: EngineeringEvolutionEntry): string {
  const parts: string[] = [
    entry.root_cause_component_correct ? "Root cause correct" : "Root cause missed",
    entry.failure_mechanism_correct ? "Mechanism correct" : "Mechanism missed",
    CONTRACT_STATUS_LABELS[entry.tool_query_contract_status] ?? entry.tool_query_contract_status,
  ];
  return parts.join(" · ");
}

export function buildEngineeringEvolution(comparison: EngineeringEvolutionComparison): EvolutionStep[] {
  return comparison.entries.map((entry) => ({
    incidentId: entry.incident_id,
    headline: entry.overall_pass ? "Full V3 pass" : "Partial pass",
    detail: describeStep(entry),
    overallPass: entry.overall_pass,
  }));
}
