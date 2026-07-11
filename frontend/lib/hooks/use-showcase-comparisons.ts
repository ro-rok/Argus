"use client";

import { useQuery } from "@tanstack/react-query";
import {
  getEmbeddingValidationSummary,
  getEngineeringEvolution,
  getLimitations,
  getM96ShadowComparisonByIncident,
  getM96ShadowSummary,
  getModelValidationSummary,
  getMultiScenarioComparison,
  getPhaseBRetrievalEvidence,
  getRealInc001Falsification,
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

/** M10.5 (ARGUS Lab): the remaining static comparison/evaluation artifacts,
 * following the exact same zero-backend-call, cache-forever pattern. */

export function useRealInc001Falsification() {
  return useQuery({
    queryKey: ["showcase", "real-inc-001-falsification"],
    queryFn: getRealInc001Falsification,
    staleTime: Infinity,
  });
}

export function useModelValidationSummary() {
  return useQuery({
    queryKey: ["showcase", "model-validation-summary"],
    queryFn: getModelValidationSummary,
    staleTime: Infinity,
  });
}

export function useM96ShadowSummary() {
  return useQuery({
    queryKey: ["showcase", "m9-6-shadow-summary"],
    queryFn: getM96ShadowSummary,
    staleTime: Infinity,
  });
}

export function useM96ShadowComparisonByIncident() {
  return useQuery({
    queryKey: ["showcase", "m9-6-shadow-comparison-by-incident"],
    queryFn: getM96ShadowComparisonByIncident,
    staleTime: Infinity,
  });
}

export function useEmbeddingValidationSummary() {
  return useQuery({
    queryKey: ["showcase", "embedding-validation-summary"],
    queryFn: getEmbeddingValidationSummary,
    staleTime: Infinity,
  });
}

export function usePhaseBRetrievalEvidence() {
  return useQuery({
    queryKey: ["showcase", "phase-b-retrieval-evidence"],
    queryFn: getPhaseBRetrievalEvidence,
    staleTime: Infinity,
  });
}

export function useLimitations() {
  return useQuery({
    queryKey: ["showcase", "limitations"],
    queryFn: getLimitations,
    staleTime: Infinity,
  });
}
