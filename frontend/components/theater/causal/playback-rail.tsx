"use client";

import { RailSurface } from "@/components/primitives/surfaces";
import type { TimelineEntryPresentation } from "@/lib/investigation/projection-types";
import { cn } from "@/lib/utils";
import { PlaybackControls } from "../playback-controls";
import { ChronologyStrip } from "./chronology-strip";

/**
 * Phase 2 playback rail: the exact operational control surface. It stays
 * DOM, always visible (never hover-only), keyboard-first. It hosts the
 * precise transport controls and the canonical `role="list"` chronology
 * scrubber that owns the cursor. It visually coordinates with the field
 * above but remains a distinct instrument.
 */
export function PlaybackRail({
  entries,
  className,
}: {
  entries: TimelineEntryPresentation[];
  className?: string;
}) {
  return (
    <RailSurface className={cn("flex min-w-0 flex-col gap-3 overflow-hidden rounded-lg px-4 py-3", className)}>
      <PlaybackControls timelineLength={entries.length} />
      <ChronologyStrip entries={entries} />
    </RailSurface>
  );
}
