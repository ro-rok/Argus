import { UnavailableState } from "@/components/status/unavailable-state";
import { cn } from "@/lib/utils";

type MetricValueProps = {
  value: number | string | null | undefined;
  unit?: string;
  /** Required whenever `value` is nullish -- the Data Integrity Law forbids
   * a silent/generic fallback for a genuinely missing measurement. */
  unavailableReason?: string;
  className?: string;
};

/**
 * Renders a real measured value, or an honest, specific unavailable state
 * -- never a fabricated placeholder number. Example:
 *   <MetricValue value={1358} unit="ms" />                 -> "1,358 ms"
 *   <MetricValue value={null} unavailableReason="..." />    -> honest text
 */
export function MetricValue({ value, unit, unavailableReason, className }: MetricValueProps) {
  if (value === null || value === undefined) {
    return (
      <UnavailableState
        variant="inline"
        reason={unavailableReason ?? "Not captured for this artifact generation."}
        className={className}
      />
    );
  }

  const formatted = typeof value === "number" ? value.toLocaleString("en-US") : value;

  return (
    <span className={cn("font-mono text-text-primary", className)}>
      {formatted}
      {unit ? <span className="ml-1 text-text-secondary">{unit}</span> : null}
    </span>
  );
}
