import Link from "next/link";
import { Headline, Body } from "@/components/primitives/typography";
import { Button } from "@/components/ui/button";
import { BackendHealthBadge } from "@/components/shell/backend-health-badge";

/** The zero-backend replay CTA always remains functional even if the
 * backend is unavailable/asleep/unconfigured -- `/investigate` honestly
 * shows its own unavailable state if needed, but this section never
 * disables navigation to it. */
export function FinalCtaSection() {
  return (
    <div className="flex flex-col items-start gap-6 text-left">
      <Headline className="max-w-2xl">Watch ARGUS investigate a real failure.</Headline>
      <Body className="max-w-xl">
        Or start a live investigation against the connected backend.
      </Body>
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
        <Button size="lg" nativeButton={false} render={<Link href="/incidents/REAL-INC-003" />}>
          Watch REAL-INC-003
        </Button>
        <Button size="lg" variant="outline" nativeButton={false} render={<Link href="/investigate" />}>
          Start Investigation
        </Button>
      </div>
      <BackendHealthBadge />
    </div>
  );
}
