import type { Metadata } from "next";
import { PageContainer } from "@/components/shell/page-container";
import { LiveInvestigationTheater } from "@/components/theater/live-investigation-theater";

export const metadata: Metadata = { title: "Investigation" };

export default async function LiveInvestigationPage({ params }: { params: Promise<{ incidentId: string }> }) {
  const { incidentId } = await params;
  return (
    <PageContainer size="wide">
      <div className="py-10 sm:py-14">
        <LiveInvestigationTheater key={incidentId} incidentId={incidentId} />
      </div>
    </PageContainer>
  );
}
