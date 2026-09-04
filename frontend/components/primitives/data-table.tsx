import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

/**
 * Phase 5: the one dense comparison table used across the Lab. It bundles
 * the pieces every Lab table was repeating by hand — the mandatory
 * `overflow-x-auto` wrapper (so a wide table scrolls inside its own box and
 * never widens the document at 390px), a `min-width`, `border-collapse`, and
 * the mono-uppercase column-head row — so the responsive contract can't be
 * forgotten one table at a time.
 *
 * It is a plain styled `<table>`, not a data-grid: callers still write their
 * own `<tbody>` rows, keeping every value and its formatting under the
 * caller's control.
 */
export function DataTable({
  head,
  children,
  minWidth = 560,
  className,
  caption,
}: {
  /** The `<th>` cells for the single header row. */
  head: ReactNode;
  /** `<tr>` rows. */
  children: ReactNode;
  minWidth?: number;
  className?: string;
  caption?: string;
}) {
  return (
    // `w-full min-w-0` is load-bearing: without an explicit `min-width: 0`
    // this wrapper is a flex-column child whose default `min-width: auto`
    // equals the table's `min-width`, so the scroll container itself would
    // grow to the table's width and push the document sideways at narrow
    // viewports instead of scrolling internally.
    <div className="w-full min-w-0 overflow-x-auto">
      <table
        className={cn("w-full border-collapse text-sm", className)}
        style={{ minWidth: `${minWidth}px` }}
      >
        {caption ? <caption className="sr-only">{caption}</caption> : null}
        <thead>
          <tr className="border-b border-rule-standard text-left align-bottom text-text-muted">{head}</tr>
        </thead>
        {/* Deliberately no hover treatment. These are comparison tables with
            no selection and nothing to click; a row that lights up under the
            pointer would offer an affordance that is not there. Interactive
            feedback belongs on the links inside a row, which is where the
            incident corpus already puts it. */}
        <tbody>{children}</tbody>
      </table>
    </div>
  );
}

/** A single column head cell, mono / uppercase / compact — the Visual Law 2
 * signature for tabular metadata. */
export function Th({ children, className }: { children: ReactNode; className?: string }) {
  return <th className={cn("py-1 pr-3 font-mono text-xs font-medium uppercase tracking-wide last:pr-0", className)}>{children}</th>;
}
