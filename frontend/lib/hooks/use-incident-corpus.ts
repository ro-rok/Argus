"use client";

import { useQueries, useQuery } from "@tanstack/react-query";
import { getShowcaseSummary, listShowcaseIncidents } from "@/lib/api/showcase";
import { useEngineeringEvolution, useMultiScenarioComparison, useRealInc001Falsification, useRealInc005Falsification } from "@/lib/hooks/use-showcase-comparisons";
import { buildEngineeringEvolution, buildFaultClasses, buildIncidentCorpus, type EngineeringEvolutionStep, type FaultClassEntry, type IncidentCorpusResult } from "@/lib/incidents/corpus";
import type { ShowcaseIncidentSummary } from "@/lib/investigation/replay-types";
import type { RealInc005Falsification } from "@/lib/investigation/comparison-types";
import { unavailable, type Maybe } from "@/lib/investigation/projection-types";

/** M10.7: the `/incidents` corpus's own data-loading layer, combining the
 * showcase manifest with every incident's `summary.json`, the two cross-
 * incident comparison artifacts, and the two accepted falsification reports,
 * then feeds them through the pure builders in `lib/incidents/corpus.ts`.
 * Same static showcase loading and cache forever pattern as the rest of the
 * showcase hooks; introduces no new fetch path beyond `getShowcaseSummary`,
 * which `use-showcase-incident.ts` already exposes per incident. */

function useShowcaseSummaries(incidentIds: string[] | undefined) {
  return useQueries({
    queries: (incidentIds ?? []).map((incidentId) => ({
      queryKey: ["showcase", "summary", incidentId],
      queryFn: () => getShowcaseSummary(incidentId),
      staleTime: Infinity,
    })),
  });
}

function useManifest() {
  return useQuery({
    queryKey: ["showcase", "manifest"],
    queryFn: listShowcaseIncidents,
    staleTime: Infinity,
  });
}

export interface IncidentCorpusQueryState {
  isLoading: boolean;
  isError: boolean;
  results: IncidentCorpusResult[];
}

/** All Incidents: one result per accepted incident, in manifest order. */
export function useIncidentCorpus(): IncidentCorpusQueryState {
  const manifestQuery = useManifest();
  const summaryQueries = useShowcaseSummaries(manifestQuery.data?.incident_ids);
  const multiScenarioQuery = useMultiScenarioComparison();
  const falsification001Query = useRealInc001Falsification();
  const falsification005Query = useRealInc005Falsification();

  const isLoading = manifestQuery.isLoading || summaryQueries.some((q) => q.isLoading) || multiScenarioQuery.isLoading;
  const isError = manifestQuery.isError || summaryQueries.some((q) => q.isError) || multiScenarioQuery.isError;

  // The builder is a pure, cheap computation over at most five small
  // objects, so it is simply recomputed on every render rather than memoized
  // over an unstable, variable-length dependency array.
  let results: IncidentCorpusResult[] = [];
  if (manifestQuery.data) {
    const summaries: Record<string, ShowcaseIncidentSummary | undefined> = {};
    manifestQuery.data.incident_ids.forEach((incidentId, index) => {
      summaries[incidentId] = summaryQueries[index]?.data;
    });
    const falsifications: Partial<Record<string, RealInc005Falsification>> = {};
    if (falsification001Query.data) falsifications["REAL-INC-001"] = falsification001Query.data;
    if (falsification005Query.data) falsifications["REAL-INC-005"] = falsification005Query.data;

    results = buildIncidentCorpus({
      manifest: manifestQuery.data,
      summaries,
      multiScenario: multiScenarioQuery.data,
      falsifications,
    });
  }

  return { isLoading, isError, results };
}

export interface EngineeringEvolutionQueryState {
  isLoading: boolean;
  isError: boolean;
  data: Maybe<EngineeringEvolutionStep[]>;
}

/** Engineering Evolution: REAL-INC-001 -> 002 -> 003, fixed order. */
export function useEngineeringEvolutionCorpus(): EngineeringEvolutionQueryState {
  const evolutionQuery = useEngineeringEvolution();
  const summaryQueries = useShowcaseSummaries(["REAL-INC-001", "REAL-INC-002", "REAL-INC-003"]);

  const isLoading = evolutionQuery.isLoading || summaryQueries.some((q) => q.isLoading);
  const isError = evolutionQuery.isError || summaryQueries.some((q) => q.isError);

  const data = isLoading
    ? unavailable("Still loading the engineering evolution comparison and incident summaries.")
    : buildEngineeringEvolution(evolutionQuery.data, {
        "REAL-INC-001": summaryQueries[0]?.data,
        "REAL-INC-002": summaryQueries[1]?.data,
        "REAL-INC-003": summaryQueries[2]?.data,
      });

  return { isLoading, isError, data };
}

export interface FaultClassesQueryState {
  isLoading: boolean;
  isError: boolean;
  data: Maybe<FaultClassEntry[]>;
}

/** Fault Classes: REAL-INC-003, 004, 005, fixed order. */
export function useFaultClassesCorpus(): FaultClassesQueryState {
  const multiScenarioQuery = useMultiScenarioComparison();
  const summaryQueries = useShowcaseSummaries(["REAL-INC-003", "REAL-INC-004", "REAL-INC-005"]);
  const falsification005Query = useRealInc005Falsification();

  const isLoading = multiScenarioQuery.isLoading || summaryQueries.some((q) => q.isLoading);
  const isError = multiScenarioQuery.isError || summaryQueries.some((q) => q.isError);

  let data: Maybe<FaultClassEntry[]> = unavailable("Still loading the multi-scenario comparison and incident summaries.");
  if (!isLoading) {
    const summaries: Record<string, ShowcaseIncidentSummary | undefined> = {
      "REAL-INC-003": summaryQueries[0]?.data,
      "REAL-INC-004": summaryQueries[1]?.data,
      "REAL-INC-005": summaryQueries[2]?.data,
    };
    const falsifications: Partial<Record<string, RealInc005Falsification>> = {};
    if (falsification005Query.data) falsifications["REAL-INC-005"] = falsification005Query.data;
    data = buildFaultClasses(multiScenarioQuery.data, summaries, falsifications);
  }

  return { isLoading, isError, data };
}
