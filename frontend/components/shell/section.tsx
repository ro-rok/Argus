import type { ReactNode } from "react";
import { Headline, Body } from "@/components/primitives/typography";
import { cn } from "@/lib/utils";

type SectionProps = {
  heading?: string;
  description?: string;
  children: ReactNode;
  className?: string;
};

/** A single editorial focal point (Visual Law 1: "one focal point per
 * section"). Generous vertical rhythm by default. */
export function Section({ heading, description, children, className }: SectionProps) {
  return (
    <section className={cn("argus-section flex flex-col gap-6 border-t border-rule-quiet py-12 sm:py-16", className)}>
      {heading ? (
        <div className="flex flex-col gap-3">
          <Headline>{heading}</Headline>
          {description ? <Body className="max-w-2xl">{description}</Body> : null}
        </div>
      ) : null}
      {children}
    </section>
  );
}
