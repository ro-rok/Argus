import type { ReactNode } from "react";
import { MetaLabel, Caption } from "@/components/primitives/typography";
import { cn } from "@/lib/utils";

/**
 * Phase 5: one compact measurement, composed as an editorial figure on a
 * hairline rather than a filled card. This is the operational-density
 * counterpart to the homepage `StatTile` (which stays chapter-scale): same
 * "value over a rule, label beneath" grammar, smaller type, no surface fill,
 * so a row of them reads as a summary line and never as a dashboard tile.
 *
 * `tone` only ever shifts the value colour, and only to a *semantic* role
 * that is actually true of the number (a verified pass rate → supported; a
 * neutral count or topology fact → default). It is never decorative.
 */
type StatTone = "default" | "supported" | "insufficient" | "failed";

const TONE_CLASS: Record<StatTone, string> = {
  default: "text-text-primary",
  supported: "text-semantic-supported",
  insufficient: "text-semantic-insufficient",
  failed: "text-semantic-failed",
};

export function StatMeasure({
  label,
  value,
  caption,
  tone = "default",
  size = "md",
  previousValue,
  className,
}: {
  label: string;
  value: ReactNode;
  caption?: ReactNode;
  tone?: StatTone;
  /** "md" is the default headline figure; "sm" is for dense scalar sets
   * (evaluation metrics, calibration numbers) where a row of "md" values
   * would overwhelm. */
  size?: "md" | "sm";
  /** Optional superseded value, struck through, for an honest before/after. */
  previousValue?: ReactNode;
  className?: string;
}) {
  return (
    <div className={cn("flex flex-col border-t border-rule-emphasized pt-3", className)}>
      <span className="flex items-baseline gap-2">
        <span
          className={cn(
            "font-mono font-medium leading-none tracking-tight tabular-nums",
            size === "md" ? "text-2xl" : "text-base",
            TONE_CLASS[tone],
          )}
        >
          {value}
        </span>
        {previousValue !== undefined && previousValue !== null ? (
          <span className="font-mono text-xs text-text-muted line-through">{previousValue}</span>
        ) : null}
      </span>
      <MetaLabel className="mt-3 text-[0.65rem] text-text-secondary">{label}</MetaLabel>
      {caption ? <Caption className="mt-1 text-xs">{caption}</Caption> : null}
    </div>
  );
}
