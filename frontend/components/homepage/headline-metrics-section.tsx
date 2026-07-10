"use client";

import { useShowcaseManifest, useShowcaseIncident } from "@/lib/hooks/use-showcase-incident";
import { useSemanticGroundingEvalSummary } from "@/lib/hooks/use-showcase-comparisons";
import { usePresentationMode } from "@/lib/hooks/use-presentation-mode";
import { computeHeadlineMetrics } from "@/lib/homepage/metrics";
import { StatTile } from "@/components/homepage/stat-tile";
import { LoadingState, ErrorState } from "@/components/primitives/states";
import type { ShowcaseIncidentSummary } from "@/lib/investigation/replay-types";

/** Fixed, known incident IDs (mirrors `manifest.incident_ids`) so all five
 * summary fetches are unconditional hook calls -- the actual fault-class
 * count is still derived from the fetched data, never hardcoded. */
const INCIDENT_IDS = ["REAL-INC-001", "REAL-INC-002", "REAL-INC-003", "REAL-INC-004", "REAL-INC-005"] as const;

export function HeadlineMetricsSection() {
  const manifestQuery = useShowcaseManifest();
  const groundingQuery = useSemanticGroundingEvalSummary();
  const { isEngineering } = usePresentationMode();

  const incident1 = useShowcaseIncident(INCIDENT_IDS[0]);
  const incident2 = useShowcaseIncident(INCIDENT_IDS[1]);
  const incident3 = useShowcaseIncident(INCIDENT_IDS[2]);
  const incident4 = useShowcaseIncident(INCIDENT_IDS[3]);
  const incident5 = useShowcaseIncident(INCIDENT_IDS[4]);

  const summaryQueries = [incident1, incident2, incident3, incident4, incident5].map((incident) => incident.summaryQuery);

  if (manifestQuery.isLoading || groundingQuery.isLoading || summaryQueries.some((query) => query.isLoading)) {
    return <LoadingState label="Loading headline metrics" />;
  }

  const summaries = summaryQueries
    .map((query) => query.data)
    .filter((summary): summary is ShowcaseIncidentSummary => Boolean(summary));

  if (!manifestQuery.data || !groundingQuery.data) {
    return <ErrorState description="Headline metrics could not be computed from the bundled artifacts right now." />;
  }

  const metricsResult = computeHeadlineMetrics(manifestQuery.data, summaries, groundingQuery.data);
  if (!metricsResult.available) {
    return <ErrorState description={metricsResult.reason} />;
  }
  const metrics = metricsResult.value;

  return (
    <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
      {metrics.map((metric) => (
        <StatTile key={metric.id} metric={metric} showSource={isEngineering} />
      ))}
    </div>
  );
}
