import { MetaLabel, IdentifierLabel } from "@/components/primitives/typography";
import { cn } from "@/lib/utils";
import type { ProvenanceClass } from "@/lib/investigation/replay-types";

/**
 * M10.5 Phase G: the "Source Authority" footer every engineering-mode
 * section ends with -- Artifact / Contract / Derived from / Availability.
 * Reuses the same `ProvenanceClass` vocabulary as the Evidence Graph
 * (`R`/`A`/`F`/`E`/`S`/`--`) so a reader learns one letter code, not several.
 * Never promotes a forensic inference to "runtime observed", and never
 * presents an evaluator result as agent output -- the caller supplies the
 * real classification, this component only renders it.
 */

const PROVENANCE_LETTERS: Record<ProvenanceClass, string> = {
  runtime_observed: "R",
  artifact_derived: "A",
  forensic_inference: "F",
  evaluator_result: "E",
  showcase_annotation: "S",
  historical_unavailable: "—",
};

const PROVENANCE_NAMES: Record<ProvenanceClass, string> = {
  runtime_observed: "Runtime observed",
  artifact_derived: "Artifact derived",
  forensic_inference: "Forensic inference",
  evaluator_result: "Evaluator result",
  showcase_annotation: "Showcase annotation",
  historical_unavailable: "Historical unavailable",
};

/** Shared with `failure-analysis-tab.tsx` so a provenance class always
 * renders with the same letter + name pairing wherever it appears. */
export function provenanceLabel(classification: ProvenanceClass): string {
  return `${PROVENANCE_LETTERS[classification]} · ${PROVENANCE_NAMES[classification]}`;
}

export interface SourceAuthorityInfo {
  artifact: string;
  contract?: string;
  derivedFrom?: string;
  availability: string;
  classification?: ProvenanceClass;
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex flex-col gap-0.5">
      <MetaLabel className="text-[0.65rem]">{label}</MetaLabel>
      <IdentifierLabel className="break-all">{value}</IdentifierLabel>
    </div>
  );
}

export function SourceAuthority({ info, className }: { info: SourceAuthorityInfo | SourceAuthorityInfo[]; className?: string }) {
  const entries = Array.isArray(info) ? info : [info];
  return (
    <div className={cn("flex flex-col gap-3 border-t border-border-subtle pt-3", className)}>
      <MetaLabel className="text-[0.65rem] text-text-muted">Source authority</MetaLabel>
      <div className="flex flex-col gap-3">
        {entries.map((entry, index) => (
          <div key={`${entry.artifact}-${index}`} className="grid grid-cols-2 gap-x-4 gap-y-2 sm:grid-cols-4">
            <Row label="Artifact" value={entry.artifact} />
            <Row label="Contract" value={entry.contract ?? "—"} />
            <Row label="Derived from" value={entry.derivedFrom ?? "—"} />
            <Row
              label="Availability"
              value={entry.classification ? `${entry.availability} (${PROVENANCE_LETTERS[entry.classification]} · ${PROVENANCE_NAMES[entry.classification]})` : entry.availability}
            />
          </div>
        ))}
      </div>
    </div>
  );
}
