"use client";

import Link from "next/link";
import { useMemo, useState } from "react";
import { ArrowRight, ArrowUpRight, Server } from "lucide-react";
import { EmptyState } from "@/components/primitives/states";
import { StatMeasure } from "@/components/primitives/stat-measure";
import { UnavailableState } from "@/components/status/unavailable-state";
import { useInvestigationIndex } from "@/lib/hooks/use-investigation-index";
import { useIncidentCorpus } from "@/lib/hooks/use-incident-corpus";
import { useHasMounted } from "@/lib/hooks/use-has-mounted";
import { buildServiceDirectory, type ServiceSummary } from "@/lib/workspace/workspace-views";
import { cn } from "@/lib/utils";
import { InvestigationResults, InvestigationResultsSkeleton } from "./investigation-results";
import { Panel, ProvenanceLabel, SearchField } from "./workspace-ui";

function useServiceDirectory() {
  const hasMounted = useHasMounted();
  const index = useInvestigationIndex();
  const corpus = useIncidentCorpus();
  const corpusEntries = useMemo(() => corpus.results.flatMap((result) => (result.status === "available" ? [result.entry] : [])), [corpus.results]);
  const services = useMemo(() => buildServiceDirectory(index.entries, corpusEntries), [index.entries, corpusEntries]);
  return { services, index, isLoading: !hasMounted || index.isLoading };
}

/** Every service ARGUS has investigated, live or in the accepted corpus,
 * including services that only appear as an ARGUS-asserted root cause. */
export function ServicesDirectory() {
  const { services, index, isLoading } = useServiceDirectory();
  const [query, setQuery] = useState("");
  const visible = services.filter((service) => service.name.toLowerCase().includes(query.trim().toLowerCase()));

  return (
    <div className="flex flex-col gap-4">
      {index.live.state === "unconfigured" || index.live.state === "error" ? (
        <UnavailableState reason={`${index.live.reason} Services below come from the accepted replay corpus only.`} />
      ) : null}
      <Panel
        title="Services"
        count={isLoading ? null : services.length}
        actions={<SearchField label="Filter services" value={query} onChange={setQuery} placeholder="Filter by name" className="w-56 max-w-full" />}
      >
        <div
          aria-hidden
          className="hidden grid-cols-[minmax(0,1.4fr)_6rem_6rem_minmax(0,1.2fr)_minmax(0,1fr)] gap-4 border-b border-rule-quiet px-4 py-2 font-mono text-[0.625rem] uppercase tracking-[0.12em] text-text-muted md:grid"
        >
          <span>Service</span>
          <span className="text-right">Live</span>
          <span className="text-right">Replays</span>
          <span>Named by ARGUS as</span>
          <span>Fault classes</span>
        </div>
        {isLoading ? (
          <InvestigationResultsSkeleton rows={5} />
        ) : visible.length === 0 ? (
          <EmptyState className="border-y-0" icon={<Server className="size-6" />} title={services.length === 0 ? "No services yet" : "No services match"} description={services.length === 0 ? "Services appear once an investigation names them." : "Try a shorter name."} />
        ) : (
          <ul aria-label="Services" className="divide-y divide-rule-quiet">
            {visible.map((service) => (
              <li key={service.name}>
                <ServiceRow service={service} liveReady={index.live.state === "ready"} />
              </li>
            ))}
          </ul>
        )}
      </Panel>
    </div>
  );
}

function ServiceRow({ service, liveReady }: { service: ServiceSummary; liveReady: boolean }) {
  const roles = [
    service.rootCauseClaims.length ? `root cause ×${service.rootCauseClaims.length}` : null,
    service.symptomClaims.length ? `symptom ×${service.symptomClaims.length}` : null,
  ].filter(Boolean);
  return (
    <Link
      href={`/services/${service.slug}`}
      className="group grid grid-cols-1 gap-2 px-4 py-3 transition-colors hover:bg-surface-hover focus-visible:bg-surface-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-focus-ring md:grid-cols-[minmax(0,1.4fr)_6rem_6rem_minmax(0,1.2fr)_minmax(0,1fr)] md:items-center md:gap-4"
    >
      <span className="flex min-w-0 items-center gap-2">
        <span className="truncate font-mono text-sm text-text-primary">{service.name}</span>
        {service.awaitingApprovalCount > 0 ? (
          <span className="shrink-0 rounded-sm bg-semantic-human/15 px-1.5 font-mono text-[0.625rem] text-semantic-human">{service.awaitingApprovalCount} awaiting</span>
        ) : null}
        <ArrowUpRight aria-hidden className="ml-auto size-3.5 shrink-0 text-text-muted opacity-0 transition-opacity group-hover:opacity-100 md:hidden" />
      </span>
      <span className="font-mono text-xs tabular-nums text-text-secondary md:text-right">
        <span className="md:hidden">Live </span>
        {liveReady ? service.liveCount : "—"}
      </span>
      <span className="font-mono text-xs tabular-nums text-text-secondary md:text-right">
        <span className="md:hidden">Replays </span>
        {service.replayCount}
      </span>
      <span className="text-xs text-text-secondary">{roles.length ? roles.join(" · ") : <span className="text-text-muted">Not named in a claim</span>}</span>
      <span className="truncate text-xs text-text-muted">{service.faultClasses.join(", ") || "—"}</span>
    </Link>
  );
}

