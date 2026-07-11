import type { ReactNode } from "react";
import { MetaLabel, Body } from "@/components/primitives/typography";
import { cn } from "@/lib/utils";

/**
 * M10.5.1: a single, concise "why does this matter architecturally" closing
 * note for each of the five technical Lab tabs. Purely presentational --
 * introduces no new data, metric, or builder field. Callers pass the exact
 * same already-derived facts shown elsewhere on the tab, phrased as a
 * takeaway rather than a new claim.
 */
export function EngineeringTakeaway({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <section aria-label="Engineering takeaway" className={cn("flex flex-col gap-2 rounded-lg border border-border-subtle bg-bg-elevated p-4", className)}>
      <MetaLabel className="text-[0.65rem] text-text-muted">Engineering takeaway</MetaLabel>
      <Body className="text-sm">{children}</Body>
    </section>
  );
}
