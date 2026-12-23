import type { Metadata } from "next";
import { Suspense } from "react";
import { PageContainer } from "@/components/shell/page-container";
import { CompareView } from "@/components/workspace/compare-view";
import { InvestigationResultsSkeleton } from "@/components/workspace/investigation-results";
import { WorkspaceHeader } from "@/components/workspace/workspace-subnav";

export const metadata: Metadata = { title: "Compare" };

export default function ComparePage() {
  return (
    <PageContainer size="wide">
      <WorkspaceHeader
        title="Compare investigations"
        description="Two accepted investigations side by side: what ARGUS claimed, how each claim was evaluated, and how well it was grounded."
      />
      <div className="pt-6 pb-20">
        {/* The compared pair lives in ?a=&b=, read via useSearchParams. */}
        <Suspense fallback={<InvestigationResultsSkeleton rows={6} />}>
          <CompareView />
        </Suspense>
      </div>
    </PageContainer>
  );
}
