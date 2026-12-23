import type { Metadata } from "next";
import { Suspense } from "react";
import { PageContainer } from "@/components/shell/page-container";
import { ApprovalsView } from "@/components/workspace/approvals-view";
import { InvestigationResultsSkeleton } from "@/components/workspace/investigation-results";
import { WorkspaceHeader } from "@/components/workspace/workspace-subnav";

export const metadata: Metadata = { title: "Approvals" };

export default function ApprovalsPage() {
  return (
    <PageContainer size="wide">
      <WorkspaceHeader
        title="Approvals"
        description="Live investigations paused at the human approval gate. Review the hypothesis, the evidence, and the proposed action, then record a decision."
      />
      <div className="pt-6 pb-20">
        {/* The selected item lives in ?incident=, read via useSearchParams. */}
        <Suspense fallback={<InvestigationResultsSkeleton rows={3} />}>
          <ApprovalsView />
        </Suspense>
      </div>
    </PageContainer>
  );
}
