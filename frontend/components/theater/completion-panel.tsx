import { CardTitle, Caption } from "@/components/primitives/typography";
import { UnavailableState } from "@/components/status/unavailable-state";
import { MetadataLabel } from "@/components/status/metadata-label";
import type { Maybe } from "@/lib/investigation/projection-types";

/** The live reducer's `finalState.value.eventPayload` carries the terminal
 * event's own bounded payload (`safe_failure_reason` for a failed run,
 * `reason` for an escalation), see `event-reducer.ts::deriveFinalState()`.
 * Both are already length-bounded and safety-checked on the backend
 * (`app/agent/investigation/event_payloads.py::bound_text`); this is the
 * one place that text is available, so surfacing it here is what actually
 * answers "why did the investigation stop" instead of only "that it stopped".
 * Showcase replay's `finalState.value` has an entirely different shape with
 * no `eventPayload` key, so this extraction is a no-op there by construction. */
function terminalReason(finalStateValue: Record<string, unknown>): string | null {
  const eventPayload = finalStateValue.eventPayload;
  if (!eventPayload || typeof eventPayload !== "object") return null;
  const payload = eventPayload as Record<string, unknown>;
  const reason = payload.safe_failure_reason ?? payload.reason;
  return typeof reason === "string" && reason.length > 0 ? reason : null;
}

export function CompletionPanel({
  finalState,
  recovery,
  className,
}: {
  finalState: Maybe<Record<string, unknown>>;
  recovery: Maybe<Record<string, unknown>>;
  className?: string;
}) {
  const reason = finalState.available ? terminalReason(finalState.value) : null;

  return (
    <div className={className}>
      <CardTitle className="mb-3">Outcome</CardTitle>
      {finalState.available ? (
        <div className="flex flex-col gap-1.5">
          {reason ? (
            <div className="rounded-md border border-border-subtle bg-surface p-3">
              <Caption className="mb-1 font-mono uppercase tracking-wide">Why it stopped</Caption>
              <p className="text-sm text-text-secondary">{reason}</p>
            </div>
          ) : null}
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
