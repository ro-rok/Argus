import type { Metadata } from "next";
import { PageContainer } from "@/components/shell/page-container";
import { IncidentDetailRouter } from "@/components/theater/incident-detail-router";

export const metadata: Metadata = { title: "Investigation detail" };

export default async function IncidentDetailPage({ params }: { params: Promise<{ incidentId: string }> }) {
  const { incidentId } = await params;
  return (
    <PageContainer size="wide">
      <div className="py-10 sm:py-14">
        <IncidentDetailRouter incidentId={incidentId} />
      </div>
    </PageContainer>
  );
}
