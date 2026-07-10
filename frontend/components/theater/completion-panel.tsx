import { CardTitle, Caption } from "@/components/primitives/typography";
import { UnavailableState } from "@/components/status/unavailable-state";
import { MetadataLabel } from "@/components/status/metadata-label";
import type { Maybe } from "@/lib/investigation/projection-types";

export function CompletionPanel({
  finalState,
  recovery,
  className,
}: {
  finalState: Maybe<Record<string, unknown>>;
  recovery: Maybe<Record<string, unknown>>;
  className?: string;
}) {
  return (
    <div className={className}>
      <CardTitle className="mb-3">Outcome</CardTitle>
      {finalState.available ? (
        <div className="flex flex-col gap-1.5">
          {Object.entries(finalState.value)
            .filter(([, v]) => v !== null && v !== undefined && typeof v !== "object")
            .map(([key, value]) => (
              <MetadataLabel key={key} label={key} value={String(value)} />
            ))}
        </div>
      ) : (
        <UnavailableState reason={finalState.reason} />
      )}

      <Caption className="mb-2 mt-4 font-mono uppercase tracking-wide">Recovery</Caption>
      {recovery.available ? (
        <pre className="overflow-x-auto rounded-md border border-border-subtle bg-surface p-3 text-xs text-text-secondary">
          {JSON.stringify(recovery.value, null, 2)}
        </pre>
      ) : (
        <UnavailableState variant="inline" reason={recovery.reason} />
      )}
    </div>
  );
}
