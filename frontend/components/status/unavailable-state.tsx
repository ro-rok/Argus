import { AlertCircle } from "lucide-react";
import { cn } from "@/lib/utils";

type UnavailableStateProps = {
  /** The exact, honest reason -- never a generic "Something went wrong."
   * Example: "Raw evidence unavailable for this artifact generation." */
  reason: string;
  variant?: "inline" | "block";
  className?: string;
};

/**
 * Data Integrity Law, structural enforcement: the ONE place that renders
 * "this data does not exist," so no component can quietly substitute a
 * fabricated default instead. Always requires an explicit `reason` --
 * there is no default message, by design.
 */
export function UnavailableState({ reason, variant = "block", className }: UnavailableStateProps) {
  if (variant === "inline") {
    return (
      <span className={cn("font-mono text-xs text-text-muted italic", className)}>{reason}</span>
    );
  }

  return (
    <div
      role="status"
      className={cn(
        "flex items-start gap-3 border-y border-rule-standard bg-surface-annotation px-3 py-3 text-sm text-text-muted",
        className,
      )}
    >
      <AlertCircle className="mt-0.5 size-3.5 shrink-0 text-semantic-unavailable" aria-hidden="true" />
      <span><span className="mr-2 font-mono text-[0.6875rem] uppercase tracking-[0.1em] text-text-secondary">Unavailable</span>{reason}</span>
    </div>
  );
}
