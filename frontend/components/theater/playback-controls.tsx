"use client";

import { ChevronsLeft, ChevronLeft, ChevronRight, ChevronsRight, Pause, Play } from "lucide-react";
import { Button } from "@/components/ui/button";
import { PLAYBACK_SPEEDS, useInvestigationTheaterStore, type PlaybackSpeed } from "@/stores/investigation-theater";
import { cn } from "@/lib/utils";

export function PlaybackControls({ timelineLength, className }: { timelineLength: number; className?: string }) {
  const cursorIndex = useInvestigationTheaterStore((state) => state.cursorIndex);
  const isPlaying = useInvestigationTheaterStore((state) => state.isPlaying);
  const playbackSpeed = useInvestigationTheaterStore((state) => state.playbackSpeed);
  const jumpToStart = useInvestigationTheaterStore((state) => state.jumpToStart);
  const jumpToLive = useInvestigationTheaterStore((state) => state.jumpToLive);
  const stepBackward = useInvestigationTheaterStore((state) => state.stepBackward);
  const stepForward = useInvestigationTheaterStore((state) => state.stepForward);
  const togglePlay = useInvestigationTheaterStore((state) => state.togglePlay);
  const setPlaybackSpeed = useInvestigationTheaterStore((state) => state.setPlaybackSpeed);

  const atStart = cursorIndex === 0;
  const atLiveTip = cursorIndex === null;
  const disabled = timelineLength === 0;

  return (
    <div className={cn("flex flex-wrap items-center gap-2", className)} role="group" aria-label="Timeline playback controls">
      <Button variant="ghost" size="icon-sm" disabled={disabled || atStart} onClick={jumpToStart} aria-label="Jump to start">
        <ChevronsLeft />
      </Button>
      <Button variant="ghost" size="icon-sm" disabled={disabled || atStart} onClick={() => stepBackward(timelineLength)} aria-label="Step backward">
        <ChevronLeft />
      </Button>
      <Button
        variant="outline"
        size="icon-sm"
        disabled={disabled}
        onClick={togglePlay}
        aria-label={isPlaying ? "Pause" : "Play"}
        aria-pressed={isPlaying}
      >
        {isPlaying ? <Pause /> : <Play />}
      </Button>
      <Button variant="ghost" size="icon-sm" disabled={disabled || atLiveTip} onClick={() => stepForward(timelineLength)} aria-label="Step forward">
        <ChevronRight />
      </Button>
      <Button variant="ghost" size="icon-sm" disabled={disabled || atLiveTip} onClick={jumpToLive} aria-label="Jump to latest">
        <ChevronsRight />
      </Button>

      <div className="ml-2 flex items-center gap-1" role="group" aria-label="Playback speed">
        {PLAYBACK_SPEEDS.map((speed: PlaybackSpeed) => (
          <Button
            key={speed}
            variant={playbackSpeed === speed ? "secondary" : "ghost"}
            size="xs"
            disabled={disabled}
            aria-pressed={playbackSpeed === speed}
            onClick={() => setPlaybackSpeed(speed)}
          >
            {speed}x
          </Button>
        ))}
      </div>

      <span className="ml-auto font-mono text-xs text-text-muted">
        {disabled ? "No timeline yet" : atLiveTip ? `Latest (${timelineLength} events)` : `Step ${(cursorIndex ?? 0) + 1} / ${timelineLength}`}
      </span>
    </div>
  );
}
