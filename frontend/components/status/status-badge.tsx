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
 * The one canonical status pill. Always resolves color via
 * `resolveSemanticRole()` -- never hand-picks a color per call site.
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
          "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium",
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
