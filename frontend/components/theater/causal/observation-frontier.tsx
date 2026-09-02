import { cn } from "@/lib/utils";

/**
 * Phase 2 observation frontier: a restrained vertical registration line that
 * marks "everything up to here belongs to the currently selected as-of
 * window". It is a knowledge-in-time boundary, not a certainty or progress
 * signal, and never a scanner/glow. Future records are simply absent from
 * the rendered projection — nothing to its right is dimmed or previewed
 * because nothing to its right exists.
 *
 * DOM, not SVG, so the label is real text for assistive tech and high zoom.
 */
export function ObservationFrontier({
  x,
  top,
  height,
  label,
  isHistorical,
  align = "left",
  className,
}: {
  /** Left offset in px within the field's positioned container. */
  x: number;
  top: number;
  height: number;
  /** e.g. "As of seq 14" or "Latest available · seq 30". */
  label: string;
  isHistorical: boolean;
  /** "right" pulls the label leftward from the rule so it never clips the
   * scroller's right edge when the frontier is at the last slot. */
  align?: "left" | "right";
  className?: string;
}) {
  return (
    <div
      aria-hidden="true"
      className={cn("pointer-events-none absolute z-10", className)}
      style={{ left: x, top, height }}
    >
      <div className="flex h-full flex-col items-center">
        <span className={cn("h-1.5 w-1.5 -translate-y-[3px] rounded-[1px]", isHistorical ? "bg-semantic-human" : "bg-text-secondary")} />
        <span className={cn("w-0.5 flex-1", isHistorical ? "bg-semantic-human/70" : "bg-text-secondary/55")} />
        <span className={cn("h-1.5 w-1.5 translate-y-[3px] rounded-[1px]", isHistorical ? "bg-semantic-human" : "bg-text-secondary")} />
      </div>
      <span
        className={cn(
          "absolute top-full mt-1 whitespace-nowrap font-mono text-[0.625rem] uppercase tracking-[0.14em]",
          align === "right" ? "right-0 pr-1 text-right" : "left-1/2 -translate-x-1/2",
          isHistorical ? "text-semantic-human" : "text-text-muted",
        )}
      >
        {label}
      </span>
    </div>
  );
}
