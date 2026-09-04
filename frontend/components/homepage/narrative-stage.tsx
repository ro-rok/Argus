"use client";

import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import { motion, useMotionValueEvent, useScroll, useTransform } from "motion/react";
import { useReducedMotionSafe } from "@/lib/hooks/use-reduced-motion-safe";
import { HOMEPAGE_CHAPTERS, CHAPTER_COUNT } from "@/lib/homepage/chapters";
import { fieldHandoffProgress } from "@/lib/motion/homepage-choreography";
import { InvestigationField } from "@/components/homepage/investigation-field";
import { ChapterRail } from "@/components/homepage/chapter-rail";

/**
 * Phase 4: the homepage's scroll orchestration.
 *
 * One scalar drives the whole narrative. Chapter anchors are measured from
 * the real DOM (each chapter's centre, in document order), and page scroll
 * is mapped onto a *fractional* chapter index -- 2.37 means "a third of the
 * way from chapter 03 into chapter 04". The persistent Investigation Field
 * and the chapter rail both read that one value, so they can never disagree
 * about where the reader is.
 *
 * Deliberate non-goals:
 *  - Native scrolling stays authoritative. Nothing intercepts the wheel,
 *    snaps sections, hijacks keys, or blocks browser navigation. Chapter
 *    links are ordinary in-page anchors.
 *  - Scroll never re-renders React except at chapter boundaries (eight
 *    discrete changes across the whole page), which is what keeps the rail's
 *    active state honest without paying for it on every frame.
 *  - There is no idle animation loop. The only work is a passive scroll
 *    listener plus the transforms it feeds.
 */

function clamp(value: number, min: number, max: number): number {
  return value < min ? min : value > max ? max : value;
}

/** Kage's continuous-position idea, ARGUS-side: map an absolute scroll
 * offset onto a fractional index between measured chapter anchors. */
export function fractionalChapter(scroll: number, anchors: number[]): number {
  if (anchors.length === 0) return 0;
  if (scroll <= anchors[0]) return 0;
  for (let index = 0; index < anchors.length - 1; index += 1) {
    if (scroll <= anchors[index + 1]) {
      const span = anchors[index + 1] - anchors[index];
      return span <= 0 ? index : index + (scroll - anchors[index]) / span;
    }
  }
  return anchors.length - 1;
}

export function NarrativeStage({ children }: { children: ReactNode }) {
  const containerRef = useRef<HTMLDivElement>(null);
  const anchorsRef = useRef<number[]>([]);
  const [activeIndex, setActiveIndex] = useState(0);
  const shouldReduceMotion = useReducedMotionSafe();
  const { scrollY } = useScroll();

  const measure = useCallback(() => {
    const container = containerRef.current;
    if (!container) return;
    const viewport = window.innerHeight;
    const maxScroll = Math.max(1, document.documentElement.scrollHeight - viewport);
    const next: number[] = [];

    for (const chapter of HOMEPAGE_CHAPTERS) {
      const element = container.querySelector<HTMLElement>(`#${CSS.escape(chapter.id)}`);
      if (!element) {
        next.push(next.length === 0 ? 0 : next[next.length - 1] + 1);
        continue;
      }
      const top = element.getBoundingClientRect().top + window.scrollY;
      // A chapter becomes current once its header has reached the upper
      // third of the viewport, which is where reading actually starts.
      // Anchoring on the chapter's centre instead would leave a very tall
      // chapter inactive for most of the time it is being read.
      next.push(clamp(top - viewport * 0.3, 0, maxScroll));
    }

    // Strictly increasing, so the fractional mapping can never divide by a
    // zero or negative span when two chapters measure identically (a very
    // short chapter, or a section that has not laid out yet).
    for (let index = 1; index < next.length; index += 1) {
      next[index] = Math.max(next[index], next[index - 1] + 1);
    }
    anchorsRef.current = next;
  }, []);

  useEffect(() => {
    measure();

    const container = containerRef.current;
    const observer = new ResizeObserver(() => measure());
    if (container) observer.observe(container);
    window.addEventListener("resize", measure, { passive: true });

    // Late web-font and lazy-section layout both move every anchor; one
    // deferred re-measure covers both without a polling loop.
    const settle = window.setTimeout(measure, 600);
    const onFontsReady = () => measure();
    document.fonts?.ready.then(onFontsReady).catch(() => undefined);

    return () => {
      observer.disconnect();
      window.removeEventListener("resize", measure);
      window.clearTimeout(settle);
    };
  }, [measure]);

  const progress = useTransform(scrollY, (value) => fractionalChapter(value, anchorsRef.current));

  const fieldArrival = useTransform(scrollY, (value) =>
    typeof window === "undefined" ? 0 : fieldHandoffProgress(value, window.innerHeight),
  );

  useMotionValueEvent(progress, "change", (value) => {
    const next = clamp(Math.round(value), 0, CHAPTER_COUNT - 1);
    setActiveIndex((current) => (current === next ? current : next));
  });

  return (
    <div
      ref={containerRef}
      className="relative lg:grid lg:grid-cols-[minmax(0,1fr)_minmax(0,46%)] lg:gap-x-10 xl:grid-cols-[5.75rem_minmax(0,1fr)_minmax(0,45%)] xl:gap-x-12"
    >
      {/* Column 1 (xl and up): the chapter rail, in its own track so it can
          never overlap the editorial column at any width. */}
      <ChapterRail activeIndex={activeIndex} progress={shouldReduceMotion ? undefined : progress} />

      {/* Column 2: the narrative itself -- hero, then the eight chapters. */}
      <div className="min-w-0">{children}</div>

      {/* Column 3: the persistent field. Not rendered below `lg`, where each
          chapter carries its own compact in-flow mark instead.

          The opacity here is the arriving half of the hero handoff. The hero
          renders its own copy of the field, in its own container, and the two
          were briefly on screen together at different heights, which read as
          two diagrams taking turns rather than as one instrument evolving.
          The hero's copy fades out across the same stretch of page this one
          fades in over, so the measure carries across the boundary and only
          one field is ever legible. Derived from scroll position, so it
          reconstructs identically in both directions. */}
      <div className="hidden lg:block">
        <motion.div
          className="sticky top-24 flex h-[66svh] items-center"
          style={shouldReduceMotion ? undefined : { opacity: fieldArrival }}
        >
          <InvestigationField
            className="aspect-[3/2] w-full"
            progress={shouldReduceMotion ? undefined : progress}
            complete={shouldReduceMotion}
            idPrefix="field-desktop"
          />
        </motion.div>
      </div>
    </div>
  );
}
