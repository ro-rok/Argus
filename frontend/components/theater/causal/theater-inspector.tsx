"use client";

import { useState } from "react";
import { CardTitle, MetaLabel, IdentifierLabel } from "@/components/primitives/typography";
import { StatusBadge } from "@/components/status/status-badge";
import { UnavailableState } from "@/components/status/unavailable-state";
import { EvidenceCard } from "@/components/evidence/evidence-card";
import { usePresentationMode } from "@/lib/hooks/use-presentation-mode";
import type { EvidencePresentation, IncidentPresentationProjection, TimelineEntryPresentation } from "@/lib/investigation/projection-types";
import { FIELD_LANE_BY_ID, laneForTimelineEntry } from "@/lib/investigation/field-lanes";
import { cn } from "@/lib/utils";
import { ChevronDown } from "lucide-react";
import { ReasoningPanel } from "../reasoning-panel";
import { NodeGraphPanel } from "../node-graph-panel";

function ProvenanceRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-baseline justify-between gap-4 py-1">
      <span className="font-mono text-[0.6875rem] uppercase tracking-[0.1em] text-text-muted">{label}</span>
      <span className="text-right font-mono text-xs text-text-secondary break-all">{value}</span>
    </div>
  );
}

function InspectorSection({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="flex flex-col gap-2 border-t border-rule-quiet pt-4 first:border-t-0 first:pt-0">
      <MetaLabel as="h3">{title}</MetaLabel>
      {children}
    </section>
  );
}

function RecordDetail({
  record,
  isEngineering,
  citedEvidence,
  onSelectEvidence,
}: {
  record: TimelineEntryPresentation;
  isEngineering: boolean;
  citedEvidence: EvidencePresentation[];
  onSelectEvidence: (id: string) => void;
}) {
  const laneDef = FIELD_LANE_BY_ID[laneForTimelineEntry(record)];
  return (
    <div className="flex flex-col gap-4">
      <InspectorSection title={`Record · ${laneDef.label}`}>
        <div className="flex items-start justify-between gap-3">
          <CardTitle className="text-sm">{record.title}</CardTitle>
          <StatusBadge status={record.status} />
        </div>
        <p className="text-sm text-text-secondary">{record.summary}</p>
        {record.historicalUnavailableReason ? (
          <UnavailableState variant="inline" reason={record.historicalUnavailableReason} />
        ) : null}
      </InspectorSection>

      <InspectorSection title="Sequence & source">
        <ProvenanceRow label="Seq" value={String(record.sequence)} />
        <ProvenanceRow label="Actor" value={record.actor} />
        {record.nodeName ? <ProvenanceRow label="Node" value={record.nodeName} /> : null}
        {isEngineering ? <ProvenanceRow label="Type" value={record.phaseOrEventType} /> : null}
        {isEngineering ? <ProvenanceRow label="Provenance" value={record.provenanceClass} /> : null}
        {record.occurredAt ? <ProvenanceRow label="Occurred" value={record.occurredAt} /> : null}
        {record.timestampRelativeMs !== null ? (
          <ProvenanceRow label="T+" value={`${Math.round(record.timestampRelativeMs / 1000)}s`} />
        ) : null}
      </InspectorSection>

      {record.evidenceIds.length > 0 ? (
        <InspectorSection title={`Cited evidence (${record.evidenceIds.length})`}>
          <ul className="flex flex-col gap-1">
            {record.evidenceIds.map((evidenceId) => {
              const match = citedEvidence.find((entry) => entry.evidenceId === evidenceId);
              return (
                <li key={evidenceId}>
                  <button
                    type="button"
                    onClick={() => onSelectEvidence(evidenceId)}
                    className="flex w-full items-baseline justify-between gap-3 rounded-md px-2 py-1 text-left hover:bg-surface-hover/60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring"
                  >
                    <span className="truncate text-xs text-text-secondary">{match?.summary ?? "Open evidence record"}</span>
                    <IdentifierLabel>{evidenceId}</IdentifierLabel>
                  </button>
                </li>
              );
            })}
          </ul>
        </InspectorSection>
      ) : null}

      {isEngineering && record.raw ? (
        <InspectorSection title="Raw event">
          <pre className="max-h-64 overflow-auto rounded-md border border-rule-quiet bg-surface-annotation p-3 text-[0.6875rem] leading-relaxed text-text-muted">
            {JSON.stringify(record.raw, null, 2)}
          </pre>
        </InspectorSection>
      ) : null}
    </div>
  );
}

