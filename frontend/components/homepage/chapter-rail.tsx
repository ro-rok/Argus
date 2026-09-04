"use client";

import type { CSSProperties } from "react";
import { motion, useMotionValue, useTransform, type MotionValue } from "motion/react";
import { MOTION_CATEGORY } from "@/lib/motion/tokens";
import { HOMEPAGE_CHAPTERS, CHAPTER_COUNT } from "@/lib/homepage/chapters";
import { cn } from "@/lib/utils";

/**
 * Phase 4: the chapter rail.
 *
 * It is real navigation, never a scroll ornament: an ordered list of in-page
 * anchors, reachable by keyboard, with `aria-current="step"` on the chapter
 * the reader is actually in. The progress line behind it is the only
 * decorative part, and it carries no information the numbered list does not
 * already carry.
 *
 * It occupies its own grid column rather than floating over the composition,
 * so it can never overlap the editorial type at any width. Below `xl` the
 * column collapses and the rail is not rendered at all -- each chapter
 * prints its own number and title in its header, and the page ends with a
 * full chapter index, so orientation never depends on a rail that is not
 * there.
 */
export function ChapterRail({
  activeIndex,
  progress,
}: {
  activeIndex: number;
  progress?: MotionValue<number>;
}) {
  return (
    <nav aria-label="Investigation chapters" className="hidden xl:block">
      <div className="sticky top-28">
        <div className="relative pl-4">
          <span aria-hidden="true" className="absolute left-0 top-1 h-[calc(100%-0.5rem)] w-px bg-rule-quiet" />
          <RailProgress progress={progress} activeIndex={activeIndex} />

          <ol className="flex flex-col gap-3.5">
            {HOMEPAGE_CHAPTERS.map((chapter, index) => {
              const isActive = index === activeIndex;
              return (
                <li key={chapter.id} className="relative">
                  {/* The reader's position on the rail, as one mark that
                      travels rather than eight that switch on and off. It
                      carries nothing the `aria-current` list item does not
                      already carry; it only makes the move legible. */}
                  {isActive && progress ? (
                    <motion.span
                      layoutId="argus-chapter-rail-marker"
                      aria-hidden="true"
                      className="absolute left-[-1.05rem] top-[0.35rem] h-3 w-0.5 rounded-full bg-text-primary"
                      transition={MOTION_CATEGORY.selection}
                    />
                  ) : null}
                  {isActive && !progress ? (
                    <span
                      aria-hidden="true"
                      className="absolute left-[-1.05rem] top-[0.35rem] h-3 w-0.5 rounded-full bg-text-primary"
                    />
                  ) : null}
                  <a
                    href={`#${chapter.id}`}
                    aria-current={isActive ? "step" : undefined}
                    className={cn(
                      "group flex flex-col gap-0.5 rounded-sm py-0.5 transition-colors duration-[var(--motion-control)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring",
                      isActive ? "text-text-primary" : "text-text-muted hover:text-text-secondary",
                    )}
                  >
                    <span className="font-mono text-annotation tabular-nums">{chapter.number}</span>
                    <span
                      className={cn(
                        "font-mono text-annotation uppercase leading-tight tracking-[0.1em] transition-opacity duration-[var(--motion-control)]",
                        isActive
                          ? "opacity-100"
                          : "opacity-40 group-hover:opacity-100 group-focus-visible:opacity-100",
                      )}
                    >
                      {chapter.title}
                    </span>
                    <span className="sr-only">. {chapter.purpose}</span>
                  </a>
                </li>
              );
            })}
          </ol>
        </div>
      </div>
    </nav>
  );
}

/** The fill line. Under reduced motion no `progress` arrives, so it renders
 * at the reached step rather than interpolating between them. */
function RailProgress({ progress, activeIndex }: { progress?: MotionValue<number>; activeIndex: number }) {
  const parked = useMotionValue(0);
  const scaleY = useTransform(progress ?? parked, [0, CHAPTER_COUNT - 1], [0, 1], { clamp: true });

  if (!progress) {
    return (
      <span
        aria-hidden="true"
        className="absolute left-0 top-1 h-[calc(100%-0.5rem)] w-px origin-top bg-text-secondary"
        style={{ transform: `scaleY(${activeIndex / (CHAPTER_COUNT - 1)})` } as CSSProperties}
      />
    );
  }

  return (
    <motion.span
      aria-hidden="true"
      className="absolute left-0 top-1 h-[calc(100%-0.5rem)] w-px origin-top bg-text-secondary"
      style={{ scaleY }}
    />
  );
}
