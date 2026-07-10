import type { ReactNode } from "react";
import { Loader2, Inbox } from "lucide-react";
import { UnavailableState } from "@/components/status/unavailable-state";
import { cn } from "@/lib/utils";

/**
 * Loading/empty/error/unavailable state foundation (Phase O). Never use a
 * generic "Something went wrong." when a more specific, honest message is
 * available -- and never expose a raw exception/stack trace to the user.
 */

export function LoadingState({ label = "Loading", className }: { label?: string; className?: string }) {
  return (
    <div role="status" className={cn("flex items-center gap-2 text-sm text-text-muted", className)}>
      <Loader2 className="size-4 animate-spin" aria-hidden="true" />
      <span>{label}</span>
    </div>
  );
}

export function EmptyState({
  title,
  description,
  icon,
  action,
  className,
}: {
  title: string;
  description?: string;
  icon?: ReactNode;
  action?: ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "flex flex-col items-center gap-3 rounded-lg border border-dashed border-border-subtle px-6 py-12 text-center",
        className,
      )}
    >
      <span className="text-text-muted" aria-hidden="true">
        {icon ?? <Inbox className="size-6" />}
      </span>
      <div className="flex flex-col gap-1">
        <p className="text-sm font-medium text-text-primary">{title}</p>
        {description ? <p className="text-sm text-text-muted">{description}</p> : null}
      </div>
      {action}
    </div>
  );
}

export function ErrorState({
  title = "This didn't load",
  description,
  action,
  className,
}: {
  title?: string;
  /** A specific, safe-to-display message -- never a raw exception/stack
   * trace. */
  description: string;
  action?: ReactNode;
  className?: string;
}) {
  return (
    <div
      role="alert"
      className={cn(
        "flex flex-col items-start gap-2 rounded-lg border border-semantic-failed/30 bg-semantic-failed/5 px-4 py-3",
        className,
      )}
    >
      <p className="text-sm font-medium text-semantic-failed">{title}</p>
      <p className="text-sm text-text-secondary">{description}</p>
      {action}
    </div>
  );
}

/** The backend (Render) is unreachable or asleep. Never invents which
 * subsystem is at fault -- see components/shell/backend-health-badge.tsx. */
export function BackendUnavailableState({ className }: { className?: string }) {
  return (
    <UnavailableState
      reason="Backend is unavailable right now. Static content remains available."
      className={className}
    />
  );
}

/** A specific historical artifact field was never captured/persisted at
 * generation time -- distinct from a live backend outage. */
export function HistoricalUnavailableState({
  reason = "Raw evidence unavailable for this artifact generation.",
  className,
}: {
  reason?: string;
  className?: string;
}) {
  return <UnavailableState reason={reason} className={className} />;
}
