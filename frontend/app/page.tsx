import Link from "next/link";
import { ArrowRight } from "lucide-react";
import { PageContainer } from "@/components/shell/page-container";
import { Section } from "@/components/shell/section";
import { Display, Body, MetaLabel } from "@/components/primitives/typography";
import { Button } from "@/components/ui/button";
import { BackendHealthBadge } from "@/components/shell/backend-health-badge";

/**
 * Homepage foundation (Phase N). Establishes the final hero structure,
 * typography, and CTA hierarchy -- the full M10.3 homepage (a real
 * REAL-INC-003 micro-investigation preview, headline metrics, etc.) is
 * explicitly out of scope here. The reserved panel below uses an honest,
 * abstract placeholder, never fabricated data.
 */
export default function HomePage() {
  return (
    <PageContainer size="prose">
      <Section className="items-start text-left">
        <MetaLabel>AI incident investigation, made inspectable</MetaLabel>
        <Display className="max-w-3xl">
          A valid citation
          <br />
          is not proof.
        </Display>
        <Body className="max-w-xl text-base">
          ARGUS investigates operational incidents the way a careful engineer would: gathering
          evidence, forming a hypothesis, checking whether the evidence actually supports it, and
          refusing to act when it doesn&rsquo;t. Every node is inspectable. Every claim is
          traceable. Every failure is honest.
        </Body>
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
          <Button size="lg" nativeButton={false} render={<Link href="/investigate" />}>
            Start Investigation
            <ArrowRight className="size-4" />
          </Button>
          <Button size="lg" variant="outline" nativeButton={false} render={<Link href="/incidents" />}>
            Explore Incidents
          </Button>
        </div>
        <BackendHealthBadge className="mt-2" />
      </Section>

      <Section
        heading="See ARGUS investigate"
        description="A live walkthrough of a real ARGUS investigation, from alert to verified recovery, is arriving here."
      >
        <div className="flex min-h-64 flex-col items-center justify-center gap-3 rounded-xl border border-dashed border-border-subtle bg-bg-elevated px-6 py-16 text-center">
          <div className="grid grid-cols-6 gap-2 opacity-40" aria-hidden="true">
            {Array.from({ length: 18 }).map((_, index) => (
              <span key={index} className="size-1.5 rounded-full bg-text-muted" />
            ))}
          </div>
          <p className="text-sm font-medium text-text-secondary">Investigation preview</p>
          <p className="max-w-sm text-sm text-text-muted">
            A real, replayed ARGUS investigation will appear in this space once the presentation
            layer is built.
          </p>
        </div>
      </Section>
    </PageContainer>
  );
}
