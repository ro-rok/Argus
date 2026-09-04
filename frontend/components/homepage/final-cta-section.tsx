import Link from "next/link";
import { ArrowRight } from "lucide-react";
import { Body } from "@/components/primitives/typography";
import { Button } from "@/components/ui/button";
import { BackendHealthBadge } from "@/components/shell/backend-health-badge";

/**
 * The narrative's last position, not a marketing coda. Both destinations are
 * real: `/incidents/REAL-INC-003` is the accepted replay the whole page has
 * been reading from, and `/investigate` runs against the connected backend.
 *
 * The zero-backend replay route always remains functional even if the
 * backend is unavailable, asleep or unconfigured -- `/investigate` honestly
 * shows its own unavailable state if needed, but this section never disables
 * navigation to it.
 */
export function FinalCtaSection() {
  return (
    <section aria-labelledby="final-cta-heading" className="border-t border-rule-emphasized py-20 sm:py-24">
      <div className="lg:grid lg:grid-cols-[minmax(0,1fr)_minmax(0,24rem)] lg:gap-x-16">
        <div className="min-w-0">
          <p className="font-mono text-annotation uppercase tracking-[0.18em] text-text-muted">
            Inspect it yourself
          </p>
          <h2
            id="final-cta-heading"
            className="mt-6 max-w-[16ch] text-headline font-medium tracking-tight text-text-primary text-balance"
          >
            Every claim on this page is one click from its evidence.
          </h2>
        </div>

        <div className="mt-10 flex flex-col items-start gap-5 lg:mt-0">
          <Body className="max-w-[42ch] text-base">
            Replay the investigation this narrative was built from, or start a new one against the connected
            backend.
          </Body>
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
            <Button size="lg" nativeButton={false} render={<Link href="/incidents/REAL-INC-003" />}>
              Replay REAL-INC-003
              <ArrowRight className="argus-cta-arrow size-4" />
            </Button>
            <Button size="lg" variant="outline" nativeButton={false} render={<Link href="/investigate" />}>
              Start Investigation
            </Button>
          </div>
          <BackendHealthBadge />
        </div>
      </div>
    </section>
  );
}
