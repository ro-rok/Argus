import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

/**
 * A horizontally-scrollable rail for dense instrument content (Phase Q:
 * "support horizontal overflow only where unavoidable"). Snap-scrolling so
 * it stays usable on mobile rather than requiring pixel-precise dragging.
 */
export function ContentRail({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <div
      className={cn(
        "flex snap-x snap-mandatory gap-3 overflow-x-auto pb-2 [-webkit-overflow-scrolling:touch]",
        className,
      )}
    >
      {children}
    </div>
  );
}
