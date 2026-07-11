import type { Metadata } from "next";
import { Suspense } from "react";
import { PageContainer } from "@/components/shell/page-container";
import { PageHeader } from "@/components/shell/page-header";
import { LiveIncidentsSection } from "@/components/theater/incidents-list";
import { IncidentsCorpusShell } from "@/components/incidents/incidents-corpus-shell";

export const metadata: Metadata = { title: "Incidents" };

export default function IncidentsPage() {
  return (
    <PageContainer size="wide">
      <PageHeader
        eyebrow="Investigation gallery"
        title="Incidents"
        description="Five real chaos incidents, investigated end to end and available for immediate replay, plus any live investigations ARGUS is currently tracking."
      />
      <div className="flex flex-col gap-12 pb-20">
        <LiveIncidentsSection />
        {/* IncidentsCorpusShell reads ?view= via useSearchParams. Next.js
            requires a Suspense boundary around any such client component so
            the page can still be statically prerendered. */}
        <Suspense fallback={null}>
          <IncidentsCorpusShell />
        </Suspense>
      </div>
    </PageContainer>
  );
}
