import type { Metadata } from "next";
import { Suspense } from "react";
import { PageContainer } from "@/components/shell/page-container";
import { PageHeader } from "@/components/shell/page-header";
import { IncidentsCorpusOverview } from "@/components/incidents/incidents-corpus-overview";
import { IncidentsCorpusShell } from "@/components/incidents/incidents-corpus-shell";

export const metadata: Metadata = { title: "Incidents" };

export default function IncidentsPage() {
  return (
    <PageContainer size="wide">
      <PageHeader
        eyebrow="Accepted investigation corpus"
        title="Incidents"
        description="The corpus of real chaos incidents ARGUS has investigated end to end and accepted for replay. Compare what happened, which fault class it belongs to, and how well the diagnosis held up, then open any record in the same Investigation Theater a live run uses."
      />
      <div className="flex flex-col gap-12 pb-20">
        <IncidentsCorpusOverview />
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
