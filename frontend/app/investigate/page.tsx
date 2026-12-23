import type { Metadata } from "next";
import { Suspense } from "react";
import { PageContainer } from "@/components/shell/page-container";
import { PageHeader } from "@/components/shell/page-header";
import { InvestigationFinder } from "@/components/workspace/investigation-finder";
import { InvestigationResultsSkeleton } from "@/components/workspace/investigation-results";
import { NewInvestigationPanel } from "@/components/workspace/new-investigation-panel";

export const metadata: Metadata = { title: "Investigate" };

export default function InvestigatePage() {
  return (
    <PageContainer size="wide">
      <PageHeader
        eyebrow="Investigations"
        title="Investigate"
        description="Start a new investigation from a real alert, or find an existing one across live runs and the accepted replay corpus."
        className="py-8 sm:py-10"
      />
      <div className="grid grid-cols-1 gap-6 py-6 pb-20 lg:grid-cols-[minmax(0,1fr)_24rem] lg:items-start xl:grid-cols-[minmax(0,1fr)_26rem]">
        <div className="order-2 min-w-0 lg:order-none">
          {/* InvestigationFinder reads its filters from the URL via
              useSearchParams, which needs a Suspense boundary for static
              prerendering. */}
          <Suspense fallback={<InvestigationResultsSkeleton />}>
            <InvestigationFinder />
          </Suspense>
        </div>
        <div className="order-1 min-w-0 lg:sticky lg:top-20 lg:order-none">
          <NewInvestigationPanel />
        </div>
      </div>
    </PageContainer>
  );
}
