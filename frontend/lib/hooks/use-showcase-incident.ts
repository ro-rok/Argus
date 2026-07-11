"use client";

import { useQuery } from "@tanstack/react-query";
import { getShowcaseEvidence, getShowcaseForensic, getShowcaseReplay, getShowcaseSummary, listShowcaseIncidents } from "@/lib/api/showcase";

export function useShowcaseManifest() {
  return useQuery({
    queryKey: ["showcase", "manifest"],
    queryFn: listShowcaseIncidents,
    staleTime: Infinity,
  });
}

export function useShowcaseIncident(incidentId: string | undefined) {
  const summaryQuery = useQuery({
    queryKey: ["showcase", "summary", incidentId],
    queryFn: () => getShowcaseSummary(incidentId!),
    enabled: Boolean(incidentId),
    staleTime: Infinity,
  });
  const replayQuery = useQuery({
    queryKey: ["showcase", "replay", incidentId],
    queryFn: () => getShowcaseReplay(incidentId!),
    enabled: Boolean(incidentId),
    staleTime: Infinity,
  });
  const evidenceQuery = useQuery({
    queryKey: ["showcase", "evidence", incidentId],
    queryFn: () => getShowcaseEvidence(incidentId!),
    enabled: Boolean(incidentId),
    staleTime: Infinity,
  });

  return { summaryQuery, replayQuery, evidenceQuery };
}

/** M10.5 (ARGUS Lab, Failure Analysis tab): the accepted forensic-inference
 * package for a real incident. Same zero-backend-call, cache-forever pattern
 * as the rest of the showcase fetchers. */
export function useShowcaseForensic(incidentId: string | undefined) {
  return useQuery({
    queryKey: ["showcase", "forensic", incidentId],
    queryFn: () => getShowcaseForensic(incidentId!),
    enabled: Boolean(incidentId),
    staleTime: Infinity,
  });
}
