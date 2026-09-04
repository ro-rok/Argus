import { Fragment, type CSSProperties, type ElementType, type ReactNode } from "react";
import { beatStyle, CHAPTER_STATEMENT_MAX_STAGGER_MS, type Beat } from "@/lib/motion/homepage-choreography";
import { cn } from "@/lib/utils";

/**
 * Phase 8: the entrance vocabulary, as five presentational components.
 *
 * These are server components on purpose. They emit a class name and two
 * custom properties and nothing else; the browser owns the timeline, so the
 * hero's opening does not wait on hydration and does not cost a single React
 * render. `useScrollReveal` on an ancestor is what decides WHEN a sequence
 * runs; these decide what each element does when it does.
 *
 * The presets are deliberately few. Six ways for something to arrive is a
 * grammar; twenty is noise, and noise is what makes a product feel like an
 * animation demo rather than an instrument.
 */

type RevealProps = {
  beat: Beat;
  children: ReactNode;
  className?: string;
  as?: ElementType;
  ease?: string;
  style?: CSSProperties;
};

function revealStyle(beat: Beat, ease?: string, style?: CSSProperties): CSSProperties {
  return { ...(beatStyle(beat, ease) as CSSProperties), ...style };
}

/** Arrives from slightly below, at full weight once it lands. The default
 * for a block of content that belongs to the composition. */
export function Rise({ beat, children, className, as: Component = "div", ease, style }: RevealProps) {
  return (
    <Component className={cn("argus-rise", className)} style={revealStyle(beat, ease, style)}>
      {children}
    </Component>
  );
}

/** Arrives in place. For anything whose position is already meaningful, or
 * where a translate would fight the surrounding structure. */
export function Fade({ beat, children, className, as: Component = "div", ease, style }: RevealProps) {
  return (
    <Component className={cn("argus-fade", className)} style={revealStyle(beat, ease, style)}>
      {children}
    </Component>
  );
}

/** A hairline drawing along its length, from the structural corner it
 * belongs to. Rules draw before the content they frame arrives, which is
 * what makes the composition read as measured rather than assembled. */
export function DrawRule({
  beat,
  axis = "x",
  className,
  ease,
  style,
}: {
  beat: Beat;
  axis?: "x" | "y";
  className?: string;
  ease?: string;
  style?: CSSProperties;
}) {
  return (
    <span
      aria-hidden="true"
      className={cn(axis === "x" ? "argus-rule-x" : "argus-rule-y", className)}
      style={revealStyle(beat, ease, style)}
    />
  );
}

/**
 * A line of type rising out of its own clipping box.
 *
 * The text is a real, uninterrupted text node inside a span: it is never
 * split into per character elements, so the accessible name, text selection,
 * search, translation and copy and paste all behave exactly as they would
 * without the effect. Only the wrapper moves.
 */
export function LiftLine({
  beat,
  children,
  className,
  maskClassName,
  ease,
}: {
  beat: Beat;
  children: ReactNode;
  className?: string;
  maskClassName?: string;
  ease?: string;
}) {
  return (
    <span className={cn("argus-mask", maskClassName)}>
      <span className={cn("argus-lift block", className)} style={revealStyle(beat, ease)}>
        {children}
      </span>
    </span>
  );
}

/**
 * A statement revealed word group by word group.
 *
 * `text` is split on spaces and rejoined with real space text nodes between
 * the masks, so the element's accessible name and its `textContent` are
 * character for character what they were before the effect existed. Every
 * heading contract on this page is asserted through the accessible name, and
 * this is the reason those assertions keep passing.
 *
 * The per group stagger is capped, so a long statement never costs the
 * reader meaningfully more time than a short one.
 */
export function LiftStatement({
  text,
  beat,
  stagger,
  className,
  maskClassName,
}: {
  text: string;
  beat: Beat;
  stagger: number;
  className?: string;
  maskClassName?: string;
}) {
  const words = text.split(" ").filter(Boolean);
  const effectiveStagger =
    words.length > 1
      ? Math.min(stagger, CHAPTER_STATEMENT_MAX_STAGGER_MS / (words.length - 1))
      : 0;

  return (
    <span className={className}>
      {words.map((word, index) => (
        // The separating space is a DIRECT sibling of the masks, never
        // nested inside a per word wrapper. Accessible name computation
        // trims the text it accumulates at every level of recursion, so a
        // space tucked inside a wrapper is discarded and the heading's name
        // silently becomes one run on word. Every heading contract on this
        // page is asserted through the accessible name, so this is load
        // bearing, not stylistic.
        <Fragment key={`${word}-${index}`}>
          {index > 0 ? " " : null}
          <LiftLine
            beat={{ delay: beat.delay + Math.round(index * effectiveStagger), duration: beat.duration }}
            maskClassName={maskClassName}
          >
            {word}
          </LiftLine>
        </Fragment>
      ))}
    </span>
  );
}

/** A small mark materialising: a status dot, a stage marker, an observation
 * glyph. Scale is small and bounded, never a bounce. */
export function MarkIn({ beat, children, className, as: Component = "span", ease, style }: RevealProps) {
  return (
    <Component className={cn("argus-mark", className)} style={revealStyle(beat, ease, style)}>
      {children}
    </Component>
  );
}
