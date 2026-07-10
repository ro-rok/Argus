import { notFound } from "next/navigation";
import type { Metadata } from "next";
import { PageContainer } from "@/components/shell/page-container";
import { PageHeader } from "@/components/shell/page-header";
import { FoundationShowcase } from "@/components/foundation/foundation-showcase";

export const metadata: Metadata = { title: "Foundation" };

/**
 * Internal component gallery (Phase L). Exposure strategy (deliberately
 * chosen, not accidental): DEVELOPMENT-ONLY rendering -- the production
 * build (`NODE_ENV === "production"`, which is what `next build`/`next
 * start` and every Vercel deployment set) returns a real 404 via
 * `notFound()`, rather than merely omitting this route from the nav. Not
 * linked in navigation is NOT treated as equivalent to development-only
 * here -- this route is unreachable in production regardless of whether
 * someone guesses the URL. See tests/foundation-page.test.tsx for the
 * build-verified assertion of this behavior.
 */
export default function FoundationPage() {
  if (process.env.NODE_ENV === "production") {
    notFound();
  }

  return (
    <PageContainer size="wide">
      <PageHeader
        eyebrow="Internal · development only"
        title="Foundation"
        description="A live gallery of every design-system primitive, for validating consistency before feature pages are built. Not part of the public product."
      />
      <FoundationShowcase />
    </PageContainer>
  );
}
