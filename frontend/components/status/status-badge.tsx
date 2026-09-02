"use client";

import { resolveSemanticRole, SEMANTIC_ROLE_CLASSES, STATUS_LABELS, isActiveStatus, type StatusValue } from "@/lib/design/semantics";
import { ResolveStatusBadge } from "@/components/motion/primitives";
import { StatusPulseDot } from "@/components/motion/primitives";
import { cn } from "@/lib/utils";

type StatusBadgeProps = {
  /** Any status string. Unknown values fail safe to the "unavailable" (gray)
   * role rather than throwing or defaulting to a positive-looking color. */
  status: string;
  /** Override the display label; defaults to the canonical label for known
   * statuses, or the raw status string for unknown ones. */
  label?: string;
  className?: string;
};

/**
 * The canonical compact status label. It keeps its semantic token, but a
 * dot, text label, and left rule make the state legible without color.
 */
export function StatusBadge({ status, label, className }: StatusBadgeProps) {
  const role = resolveSemanticRole(status);
  const roleClasses = SEMANTIC_ROLE_CLASSES[role];
  const active = isActiveStatus(status);
  const displayLabel = label ?? STATUS_LABELS[status as StatusValue] ?? status;

  return (
    <ResolveStatusBadge motionKey={status}>
      <span
        role="status"
        className={cn(
          "inline-flex items-center gap-1.5 rounded-md border border-l-2 px-2 py-0.5 text-xs font-medium",
          roleClasses.bg,
          roleClasses.border,
          roleClasses.text,
          className,
        )}
      >
        <StatusPulseDot active={active} className={cn("size-1.5 rounded-full", roleClasses.dot)} />
        {displayLabel}
      </span>
    </ResolveStatusBadge>
  );
}
