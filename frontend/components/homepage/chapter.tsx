"use client";

import type { ReactNode } from "react";
import { useScrollReveal } from "@/lib/hooks/use-scroll-reveal";
import { CHAPTER } from "@/lib/motion/homepage-choreography";
import { DrawRule, Fade, LiftStatement, Rise } from "@/components/motion/reveal";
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
 *
 * Phase 8 replaced the chapter's single opacity-and-translate block with a
 * real sequence, and extended it past the header. Before, only the heading
 * group moved and the chapter's actual content -- the evidence, the ledger,
 * the records -- was simply already there, which is what made the page read
 * as eight stacked screenshots. Now the chapter's rule draws, its number and
 * question arrive, its statement lifts word group by word group, and its
 * lead and body follow in reading order. The whole sequence is about half
 * the hero's span: the hero is the one place allowed to be cinematic, and a
 * chapter the reader chose to scroll to should feel like it was already
 * there and is settling, never like a slide arriving.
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
  const revealRef = useScrollReveal<HTMLElement>();

  return (
    <section
      ref={revealRef}
      id={chapter.id}
      aria-labelledby={`${chapter.id}-heading`}
      data-argus-reveal="shown"
      className={cn("argus-chapter scroll-mt-20 border-t border-rule-quiet py-16 sm:py-20 lg:py-28", className)}
    >
      <p className="flex items-baseline gap-3 font-mono text-annotation uppercase tracking-[0.18em] text-text-muted">
        <Fade beat={CHAPTER.number} as="span" className="tabular-nums text-text-secondary">
          {chapter.number}
        </Fade>
        <DrawRule beat={CHAPTER.rule} className="h-px w-8 shrink-0 bg-rule-emphasized" />
        <Fade beat={CHAPTER.number} as="span">
          {chapter.title}
        </Fade>
      </p>

      <Fade beat={CHAPTER.question} as="p" className="mt-8 font-mono text-meta text-text-muted">
        {chapter.question}
      </Fade>

      <h2
        id={`${chapter.id}-heading`}
        className="mt-3 max-w-[20ch] text-headline font-medium tracking-tight text-text-primary text-balance"
      >
        <LiftStatement
          text={chapter.statement}
          beat={CHAPTER.statement}
          stagger={CHAPTER.statementStagger.delay}
        />
      </h2>

      <Rise
        beat={CHAPTER.lead}
        className="mt-6 max-w-[54ch] text-lg leading-relaxed text-text-secondary sm:text-xl"
      >
        {lead}
      </Rise>

      {showCompactField ? (
        <Rise beat={CHAPTER.body} className="mt-10 lg:hidden">
          <InvestigationField
            className="aspect-[3/2] w-full"
            chapterIndex={index}
            compact
            idPrefix={`field-${chapter.id}`}
          />
        </Rise>
      ) : null}

      {children ? (
        <Rise beat={CHAPTER.body} className="mt-10 sm:mt-12">
          {children}
        </Rise>
      ) : null}

      <Fade
        beat={CHAPTER.source}
        as="p"
        className="mt-10 border-t border-rule-quiet pt-4 font-mono text-annotation text-text-muted"
      >
        <span className="text-text-secondary">source</span> &middot; {chapter.source}
      </Fade>
    </section>
  );
}
