"use client";

import { forwardRef } from "react";
import type { TimelineEntryPresentation } from "@/lib/investigation/projection-types";
import { FIELD_LANE_BY_ID, type FieldLaneId } from "@/lib/investigation/field-lanes";
import { cn } from "@/lib/utils";

/**
 * One record in the Causal Field. Lanes are told apart by SHAPE, position,
 * and label — never by borrowing a frozen semantic colour decoratively.
 * The single exception is the Human boundary lane, whose gold rule is the
 * authoritative "human authority" meaning from `lib/design/semantics.ts`,
 * not decoration.
 *
 * The mark is a real <button> with a full text label, `aria-pressed` for
 * the inspected-record state, and a data-lane hook for the connector layer.
 * Selecting it opens the Inspector; it does NOT move the observation
 * frontier (that stays with the scrub cursor).
 */

const LANE_SHAPE: Record<FieldLaneId, string> = {
  onset: "size-3 rotate-45 rounded-[1px] bg-text-primary",
  context: "h-3 w-3.5 rounded-[1px] border-l-2 border-text-secondary bg-surface-hover",
  observation: "size-3 rounded-[1px] border-l-2 border-text-primary bg-text-secondary",
  reasoning: "h-3 w-5 rounded-full border border-text-primary bg-transparent",
  human_boundary: "h-5 w-1.5 rounded-[1px] bg-semantic-human",
  action: "size-3 rounded-[1px] border-r-2 border-text-primary bg-text-secondary",
};

export interface FieldRecordMarkProps {
  entry: TimelineEntryPresentation;
  lane: FieldLaneId;
  /** px position within the field's positioned container. */
  x: number;
  y: number;
  selected: boolean;
  /** Highlighted because it is at the observation frontier (the scrub cursor). */
  atFrontier: boolean;
  /** Highlighted because it cites / is cited by the current evidence selection. */
  related: boolean;
  onSelect: (entry: TimelineEntryPresentation) => void;
}

export const FieldRecordMark = forwardRef<HTMLButtonElement, FieldRecordMarkProps>(function FieldRecordMark(
  { entry, lane, x, y, selected, atFrontier, related, onSelect },
  ref,
) {
  const laneDef = FIELD_LANE_BY_ID[lane];
  const label = `Sequence ${entry.sequence}. ${laneDef.label}. ${entry.title}. ${entry.summary}`;

  return (
    <button
      ref={ref}
      type="button"
      data-lane={lane}
      data-record-id={entry.id}
      aria-pressed={selected}
      aria-label={label}
      title={`${entry.title} — ${entry.summary}`}
      onClick={() => onSelect(entry)}
      style={{ left: x, top: y }}
      className={cn(
        // A generous transparent hit area (>=32px) around the small visual mark.
        "absolute flex size-8 -translate-x-1/2 -translate-y-1/2 items-center justify-center rounded-md",
        "transition-[background-color,box-shadow] duration-[var(--motion-micro)]",
        "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring",
        "hover:bg-surface-hover/60",
        selected && "bg-surface-selected ring-2 ring-focus-ring",
        !selected && related && "ring-1 ring-focus-ring/60",
      )}
    >
      <span
        aria-hidden
        className={cn(
          LANE_SHAPE[lane],
          "transition-transform duration-[var(--motion-control)] ease-[var(--ease-instrument)]",
          // Selection is felt as well as seen. Bounded and small: the mark
          // stays the same shape and the same colour, so nothing about the
          // record's class or status is restated by the movement.
          selected && "scale-125",
          atFrontier && "shadow-[0_0_0_3px_var(--color-bg-elevated),0_0_0_4px_var(--color-text-secondary)]",
        )}
      />
    </button>
  );
});
