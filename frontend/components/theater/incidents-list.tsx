"use client";

import Link from "next/link";
import { LoadingState, ErrorState, EmptyState } from "@/components/primitives/states";
import { UnavailableState } from "@/components/status/unavailable-state";
import { StatusBadge } from "@/components/status/status-badge";
import { CardTitle, MetaLabel } from "@/components/primitives/typography";
import { useIncidentsList } from "@/lib/hooks/use-incidents-list";
import { useShowcaseManifest } from "@/lib/hooks/use-showcase-incident";
import { isApiBaseUrlConfigured } from "@/lib/env/client";
import { Layers } from "lucide-react";

export function LiveIncidentsSection() {
  if (!isApiBaseUrlConfigured()) {
    return (
      <div className="flex flex-col gap-3">
        <MetaLabel>Live investigations</MetaLabel>
        <UnavailableState reason="The ARGUS backend is not configured for this deployment, so live investigations cannot be listed." />
      </div>
    );
  }
  return <LiveIncidentsSectionConnected />;
}

function LiveIncidentsSectionConnected() {
  const query = useIncidentsList();

  return (
    <div className="flex flex-col gap-3">
      <MetaLabel>Live investigations</MetaLabel>
      {query.isLoading ? <LoadingState label="Loading investigations…" /> : null}
      {query.isError ? <ErrorState description="Could not reach the ARGUS backend to list live investigations." /> : null}
      {query.data && query.data.length === 0 ? (
        <EmptyState icon={<Layers className="size-6" />} title="No investigations yet" description="Start one from the Investigate page." />
      ) : null}
      {query.data && query.data.length > 0 ? (
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {query.data.map((incident) => (
            <Link
              key={incident.incident_id}
              href={`/incidents/${encodeURIComponent(incident.incident_id)}`}
              className="flex flex-col gap-2 rounded-lg border border-border-subtle bg-surface p-4 transition-colors hover:border-border-strong"
            >
              <div className="flex items-center justify-between gap-2">
                <span className="font-mono text-xs text-text-muted">{incident.incident_id}</span>
                <StatusBadge status={incident.status} />
              </div>
              <span className="text-sm font-medium text-text-primary">{incident.service}</span>
              <span className="line-clamp-2 text-sm text-text-muted">{incident.alert_text}</span>
            </Link>
          ))}
        </div>
      ) : null}
    </div>
  );
}

export function ShowcaseIncidentsSection() {
  const query = useShowcaseManifest();

  return (
    <div className="flex flex-col gap-3">
      <div className="flex items-baseline justify-between">
        <MetaLabel>Showcase replay -- zero backend required</MetaLabel>
      </div>
      {query.isLoading ? <LoadingState label="Loading showcase catalog…" /> : null}
      {query.isError ? <ErrorState description="Could not load the bundled showcase catalog." /> : null}
      {query.data ? (
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {query.data.incident_ids.map((incidentId) => (
            <Link
              key={incidentId}
              href={`/incidents/${encodeURIComponent(incidentId)}`}
              className="flex flex-col gap-2 rounded-lg border border-border-subtle bg-surface p-4 transition-colors hover:border-border-strong"
            >
              <CardTitle className="text-base">{incidentId}</CardTitle>
              <span className="font-mono text-xs text-text-muted">Replay -- no backend call</span>
            </Link>
          ))}
        </div>
      ) : null}
    </div>
  );
}
