"use client";

import type { ReactNode } from "react";
import { motion } from "motion/react";
import { useReducedMotionSafe } from "@/lib/hooks/use-reduced-motion-safe";
import { motionDuration, motionEasing } from "@/lib/motion/tokens";
import { InvestigationField } from "@/components/homepage/investigation-field";
import type { HomepageChapter } from "@/lib/homepage/chapters";
import { cn } from "@/lib/utils";

/**
 * Phase 4: one chapter of the homepage narrative.
 *
 * The shell is deliberately the same everywhere -- number, title, question,
 * provenance rule -- so the reader learns the page's grammar once and then
 * only has to read the content. The chapter is a real `<section>` with a
 * real `<h2>` and a real anchor id; the rail navigates to it, and nothing
 * about it depends on having been scrolled past.
 *
 * Below `lg` the persistent field is not on screen, so each chapter carries
 * its own compact in-flow mark of the field at that chapter's state. That is
 * an intentional narrow-viewport composition, not a shrunken desktop one:
 * the reader gets one legible diagram per chapter instead of a miniature
 * sticky stage competing with the copy.
 */
export function Chapter({
  chapter,
  index,
  children,
  lead,
  className,
  showCompactField = true,
}: {
  chapter: HomepageChapter;
  index: number;
  children?: ReactNode;
  /** The chapter's editorial statement. Rendered large, above the content. */
  lead: ReactNode;
  className?: string;
  showCompactField?: boolean;
}) {
  return (
    <section
      id={chapter.id}
      aria-labelledby={`${chapter.id}-heading`}
      className={cn("argus-chapter scroll-mt-20 border-t border-rule-quiet py-16 sm:py-20 lg:py-28", className)}
    >
      <ChapterReveal>
        <p className="flex items-baseline gap-3 font-mono text-annotation uppercase tracking-[0.18em] text-text-muted">
          <span className="tabular-nums text-text-secondary">{chapter.number}</span>
          <span aria-hidden="true" className="h-px w-8 bg-rule-emphasized" />
          <span>{chapter.title}</span>
        </p>

        <p className="mt-8 font-mono text-meta text-text-muted">{chapter.question}</p>

        <h2
          id={`${chapter.id}-heading`}
          className="mt-3 max-w-[20ch] text-headline font-medium tracking-tight text-text-primary text-balance"
        >
          {chapter.statement}
        </h2>

        <div className="mt-6 max-w-[54ch] text-lg leading-relaxed text-text-secondary sm:text-xl">{lead}</div>
      </ChapterReveal>

      {showCompactField ? (
        <div className="mt-10 lg:hidden">
          <InvestigationField
            className="aspect-[3/2] w-full"
            chapterIndex={index}
            compact
            idPrefix={`field-${chapter.id}`}
          />
        </div>
      ) : null}

      {children ? <div className="mt-10 sm:mt-12">{children}</div> : null}

      <p className="mt-10 border-t border-rule-quiet pt-4 font-mono text-annotation text-text-muted">
        <span className="text-text-secondary">source</span> · {chapter.source}
      </p>
    </section>
  );
}

/**
 * The one narrative reveal used on this page: a short rise-and-settle when a
 * chapter's opening block first enters the viewport, once, using the Phase 1
 * narrative duration and editorial easing.
 *
 * Under reduced motion it renders its final state on the first paint --
 * nothing is deferred behind an animation, so no information is ever gated
 * on movement.
 */
export function ChapterReveal({ children, className }: { children: ReactNode; className?: string }) {
  const shouldReduceMotion = useReducedMotionSafe();

  if (shouldReduceMotion) {
    return <div className={className}>{children}</div>;
  }

  return (
    <motion.div
      className={className}
      initial={{ opacity: 0, y: 18 }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true, amount: 0.3, margin: "0px 0px -12% 0px" }}
      transition={{ duration: motionDuration.narrative, ease: motionEasing.editorial }}
    >
      {children}
    </motion.div>
  );
}
