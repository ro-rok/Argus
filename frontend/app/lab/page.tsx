import type { Metadata } from "next";
import { Suspense } from "react";
import { PageContainer } from "@/components/shell/page-container";
import { LabEntry } from "@/components/lab/lab-entry";

export const metadata: Metadata = { title: "Lab" };

export default function LabPage() {
  return (
    <PageContainer size="wide">
      {/* LabEntry reads ?tab= via useSearchParams -- Next.js requires a
          Suspense boundary around any such client component so the page can
          still be statically prerendered (unlike /incidents/[incidentId],
          which is dynamic by virtue of its route segment and never hits
          this static-prerender path). */}
      <Suspense fallback={null}>
        <LabEntry />
      </Suspense>
    </PageContainer>
  );
}
