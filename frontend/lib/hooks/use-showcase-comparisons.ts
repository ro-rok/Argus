"use client";

import { useQuery } from "@tanstack/react-query";
import {
  getEngineeringEvolution,
  getMultiScenarioComparison,
  getRealInc005Falsification,
  getSemanticGroundingEvalSummary,
} from "@/lib/api/showcase";

/** M10.3: static comparison/evaluation artifacts backing the homepage's
 * fault-class, engineering-evolution, semantic-grounding, and
 * headline-metric sections. Same zero-backend-call, cache-forever pattern
 * as `use-showcase-incident.ts`. */

export function useMultiScenarioComparison() {
  return useQuery({
    queryKey: ["showcase", "multi-scenario-comparison"],
    queryFn: getMultiScenarioComparison,
    staleTime: Infinity,
  });
}

export function useEngineeringEvolution() {
  return useQuery({
    queryKey: ["showcase", "engineering-evolution"],
    queryFn: getEngineeringEvolution,
    staleTime: Infinity,
  });
}

export function useSemanticGroundingEvalSummary() {
  return useQuery({
    queryKey: ["showcase", "semantic-grounding-eval-summary"],
    queryFn: getSemanticGroundingEvalSummary,
    staleTime: Infinity,
  });
}

export function useRealInc005Falsification() {
  return useQuery({
    queryKey: ["showcase", "real-inc-005-falsification"],
    queryFn: getRealInc005Falsification,
    staleTime: Infinity,
  });
}