function EvidenceDetail({
  evidence,
  citingRecords,
  isEngineering,
  onSelectRecord,
}: {
  evidence: EvidencePresentation;
  citingRecords: TimelineEntryPresentation[];
  isEngineering: boolean;
  onSelectRecord: (id: string) => void;
}) {
  const metadata: { label: string; value: string }[] = [];
  if (evidence.provenanceClass) metadata.push({ label: "Provenance", value: evidence.provenanceClass });
  if (evidence.occurredAt) metadata.push({ label: "Recorded", value: evidence.occurredAt });
  if (evidence.timestampRelativeMs !== null) metadata.push({ label: "T+", value: `${Math.round(evidence.timestampRelativeMs / 1000)}s` });

  return (
    <div className="flex flex-col gap-4">
      <InspectorSection title="Evidence record">
        {evidence.kind === "tool_observation" ? (
          <EvidenceCard
            kind="tool_observation"
            evidenceId={evidence.evidenceId}
            toolName={evidence.sourceName}
            subject={evidence.summary ?? evidence.detail ?? "No summary captured."}
            status={evidence.status}
            metadata={isEngineering ? metadata : undefined}
          />
        ) : (
          <EvidenceCard
            kind="retrieved_context"
            evidenceId={evidence.evidenceId}
            title={evidence.sourceName}
            description={evidence.summary ?? undefined}
            status={evidence.status}
            unavailableReason={evidence.summary ? undefined : "No summary captured for this retrieved context."}
            metadata={isEngineering ? metadata : undefined}
          />
        )}
      </InspectorSection>

      {isEngineering && evidence.detail ? (
        <InspectorSection title="Detail">
          <p className="text-xs leading-relaxed text-text-secondary break-words">{evidence.detail}</p>
        </InspectorSection>
      ) : null}

      {isEngineering && evidence.toolArgs ? (
        <InspectorSection title="Tool arguments">
          <pre className="max-h-56 overflow-auto rounded-md border border-rule-quiet bg-surface-annotation p-3 text-[0.6875rem] leading-relaxed text-text-muted">
            {JSON.stringify(evidence.toolArgs, null, 2)}
          </pre>
        </InspectorSection>
      ) : null}

      {citingRecords.length > 0 ? (
        <InspectorSection title={`Cited by (${citingRecords.length})`}>
          <ul className="flex flex-col gap-1">
            {citingRecords.map((record) => (
              <li key={record.id}>
                <button
                  type="button"
                  onClick={() => onSelectRecord(record.id)}
                  className="flex w-full items-baseline justify-between gap-3 rounded-md px-2 py-1 text-left hover:bg-surface-hover/60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring"
                >
                  <span className="truncate text-xs text-text-secondary">{record.title}</span>
                  <IdentifierLabel>seq {record.sequence}</IdentifierLabel>
                </button>
              </li>
            ))}
          </ul>
        </InspectorSection>
      ) : null}
    </div>
  );
}

export function TheaterInspector({
  projection,
  selectedRecordId,
  selectedEvidenceId,
  onSelectRecord,
  onSelectEvidence,
  className,
}: {
  projection: IncidentPresentationProjection;
  selectedRecordId: string | null;
  selectedEvidenceId: string | null;
  onSelectRecord: (id: string | null) => void;
  onSelectEvidence: (id: string | null) => void;
  className?: string;
}) {
  const { isEngineering } = usePresentationMode();
  const [processOpen, setProcessOpen] = useState(false);

  const selectedRecord = selectedRecordId
    ? projection.timeline.find((entry) => entry.id === selectedRecordId) ?? null
    : null;
  const selectedEvidence = selectedEvidenceId
    ? projection.evidence.find((entry) => entry.evidenceId === selectedEvidenceId) ?? null
    : null;

  return (
    <div className={cn("flex flex-col gap-6", className)} aria-label="Investigation inspector">
      {selectedEvidence ? (
        <EvidenceDetail
          evidence={selectedEvidence}
          citingRecords={projection.timeline.filter((entry) => entry.evidenceIds.includes(selectedEvidence.evidenceId))}
          isEngineering={isEngineering}
          onSelectRecord={(id) => {
            onSelectEvidence(null);
            onSelectRecord(id);
          }}
        />
      ) : selectedRecord ? (
        <RecordDetail
          record={selectedRecord}
          isEngineering={isEngineering}
          citedEvidence={projection.evidence}
          onSelectEvidence={(id) => {
            onSelectRecord(null);
            onSelectEvidence(id);
          }}
        />
      ) : (
        <InspectorSection title="Inspector">
          <p className="text-sm text-text-muted">
            Select a record or evidence mark in the field to inspect exactly what it establishes,
            its source, and what remains unavailable at this point.
          </p>
        </InspectorSection>
      )}

      <InspectorSection title="Reasoning">
        <div className="[&_[role=status]]:flex [&_[role=status]]:w-full [&_[role=status]]:items-start [&_[role=status]]:whitespace-normal [&_[role=status]]:leading-snug">
          <ReasoningPanel hypothesis={projection.hypothesis} confidence={projection.confidence} isEngineering={isEngineering} />
        </div>
      </InspectorSection>

      {projection.nodes.available ? (
        <section className="flex flex-col gap-2 border-t border-rule-quiet pt-4">
          <button
            type="button"
            aria-expanded={processOpen}
            onClick={() => setProcessOpen((open) => !open)}
            className="flex items-center justify-between gap-2 text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring"
          >
            <MetaLabel as="h3">Process graph</MetaLabel>
            <ChevronDown className={cn("size-4 text-text-muted transition-transform", processOpen && "rotate-180")} />
          </button>
          {processOpen ? <NodeGraphPanel nodes={projection.nodes} currentNodeName={projection.currentNodeName} /> : null}
        </section>
      ) : null}
    </div>
  );
}
