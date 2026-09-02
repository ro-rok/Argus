"use client";

import { useState } from "react";
import { StatusBadge } from "@/components/status/status-badge";
import { IdentifierLabel } from "@/components/primitives/typography";
import { useInvestigationTheaterStore } from "@/stores/investigation-theater";
import type { EvidencePresentation } from "@/lib/investigation/projection-types";
import { cn } from "@/lib/utils";
import { ChevronDown } from "lucide-react";

/**
 * The complete, still-discoverable evidence set as a compact index. It is
 * collapsed by default so it never dominates the workspace the way the old
 * full-width card grid did, but the count header stays visible and every
 * entry stays reachable. Selecting a row opens it in the persistent
 * Inspector (shared `selectedEvidenceId`), the same selection the field
 * uses — there is no second evidence representation of truth.
 */
export function EvidenceIndex({
  evidence,
  className,
}: {
  evidence: EvidencePresentation[];
  className?: string;
}) {
  const [open, setOpen] = useState(false);
  const selectedEvidenceId = useInvestigationTheaterStore((state) => state.selectedEvidenceId);
  const selectEvidence = useInvestigationTheaterStore((state) => state.selectEvidence);

  return (
    <section className={cn("min-w-0 overflow-hidden rounded-lg border border-rule-standard bg-surface-field", className)}>
      <button
        type="button"
        aria-expanded={open}
        onClick={() => setOpen((value) => !value)}
        className="flex w-full items-center justify-between gap-3 px-4 py-3 text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring"
      >
        <span className="font-mono text-[0.6875rem] uppercase tracking-[0.12em] text-text-secondary">
          Evidence ({evidence.length})
        </span>
        <ChevronDown className={cn("size-4 text-text-muted transition-transform", open && "rotate-180")} />
      </button>

      {open ? (
        <div className="border-t border-rule-quiet">
          {evidence.length === 0 ? (
            <p className="px-4 py-4 text-sm text-text-muted">No evidence has been recorded at this point.</p>
          ) : (
            <ul className="divide-y divide-rule-quiet">
              {evidence.map((entry) => {
                const selected = entry.evidenceId === selectedEvidenceId;
                return (
                  <li key={entry.evidenceId}>
                    <button
                      type="button"
                      aria-pressed={selected}
                      onClick={() => selectEvidence(selected ? null : entry.evidenceId)}
                      className={cn(
                        "flex w-full flex-col gap-1 px-4 py-2.5 text-left transition-colors",
                        "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-focus-ring",
                        selected ? "bg-surface-selected" : "hover:bg-surface-hover/50",
                      )}
                    >
                      <span className="flex items-center justify-between gap-3">
                        <span className="font-mono text-[0.625rem] uppercase tracking-[0.1em] text-text-muted">
                          {entry.kind === "retrieved_context" ? "Retrieved context" : "Tool observation"}
                        </span>
                        <IdentifierLabel>{entry.evidenceId}</IdentifierLabel>
                      </span>
                      <span className="flex items-center gap-2">
                        <span className="font-mono text-xs text-text-secondary">{entry.sourceName}</span>
                        <StatusBadge status={entry.status} />
                      </span>
                      <span className="truncate text-xs text-text-muted">
                        {entry.summary ?? entry.detail ?? "No summary captured."}
                      </span>
                    </button>
                  </li>
                );
              })}
            </ul>
          )}
        </div>
      ) : null}
    </section>
  );
}
