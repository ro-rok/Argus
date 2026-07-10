"use client";

import { CardTitle } from "@/components/primitives/typography";
import { EvidenceCard } from "@/components/evidence/evidence-card";
import { EmptyState } from "@/components/primitives/states";
import { useInvestigationTheaterStore } from "@/stores/investigation-theater";
import type { EvidencePresentation } from "@/lib/investigation/projection-types";
import { FileSearch } from "lucide-react";
import { cn } from "@/lib/utils";

function toMetadataRows(evidence: EvidencePresentation) {
  const rows: { label: string; value: string }[] = [];
  if (evidence.provenanceClass) rows.push({ label: "Provenance", value: evidence.provenanceClass });
  if (evidence.occurredAt) rows.push({ label: "Recorded", value: evidence.occurredAt });
  if (evidence.timestampRelativeMs !== null && evidence.timestampRelativeMs !== undefined) {
    rows.push({ label: "T+", value: `${Math.round(evidence.timestampRelativeMs / 1000)}s` });
  }
  return rows;
}

export function EvidencePanel({ evidence, className }: { evidence: EvidencePresentation[]; className?: string }) {
  const selectedEvidenceId = useInvestigationTheaterStore((state) => state.selectedEvidenceId);
  const selectEvidence = useInvestigationTheaterStore((state) => state.selectEvidence);

  return (
    <div className={className}>
      <CardTitle className="mb-3">Evidence ({evidence.length})</CardTitle>
      {evidence.length === 0 ? (
        <EmptyState icon={<FileSearch className="size-6" />} title="No evidence recorded yet" description="Evidence will appear here as ARGUS gathers it." />
      ) : (
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          {evidence.map((entry) => (
            <button
              key={entry.evidenceId}
              type="button"
              onClick={() => selectEvidence(entry.evidenceId === selectedEvidenceId ? null : entry.evidenceId)}
              className={cn("rounded-lg text-left transition-shadow", entry.evidenceId === selectedEvidenceId && "ring-2 ring-focus-ring")}
            >
              {entry.kind === "tool_observation" ? (
                <EvidenceCard
                  kind="tool_observation"
                  evidenceId={entry.evidenceId}
                  toolName={entry.sourceName}
                  subject={entry.summary ?? entry.detail ?? "No summary captured."}
                  status={entry.status}
                  metadata={toMetadataRows(entry)}
                />
              ) : (
                <EvidenceCard
                  kind="retrieved_context"
                  evidenceId={entry.evidenceId}
                  title={entry.sourceName}
                  description={entry.summary ?? undefined}
                  status={entry.status}
                  unavailableReason={entry.summary ? undefined : "No summary captured for this retrieved context."}
                  metadata={toMetadataRows(entry)}
                />
              )}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
