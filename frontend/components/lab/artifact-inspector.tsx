"use client";

import { Sheet, SheetContent, SheetHeader, SheetTitle, SheetTrigger } from "@/components/ui/sheet";
import { Button } from "@/components/ui/button";
import { MetaLabel, IdentifierLabel } from "@/components/primitives/typography";
import { StatusBadge } from "@/components/status/status-badge";
import { cn } from "@/lib/utils";

/**
 * M10.5 Phase H: a narrow, reusable Artifact Inspector -- enough to satisfy
 * "[ View Artifact ]" inspectability without becoming a generic JSON
 * browser. Bounded: the JSON preview is capped, never a full unbounded
 * dump, and no secret-shaped fields are ever passed in by callers (this
 * component trusts, but callers must only pass already-public showcase
 * artifact data).
 */

export interface ArtifactInspectorData {
  artifactName: string;
  contractVersion?: string;
  incidentId?: string;
  modelRole?: string;
  sourceClassification?: string;
  sha256?: string;
  frozen?: boolean;
  relatedArtifacts?: string[];
  json?: unknown;
}

const JSON_PREVIEW_CHAR_LIMIT = 4000;

function boundedJsonPreview(value: unknown): { text: string; truncated: boolean } {
  const full = JSON.stringify(value, null, 2);
  if (full.length <= JSON_PREVIEW_CHAR_LIMIT) {
    return { text: full, truncated: false };
  }
  return { text: `${full.slice(0, JSON_PREVIEW_CHAR_LIMIT)}\n…`, truncated: true };
}

function Field({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex flex-col gap-0.5">
      <MetaLabel className="text-[0.65rem]">{label}</MetaLabel>
      <IdentifierLabel className="break-all">{value}</IdentifierLabel>
    </div>
  );
}

export function ArtifactInspectorButton({ data, className }: { data: ArtifactInspectorData; className?: string }) {
  const preview = data.json !== undefined ? boundedJsonPreview(data.json) : null;

  return (
    <Sheet>
      <SheetTrigger
        render={
          <Button variant="outline" size="sm" className={cn("font-mono", className)}>
            View artifact
          </Button>
        }
      />
      <SheetContent side="right" className="overflow-y-auto p-0">
        <SheetHeader>
          <SheetTitle className="font-mono">{data.artifactName}</SheetTitle>
        </SheetHeader>
        <div className="flex flex-col gap-4 px-4 pb-6">
          <div className="grid grid-cols-2 gap-3">
            <Field label="Contract" value={data.contractVersion ?? "—"} />
            <Field label="Incident" value={data.incidentId ?? "—"} />
            <Field label="Model role" value={data.modelRole ?? "—"} />
            <Field label="Source classification" value={data.sourceClassification ?? "—"} />
            <Field label="SHA-256" value={data.sha256 ?? "not derived"} />
            <div className="flex flex-col gap-0.5">
              <MetaLabel className="text-[0.65rem]">Status</MetaLabel>
              <StatusBadge status={data.frozen ? "supported" : "unavailable"} label={data.frozen ? "Frozen / accepted" : "Not frozen"} />
            </div>
          </div>

          {data.relatedArtifacts && data.relatedArtifacts.length > 0 ? (
            <div className="flex flex-col gap-1">
              <MetaLabel className="text-[0.65rem]">Related artifacts</MetaLabel>
              <ul className="flex flex-col gap-1">
                {data.relatedArtifacts.map((path) => (
                  <li key={path}>
                    <IdentifierLabel className="break-all">{path}</IdentifierLabel>
                  </li>
                ))}
              </ul>
            </div>
          ) : null}

          {preview ? (
            <div className="flex flex-col gap-1">
              <MetaLabel className="text-[0.65rem]">Bounded JSON preview{preview.truncated ? " (truncated)" : ""}</MetaLabel>
              <pre className="max-h-96 overflow-auto rounded-md border border-border-subtle bg-bg-elevated p-3 font-mono text-xs text-text-secondary">{preview.text}</pre>
            </div>
          ) : null}
        </div>
      </SheetContent>
    </Sheet>
  );
}
