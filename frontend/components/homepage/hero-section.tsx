"use client";

import { Fragment, useCallback, useEffect, useRef, useState, type CSSProperties } from "react";
import Link from "next/link";
import { ArrowRight } from "lucide-react";
import { motion, useScroll, useTransform } from "motion/react";
import { useReducedMotionSafe } from "@/lib/hooks/use-reduced-motion-safe";
import { useShowcaseIncident } from "@/lib/hooks/use-showcase-incident";
import { useInViewOnce } from "@/lib/hooks/use-in-view-once";
import { buildHeroFrames, type HeroFrame } from "@/lib/homepage/hero-data";
import { HERO, beatStyle, fieldHandoffProgress } from "@/lib/motion/homepage-choreography";
import { MOTION_CATEGORY } from "@/lib/motion/tokens";
import { MetaLabel, Caption, IdentifierLabel } from "@/components/primitives/typography";
import { Button } from "@/components/ui/button";
import { DrawRule, Fade, LiftLine, MarkIn, Rise } from "@/components/motion/reveal";
import { LoadingState, ErrorState } from "@/components/primitives/states";
import { InvestigationField } from "@/components/homepage/investigation-field";
import { cn } from "@/lib/utils";

const HERO_INCIDENT_ID = "REAL-INC-003";

/** The headline, as the word groups it is composed from. Joined back
 * together with real spaces, so the `h1`'s text content and accessible name
 * are exactly the two sentences the product has always led with. */
const HEADLINE_GROUPS = [
  { text: "AI INCIDENT", beat: HERO.headline1 },
  { text: "INVESTIGATION", beat: HERO.headline2 },
  { text: "FOR DISTRIBUTED", beat: HERO.headline3 },
  { text: "SYSTEMS", beat: HERO.headline4 },
];

