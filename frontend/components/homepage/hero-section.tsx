"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { ArrowRight } from "lucide-react";
import { useReducedMotionSafe } from "@/lib/hooks/use-reduced-motion-safe";
import { useShowcaseIncident } from "@/lib/hooks/use-showcase-incident";
import { useInViewOnce } from "@/lib/hooks/use-in-view-once";
import { buildHeroFrames, type HeroFrame } from "@/lib/homepage/hero-data";
import { Display, Body, MetaLabel, Caption } from "@/components/primitives/typography";
import { Button } from "@/components/ui/button";
import { BackendHealthBadge } from "@/components/shell/backend-health-badge";
import { FadeInNewData } from "@/components/motion/primitives";
import { LoadingState, ErrorState } from "@/components/primitives/states";
import { cn } from "@/lib/utils";

const HERO_INCIDENT_ID = "REAL-INC-003";

/**
 * The hero's compressed micro-investigation. Autoplays once when scrolled
 * into view (Visual Law 3: bounded, not an idle loop), then holds the final
 * frame. `prefers-reduced-motion` skips straight to the final frame -- same
 * information, no forced animation (Phase P).
 */
export function HeroSection() {
  const { replayQuery } = useShowcaseIncident(HERO_INCIDENT_ID);
  const [containerRef, hasEntered] = useInViewOnce<HTMLDivElement>();
  const shouldReduceMotion = useReducedMotionSafe();
  const [frameIndex, setFrameIndex] = useState(0);
  const [isPlaying, setIsPlaying] = useState(false);
  const timeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const framesResult = replayQuery.data ? buildHeroFrames(replayQuery.data) : null;
  const frames: HeroFrame[] | null = framesResult?.available ? framesResult.value : null;

  // A single imperative playback controller, driven entirely through
  // setTimeout callbacks -- every setState call here happens inside a
  // deferred callback, never synchronously in an effect body, so mounting
  // (autoplay-once) and the Replay button share one code path instead of
  // two effects racing each other.
  const play = useCallback(
    (currentFrames: HeroFrame[]) => {
      if (timeoutRef.current) clearTimeout(timeoutRef.current);

      if (shouldReduceMotion) {
        timeoutRef.current = setTimeout(() => {
          setFrameIndex(currentFrames.length - 1);
          setIsPlaying(false);
        }, 0);
        return;
      }

      setIsPlaying(true);
      const advanceTo = (index: number) => {
        setFrameIndex(index);
        if (index >= currentFrames.length - 1) {
          setIsPlaying(false);
          return;
        }
        timeoutRef.current = setTimeout(
          () => advanceTo(index + 1),
          currentFrames[index + 1].presentationDelayMs,
        );
      };
      timeoutRef.current = setTimeout(() => advanceTo(0), 0);
    },
    [shouldReduceMotion],
  );

  useEffect(() => {
    if (!frames || !hasEntered) return;
    // Deferred one more macrotask out so nothing in this effect's own call
    // stack ever invokes a state setter directly -- `play` itself only ever
    // runs from inside a setTimeout callback, whether triggered here or from
    // the Replay button.
    const kickoff = setTimeout(() => play(frames), 0);
    return () => {
      clearTimeout(kickoff);
      if (timeoutRef.current) clearTimeout(timeoutRef.current);
    };
    // `play` only changes with shouldReduceMotion, already listed below.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [Boolean(frames), hasEntered, shouldReduceMotion]);

  function handleReplay() {
    if (!frames) return;
    play(frames);
  }

  const currentFrame = frames?.[frameIndex] ?? null;

  return (
    <section ref={containerRef} className="flex flex-col gap-8 py-12 sm:py-16">
      <div className="flex flex-col items-start gap-6 text-left">
        <MetaLabel>AI incident investigation, made inspectable</MetaLabel>
        <Display className="max-w-3xl">
          AI INCIDENT INVESTIGATION
          <br />
          FOR DISTRIBUTED SYSTEMS
        </Display>
        <Body className="max-w-xl text-base">
          ARGUS gathers operational evidence, retrieves trusted context, builds causal hypotheses,
          validates what the evidence actually supports, and gates remediation behind human
          approval.
        </Body>
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
          <Button size="lg" nativeButton={false} render={<Link href={`/incidents/${HERO_INCIDENT_ID}`} />}>
            Watch {HERO_INCIDENT_ID}
            <ArrowRight className="size-4" />
          </Button>
          <Button size="lg" variant="outline" nativeButton={false} render={<Link href="/investigate" />}>
            Start Investigation
          </Button>
        </div>
        <BackendHealthBadge className="mt-1" />
      </div>

      <div className="min-h-[260px] rounded-xl border border-border-subtle bg-bg-elevated p-6 sm:p-8">
        {replayQuery.isLoading ? <LoadingState label={`Loading ${HERO_INCIDENT_ID}`} /> : null}
        {replayQuery.isError ? (
          <ErrorState description={`${HERO_INCIDENT_ID}'s showcase replay could not be loaded right now.`} />
        ) : null}
        {framesResult && !framesResult.available ? <ErrorState description={framesResult.reason} /> : null}

        {frames && currentFrame ? (
          <div className="flex flex-col gap-6">
            <ol className="flex flex-wrap gap-x-4 gap-y-2" aria-label={`${HERO_INCIDENT_ID} investigation stages`}>
              {frames.map((frame, index) => (
                <li key={frame.event.event_id}>
                  <MetaLabel
                    as="span"
                    className={cn(
                      "transition-colors",
                      index === frameIndex ? "text-semantic-observation" : "text-text-muted",
                    )}
                  >
                    {index < frameIndex ? "✓ " : null}
                    {frame.stageLabel}
                  </MetaLabel>
                </li>
              ))}
            </ol>

            <FadeInNewData motionKey={currentFrame.event.event_id} className="flex flex-col gap-2">
              <p className="text-lg font-medium text-text-primary">{currentFrame.event.title}</p>
              <p className="text-sm text-text-secondary">{currentFrame.event.summary}</p>
            </FadeInNewData>

            <div className="flex items-center gap-4">
              <Button
                size="sm"
                variant="outline"
                onClick={handleReplay}
                disabled={isPlaying}
                aria-label={`Replay the ${HERO_INCIDENT_ID} micro-investigation`}
              >
                Replay
              </Button>
              <Button
                size="sm"
                variant="ghost"
                nativeButton={false}
                render={<Link href={`/incidents/${HERO_INCIDENT_ID}`} />}
              >
                View full investigation
              </Button>
              <Caption className="ml-auto">
                Real {HERO_INCIDENT_ID} events, compressed for presentation.
              </Caption>
            </div>
          </div>
        ) : null}
      </div>
    </section>
  );
}
