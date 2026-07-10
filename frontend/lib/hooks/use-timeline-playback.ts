"use client";

import { useEffect } from "react";
import { useInvestigationTheaterStore } from "@/stores/investigation-theater";

const BASE_STEP_INTERVAL_MS = 1200;

/** Advances the theater's cursor on an interval while `isPlaying` is true.
 * Speed multiplies step frequency (1x/2x/4x/8x); reaching the live tip
 * stops playback automatically (handled by `stepForward` itself). Pure
 * timer wiring -- holds no investigation data. */
export function useTimelinePlayback(timelineLength: number) {
  const isPlaying = useInvestigationTheaterStore((state) => state.isPlaying);
  const playbackSpeed = useInvestigationTheaterStore((state) => state.playbackSpeed);
  const stepForward = useInvestigationTheaterStore((state) => state.stepForward);

  useEffect(() => {
    if (!isPlaying || timelineLength === 0) return;
    const intervalMs = BASE_STEP_INTERVAL_MS / playbackSpeed;
    const id = window.setInterval(() => stepForward(timelineLength), intervalMs);
    return () => window.clearInterval(id);
  }, [isPlaying, playbackSpeed, timelineLength, stepForward]);
}
