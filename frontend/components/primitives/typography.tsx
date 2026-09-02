import type { ElementType, ReactNode } from "react";
import { cn } from "@/lib/utils";

/**
 * Typography system (Phase D). Two families: an editorial sans (Geist, via
 * `--font-sans`) for hierarchy/narrative, and a technical mono (Geist Mono,
 * via `--font-mono`) for precise metadata. The contrast between large
 * editorial type and small precise mono metadata is a deliberate part of
 * the product identity (Visual Law 1 vs Visual Law 2) -- always reach for
 * these primitives instead of ad-hoc `text-*` utility combinations so that
 * contrast stays consistent everywhere.
 */

type TypographyProps = {
  as?: ElementType;
  children: ReactNode;
  className?: string;
};

/** Display hero -- editorial pages only (homepage, engineering, major
 * case-study intros). Example: "A valid citation / is not proof." */
export function Display({ as: Component = "h1", children, className }: TypographyProps) {
  return (
    <Component
      className={cn(
        "text-display font-sans font-medium tracking-tight text-text-primary text-balance",
        className,
      )}
    >
      {children}
    </Component>
  );
}

/** Section headline -- large editorial section intros. */
export function Headline({ as: Component = "h2", children, className }: TypographyProps) {
  return (
    <Component
      className={cn(
        "text-headline font-sans font-medium tracking-tight text-text-primary text-balance",
        className,
      )}
    >
      {children}
    </Component>
  );
}

/** Page title -- every route's primary heading. */
export function PageTitle({ as: Component = "h1", children, className }: TypographyProps) {
  return (
    <Component className={cn("text-page-title font-sans font-medium tracking-[-0.025em] text-text-primary text-balance", className)}>
      {children}
    </Component>
  );
}

/** Card / panel title -- instrument surfaces. */
export function CardTitle({ as: Component = "h3", children, className }: TypographyProps) {
  return (
    <Component className={cn("text-card-title font-sans font-medium text-text-primary", className)}>
      {children}
    </Component>
  );
}

/** Mid-level structural heading for a field, rail, or inspector. */
export function SectionTitle({ as: Component = "h2", children, className }: TypographyProps) {
  return (
    <Component className={cn("text-section-title font-sans font-medium tracking-[-0.015em] text-text-primary", className)}>
      {children}
    </Component>
  );
}

/** Body copy. */
export function Body({ as: Component = "p", children, className }: TypographyProps) {
  return (
    <Component className={cn("text-base leading-relaxed text-text-secondary", className)}>
      {children}
    </Component>
  );
}

/** Small supporting copy. */
export function Caption({ as: Component = "p", children, className }: TypographyProps) {
  return (
    <Component className={cn("text-sm leading-normal text-text-muted", className)}>{children}</Component>
  );
}

/** Compact operational body copy for dense record surfaces. */
export function CompactBody({ as: Component = "p", children, className }: TypographyProps) {
  return (
    <Component className={cn("text-sm leading-[1.55] text-text-secondary", className)}>{children}</Component>
  );
}

/** Technical metadata line, e.g. "REAL-INC-005 · FAILURE ANALYSIS". Mono,
 * uppercase, wide tracking -- the visual signature of Visual Law 2. */
export function MetaLabel({ as: Component = "p", children, className }: TypographyProps) {
  return (
    <Component
      className={cn(
        "text-meta font-mono font-medium uppercase tracking-[0.12em] text-text-secondary",
        className,
      )}
    >
      {children}
    </Component>
  );
}

/** A single evidence ID / contract version / other exact identifier. Mono,
 * never uppercased (identifiers are case-sensitive), muted by default. */
export function IdentifierLabel({ as: Component = "span", children, className }: TypographyProps) {
  return (
    <Component className={cn("font-mono text-xs text-text-muted", className)}>{children}</Component>
  );
}

/** Quiet, technical cartographic annotation. This is deliberately legible
 * at 11px rather than drifting into tiny low-contrast metadata. */
export function Annotation({ as: Component = "span", children, className }: TypographyProps) {
  return (
    <Component className={cn("text-annotation font-mono text-text-muted", className)}>{children}</Component>
  );
}
