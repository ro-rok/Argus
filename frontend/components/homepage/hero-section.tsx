"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { ArrowRight } from "lucide-react";
import { useReducedMotionSafe } from "@/lib/hooks/use-reduced-motion-safe";
import { useShowcaseIncident } from "@/lib/hooks/use-showcase-incident";
import { useInViewOnce } from "@/lib/hooks/use-in-view-once";
import { buildHeroFrames, type HeroFrame } from "@/lib/homepage/hero-data";
import { MetaLabel, Caption, IdentifierLabel } from "@/components/primitives/typography";
import { Button } from "@/components/ui/button";
import { FadeInNewData } from "@/components/motion/primitives";
import { LoadingState, ErrorState } from "@/components/primitives/states";
import { InvestigationField } from "@/components/homepage/investigation-field";
import { cn } from "@/lib/utils";

const HERO_INCIDENT_ID = "REAL-INC-003";

/**
 * Phase 4 hero.
 *
 * Not a headline, a paragraph and two buttons over a product screenshot.
 * The opening composition is an oversized statement, a fine technical
 * annotation rail, and one real accepted incident entering the investigation
 * field beside it -- the same six REAL-INC-003 events the hero has always
 * played, recomposed as a chronological strip with a persistent inspector
 * line rather than a bordered card.
 *
 * The playback contract is unchanged from M10.3: it autoplays exactly once
 * when scrolled into view (Visual Law 3 -- bounded, never an idle loop),
 * holds the final frame, and `prefers-reduced-motion` lands directly on that
 * final frame instead of animating. Replay is an explicit user action.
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
    <section
      ref={containerRef}
      aria-labelledby="hero-heading"
      className="relative pb-16 pt-12 sm:pt-16 lg:pb-20 lg:pt-16"
    >
      <div className="lg:grid lg:grid-cols-[minmax(0,1fr)_minmax(0,42%)] lg:gap-x-12 xl:gap-x-16">
        <div className="flex min-w-0 flex-col">
          <MetaLabel>AI incident investigation, made inspectable</MetaLabel>

          <h1
            id="hero-heading"
            className="mt-8 max-w-[13ch] text-display font-sans font-medium tracking-tight text-text-primary text-balance"
          >
            AI INCIDENT INVESTIGATION
            <br />
            FOR DISTRIBUTED SYSTEMS
          </h1>

          {/* The thesis, kept to one sentence so the opening composition
              stays a statement rather than a product paragraph. */}
          <p className="mt-8 max-w-[46ch] border-l border-rule-emphasized pl-5 text-lg leading-relaxed text-text-secondary sm:text-xl">
            An investigation that shows what the evidence establishes, what it does not, and where a
            human still has to decide.
          </p>

          <div className="mt-8 flex flex-col gap-3 sm:flex-row sm:items-center">
            <Button size="lg" nativeButton={false} render={<Link href={`/incidents/${HERO_INCIDENT_ID}`} />}>
              Replay {HERO_INCIDENT_ID}
              <ArrowRight className="size-4" />
            </Button>
            <Button size="lg" variant="outline" nativeButton={false} render={<Link href="#disturbance" />}>
              Follow the investigation
            </Button>
          </div>

          {/* One accepted incident, entering the field. */}
          <div className="mt-12 border-t border-rule-emphasized pt-5">
            <div className="flex items-baseline justify-between gap-4">
              <IdentifierLabel className="text-text-secondary">{HERO_INCIDENT_ID}</IdentifierLabel>
              <span className="font-mono text-annotation uppercase tracking-[0.14em] text-text-muted">
                accepted replay
              </span>
            </div>

            {replayQuery.isLoading ? (
              <div className="mt-6 min-h-40">
                <LoadingState label={`Loading ${HERO_INCIDENT_ID}`} />
              </div>
            ) : null}
            {replayQuery.isError ? (
              <div className="mt-6 min-h-40">
                <ErrorState
                  description={`${HERO_INCIDENT_ID}'s showcase replay could not be loaded right now.`}
                />
              </div>
            ) : null}
            {framesResult && !framesResult.available ? (
              <div className="mt-6 min-h-40">
                <ErrorState description={framesResult.reason} />
              </div>
            ) : null}

            {frames && currentFrame ? (
              <div className="mt-5 flex flex-col gap-5">
                <ol
                  className="flex flex-wrap gap-x-6 gap-y-2"
                  aria-label={`${HERO_INCIDENT_ID} investigation stages`}
                >
                  {frames.map((frame, index) => {
                    const isCurrent = index === frameIndex;
                    const isPast = index < frameIndex;
                    return (
                      <li
                        key={frame.event.event_id}
                        aria-current={isCurrent ? "step" : undefined}
                        className="flex items-center gap-2"
                      >
                        <span
                          aria-hidden="true"
                          className={cn(
                            "size-1.5 shrink-0 transition-colors duration-[var(--motion-control)]",
                            isCurrent
                              ? "bg-semantic-observation"
                              : isPast
                                ? "bg-text-muted"
                                : "bg-rule-emphasized",
                          )}
                        />
                        <MetaLabel
                          as="span"
                          className={cn(
                            "transition-colors duration-[var(--motion-control)]",
                            isCurrent ? "text-text-primary" : isPast ? "text-text-secondary" : "text-text-muted",
                          )}
                        >
                          {frame.stageLabel}
                        </MetaLabel>
                      </li>
                    );
                  })}
                </ol>

                <FadeInNewData
                  motionKey={currentFrame.event.event_id}
                  className="flex min-h-24 flex-col gap-2 border-l border-semantic-observation/50 pl-5"
                >
                  <p className="text-base font-medium text-text-primary">{currentFrame.event.title}</p>
                  <p className="max-w-[64ch] text-sm leading-relaxed text-text-secondary">
                    {currentFrame.event.summary}
                  </p>
                </FadeInNewData>

                <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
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
                  <Caption className="ml-auto">Real events, compressed for presentation.</Caption>
                </div>
              </div>
            ) : null}
          </div>
        </div>

        {/* The investigation field at its origin: measured, and holding one
            disturbance. The sticky field in the chapter stage below picks up
            from exactly this state, so the handoff reads as one continuous
            surface rather than two separate visuals. */}
        <div className="mt-14 hidden min-w-0 lg:mt-0 lg:block">
          <div className="sticky top-24 flex h-[calc(100svh-7rem)] items-center">
            <InvestigationField className="w-full" chapterIndex={0} idPrefix="field-hero" />
          </div>
        </div>
      </div>
    </section>
  );
}