/** One service: every investigation touching it, and how ARGUS's accepted
 * claims named it. The roles are labelled as ARGUS claims, not ground truth. */
export function ServiceDetail({ name }: { name: string }) {
  const { services, index, isLoading } = useServiceDirectory();
  const service = services.find((candidate) => candidate.name === name);
  const liveReady = index.live.state === "ready";

  if (isLoading) return <InvestigationResultsSkeleton rows={4} />;
  if (!service) {
    return (
      <EmptyState
        icon={<Server className="size-6" />}
        title="Service not found"
        description={
          liveReady
            ? `No live investigation or accepted replay names "${name}".`
            : `No accepted replay names "${name}", and live investigations could not be checked because the backend is unavailable.`
        }
        action={
          <Link href="/services" className="text-sm font-medium text-text-primary underline underline-offset-4">
            All services
          </Link>
        }
      />
    );
  }

  return (
    <div className="flex flex-col gap-6">
      <section aria-label="Service summary" className="grid grid-cols-2 gap-x-6 gap-y-5 rounded-lg border border-rule-standard bg-surface-field p-4 sm:grid-cols-4 sm:p-5">
        <StatMeasure label="Live investigations" value={liveReady ? service.liveCount : "—"} caption={liveReady ? undefined : "Backend unavailable"} />
        <StatMeasure label="Awaiting approval" value={liveReady ? service.awaitingApprovalCount : "—"} />
        <StatMeasure label="Accepted replays" value={service.replayCount} />
        <StatMeasure
          label="Replay evaluation"
          value={service.replayCount ? `${service.evaluation.passed}/${service.replayCount}` : "—"}
          caption={service.replayCount ? "Passed against ground truth" : undefined}
          tone={service.replayCount && service.evaluation.failed === 0 ? "supported" : "default"}
        />
      </section>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-[minmax(0,1fr)_22rem] lg:items-start">
        <Panel
          title="Investigations"
          count={service.investigations.length}
          actions={
            <Link href={`/investigate?service=${service.slug}`} className="inline-flex items-center gap-1 text-xs font-medium text-text-secondary hover:text-text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring">
              Open in search <ArrowRight aria-hidden className="size-3" />
            </Link>
          }
        >
          {service.investigations.length ? (
            <InvestigationResults entries={service.investigations} aria-label={`Investigations for ${service.name}`} />
          ) : (
            <p className="px-4 py-6 text-sm text-text-muted">
              No investigation was opened against this service directly. It appears here because an accepted ARGUS claim names it.
            </p>
          )}
        </Panel>

        <Panel title="How ARGUS named this service">
          <div className="flex flex-col gap-4 p-4">
            <ProvenanceLabel kind="model" />
            <RoleList title="As the root cause" ids={service.rootCauseClaims} />
            <RoleList title="As the symptom" ids={service.symptomClaims} />
            <div className="flex flex-col gap-1.5">
              <span className="font-mono text-[0.625rem] uppercase tracking-[0.1em] text-text-muted">Fault classes</span>
              <span className="text-sm text-text-secondary">{service.faultClasses.join(", ") || "None recorded"}</span>
            </div>
            <p className="text-xs leading-relaxed text-text-muted">
              Root cause and symptom are claims from accepted replays. Whether each claim was correct is in that replay&rsquo;s evaluation.
            </p>
          </div>
        </Panel>
      </div>
    </div>
  );
}

function RoleList({ title, ids }: { title: string; ids: string[] }) {
  return (
    <div className="flex flex-col gap-1.5">
      <span className="font-mono text-[0.625rem] uppercase tracking-[0.1em] text-text-muted">{title}</span>
      {ids.length ? (
        <span className="flex flex-wrap gap-1.5">
          {ids.map((id) => (
            <Link
              key={id}
              href={`/incidents/${encodeURIComponent(id)}`}
              className={cn("rounded-sm border border-rule-standard px-1.5 py-0.5 font-mono text-xs text-text-secondary transition-colors hover:border-rule-emphasized hover:text-text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring")}
            >
              {id}
            </Link>
          ))}
        </span>
      ) : (
        <span className="text-sm text-text-muted">Never</span>
      )}
    </div>
  );
}
