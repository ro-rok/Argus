import { StatusBadge } from "@/components/status/status-badge";
import type { LifecycleStatus } from "@/lib/investigation/projection-types";

const LIFECYCLE_STATUS_LABELS: Record<LifecycleStatus, string> = {
  idle: "Queued",
  starting: "Starting",
  running: "Running",
  completed: "Completed",
  escalated: "Escalated",
  failed: "Failed",
  cancelled: "Cancelled",
  unknown: "Unknown",
};

/** Maps a lifecycle status onto the design system's status vocabulary
 * (`lib/design/semantics.ts`) so the color is always resolved through
 * `resolveSemanticRole()`, never hand-picked here. */
const LIFECYCLE_STATUS_TO_DESIGN_STATUS: Record<LifecycleStatus, string> = {
  idle: "unavailable",
  starting: "running",
  running: "running",
  completed: "completed",
  escalated: "pending_human",
  failed: "failed",
  cancelled: "unavailable",
  unknown: "not_assessable",
};

export function LifecycleBadge({ status, className }: { status: LifecycleStatus; className?: string }) {
  return (
    <StatusBadge status={LIFECYCLE_STATUS_TO_DESIGN_STATUS[status]} label={LIFECYCLE_STATUS_LABELS[status]} className={className} />
  );
}