/**
 * Phase 4 hero, choreographed in Phase 8.
 *
 * Not a headline, a paragraph and two buttons over a product screenshot.
 * The opening composition is an oversized statement, a fine technical
 * annotation rail, and one real accepted incident entering the investigation
 * field beside it -- the same six REAL-INC-003 events the hero has always
 * played, recomposed as a chronological strip with a persistent inspector
 * line rather than a bordered card.
 *
 * What Phase 8 changed is that the composition now ASSEMBLES rather than
 * simply being present. The order is the hierarchy: the measured frame, the
 * category line, the claim, the argument, the actions, and last the accepted
 * evidence beside it. The field composes on its own clock in parallel. Every
 * word a reader needs has arrived inside 1.5 seconds (asserted in
 * `tests/homepage-choreography.test.ts`), there is no preloader, and nothing
 * is gated behind a finished animation.
 *
 * The entrance is CSS, driven by `data-argus-reveal="shown"` in the server
 * markup, so it starts at first paint instead of waiting for hydration, it
 * cannot produce a hydration mismatch, and it costs no React renders. A
 * reduced-motion reader receives the settled composition with no rule that
 * could hide anything, not even for a frame.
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

  // The departing half of the field handoff (see `fieldHandoffProgress`).
  // Presentation only: it derives one opacity from where the page already
  // is, owns no state, and never re-renders React.
  const { scrollY } = useScroll();
  const fieldHandoff = useTransform(scrollY, (value) =>
    typeof window === "undefined" ? 1 : 1 - fieldHandoffProgress(value, window.innerHeight),
  );

  return (
    <section
      ref={containerRef}
      aria-labelledby="hero-heading"
      data-argus-reveal="shown"
      className="relative pb-16 pt-12 sm:pt-16 lg:pb-20 lg:pt-16"
    >
      <div className="lg:grid lg:grid-cols-[minmax(0,1fr)_minmax(0,46%)] lg:gap-x-12 xl:gap-x-16">
        <div className="flex min-w-0 flex-col">
          {/* The measure the composition is set against, drawn before
              anything is set on it. Same grammar as the field's own frame. */}
          <div className="flex items-center gap-4">
            <DrawRule beat={HERO.frameRule} className="h-px w-10 shrink-0 bg-rule-emphasized" />
            <Fade beat={HERO.eyebrow} as="span" className="min-w-0">
              <MetaLabel as="span">AI incident investigation, made inspectable</MetaLabel>
            </Fade>
          </div>

          <h1
            id="hero-heading"
            className="mt-8 max-w-[13ch] text-display font-sans font-medium tracking-tight text-text-primary text-balance"
          >
            {HEADLINE_GROUPS.map((group, index) => (
              // Space as a direct sibling, for the same accessible name
              // reason documented in components/motion/reveal.tsx.
              <Fragment key={group.text}>
                {index > 0 ? " " : null}
                <LiftLine beat={group.beat}>{group.text}</LiftLine>
              </Fragment>
            ))}
          </h1>

          {/* The thesis, kept to one sentence so the opening composition
              stays a statement rather than a product paragraph. Its rule
              draws downward first, so the sentence arrives already anchored
              to the structure rather than floating in. */}
          <div className="relative mt-8 max-w-[46ch] pl-5">
            <DrawRule
              beat={HERO.thesisRule}
              axis="y"
              className="absolute left-0 top-0 h-full w-px bg-rule-emphasized"
            />
            <Rise beat={HERO.thesis} as="p" className="text-lg leading-relaxed text-text-secondary sm:text-xl">
              An investigation that shows what the evidence establishes, what it does not, and where a
              human still has to decide.
            </Rise>
          </div>

          <div className="mt-8 flex flex-col gap-3 sm:flex-row sm:items-center">
            <Button
              size="lg"
              className="argus-rise"
              style={beatStyle(HERO.ctaPrimary) as CSSProperties}
              nativeButton={false}
              render={<Link href={`/incidents/${HERO_INCIDENT_ID}`} />}
            >
              Replay {HERO_INCIDENT_ID}
              <ArrowRight className="argus-cta-arrow size-4" />
            </Button>
            <Button
              size="lg"
              variant="outline"
              className="argus-rise"
              style={beatStyle(HERO.ctaSecondary) as CSSProperties}
              nativeButton={false}
              render={<Link href="#disturbance" />}
            >
              Follow the investigation
            </Button>
          </div>

          {/* One accepted incident, entering the field. */}
          <div className="relative mt-12 pt-5">
            <DrawRule beat={HERO.stripRule} className="absolute left-0 top-0 h-px w-full bg-rule-emphasized" />
            <Fade beat={HERO.stripLabel} className="flex items-baseline justify-between gap-4">
              <IdentifierLabel className="text-text-secondary">{HERO_INCIDENT_ID}</IdentifierLabel>
              <span className="font-mono text-annotation uppercase tracking-[0.14em] text-text-muted">
                accepted replay
              </span>
            </Fade>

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
                        <StageMark isCurrent={isCurrent} isPast={isPast} index={index} />
                        <MetaLabel
                          as="span"
                          className={cn(
                            "transition-colors duration-[var(--motion-state)]",
                            isCurrent ? "text-text-primary" : isPast ? "text-text-secondary" : "text-text-muted",
                          )}
                        >
                          {frame.stageLabel}
                        </MetaLabel>
                      </li>
                    );
                  })}
                </ol>

                {/* The inspector line for whichever stage is current. One
                    cue per event: the record hands off, and the rule beside
                    it simply stays. An earlier revision also redrew the rule
                    on every advance, which said the same thing twice, six
                    times per replay. */}
                <div className="relative min-h-24 border-l border-semantic-observation/50 pl-5">
                  <StageInspector motionKey={currentFrame.event.event_id} reduced={shouldReduceMotion}>
                    <p className="text-base font-medium text-text-primary">{currentFrame.event.title}</p>
                    <p className="mt-2 max-w-[64ch] text-sm leading-relaxed text-text-secondary">
                      {currentFrame.event.summary}
                    </p>
                  </StageInspector>
                </div>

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
            surface rather than two separate visuals. This is the one copy of
            the field that composes itself and the one that carries the
            ambient drift and the pointer depth response. */}
        <div className="mt-14 hidden min-w-0 lg:mt-0 lg:block">
          <motion.div
            className="sticky top-24 flex h-[66svh] items-center"
            style={shouldReduceMotion ? undefined : { opacity: fieldHandoff }}
          >
            <InvestigationField
              className="aspect-[3/2] w-full"
              chapterIndex={0}
              idPrefix="field-hero"
              entrance
              ambient
            />
          </motion.div>
        </div>
      </div>
    </section>
  );
}

/**
 * The mark for one investigation stage. The stage the reader is on
 * materialises when it becomes current, which is the whole visible signal
 * that the compressed replay has advanced; past and future stages are told
 * apart by fill alone and never move.
 */
function StageMark({ isCurrent, isPast, index }: { isCurrent: boolean; isPast: boolean; index: number }) {
  return (
    // Two elements on purpose: the outer one owns ARRIVAL (the stage list
    // materialising once, when the accepted replay resolves), the inner one
    // owns CURRENT (which stage the compressed replay is on). A single
    // element cannot own both, because a finished CSS entrance keeps its own
    // transform and would silently cancel the emphasis.
    <MarkIn beat={{ delay: index * 55, duration: 260 }} aria-hidden="true" className="flex shrink-0">
      <span
        className={cn(
          "size-1.5 shrink-0 transition-[background-color,transform] duration-[var(--motion-state)] ease-[var(--ease-settle)]",
          isCurrent
            ? "scale-150 bg-semantic-observation"
            : isPast
              ? "bg-text-muted"
              : "bg-rule-emphasized",
        )}
      />
    </MarkIn>
  );
}

/** The stage's own record, handed off rather than swapped. */
function StageInspector({
  motionKey,
  reduced,
  children,
}: {
  motionKey: string;
  reduced: boolean;
  children: React.ReactNode;
}) {
  if (reduced) return <div>{children}</div>;
  return (
    <motion.div
      key={motionKey}
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={MOTION_CATEGORY.inspect}
    >
      {children}
    </motion.div>
  );
}
