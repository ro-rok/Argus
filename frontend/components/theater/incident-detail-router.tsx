"use client";

import { LoadingState } from "@/components/primitives/states";
import { useShowcaseManifest } from "@/lib/hooks/use-showcase-incident";
import { LiveInvestigationTheater } from "./live-investigation-theater";
import { ShowcaseInvestigationTheater } from "./showcase-investigation-theater";

/** Decides which adapter owns a given `incidentId` by checking membership
 * in the real, bundled showcase manifest -- never a hardcoded ID-prefix
 * guess. Falls back to the live adapter (which will honestly report "not
 * found" via the real backend 404) if the showcase catalog itself can't be
 * loaded. */
export function IncidentDetailRouter({ incidentId }: { incidentId: string }) {
  const manifestQuery = useShowcaseManifest();

  if (manifestQuery.isLoading) {
    return <LoadingState label="Resolving investigation source…" />;
  }

  const isShowcaseIncident = manifestQuery.data?.incident_ids.includes(incidentId) ?? false;

  if (isShowcaseIncident) {
    return <ShowcaseInvestigationTheater key={incidentId} incidentId={incidentId} />;
  }
  return <LiveInvestigationTheater key={incidentId} incidentId={incidentId} />;
}
