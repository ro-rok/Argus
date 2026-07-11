"use client";

import Link from "next/link";
import { useShowcaseIncident } from "@/lib/hooks/use-showcase-incident";
import { buildModelComparisonPreview, roleLabel } from "@/lib/homepage/model-comparison";
import { Caption, MetaLabel, IdentifierLabel } from "@/components/primitives/typography";
import { Button } from "@/components/ui/button";
import { LoadingState, ErrorState } from "@/components/primitives/states";
import { StatusBadge } from "@/components/status/status-badge";

/** "Same evidence, different models." Reads the real `model_comparison_summary`
 * already embedded in each incident's bundled replay.json -- GPT-5.5 is
 * always shown via its real requested_role ("frontier" -> "Shadow / semantic
 * judge"), never relabeled as a live investigator. */
export function ModelComparisonSection() {
  const inc003 = useShowcaseIncident("REAL-INC-003");
  const inc005 = useShowcaseIncident("REAL-INC-005");

  if (inc003.replayQuery.isLoading || inc005.replayQuery.isLoading) {
    return <LoadingState label="Loading model comparison" />;
  }
  if (!inc003.replayQuery.data || !inc005.replayQuery.data) {
    return <ErrorState description="Model comparison data could not be loaded right now." />;
  }

  const incidents = buildModelComparisonPreview(inc003.replayQuery.data, inc005.replayQuery.data);
  if (incidents.length === 0) {
    return <ErrorState description="No model comparison rows are present in the bundled replay transcripts." />;
  }

  return (
    <div className="flex flex-col gap-8">
      {incidents.map((incident) => (
        <div key={incident.incidentId} className="flex flex-col gap-3">
          <MetaLabel>{incident.incidentId} · Same bounded evidence</MetaLabel>
          <div className="grid gap-3 sm:grid-cols-3">
            {incident.rows.map((row) => (
              <div key={`${incident.incidentId}-${row.model_id}`} className="flex flex-col gap-2 rounded-lg border border-border-subtle bg-surface p-4">
                <div className="flex items-center justify-between gap-2">
                  <IdentifierLabel className="text-sm">{row.model_id}</IdentifierLabel>
                  <StatusBadge
                    status={row.all_dimensions_correct ? "supported" : "insufficient"}
                    label={row.all_dimensions_correct ? "All dimensions correct" : "Partial"}
                  />
                </div>
                <Caption className="font-medium text-text-secondary">{roleLabel(row.requested_role)}</Caption>
                <Caption>{row.failure_mechanism ?? "No mechanism recorded."}</Caption>
              </div>
            ))}
          </div>
          <Caption className="italic">{incident.shadowLabel}</Caption>
        </div>
      ))}
      <div>
        <Button size="sm" variant="outline" nativeButton={false} render={<Link href="/lab?tab=models" />}>
          Open Model Lab
        </Button>
      </div>
    </div>
  );
}
