import type { Metadata } from "next";
import { PageContainer } from "@/components/shell/page-container";
import { PageHeader } from "@/components/shell/page-header";
import { EmptyState } from "@/components/primitives/states";
import { Layers } from "lucide-react";

export const metadata: Metadata = { title: "Incidents" };

const FUTURE_FACETS = [
  { label: "Accepted incidents", detail: "Real investigations, run against real infrastructure faults." },
  { label: "Engineering evolution", detail: "How the same fault class was diagnosed differently across model/contract iterations." },
  { label: "Fault-class breadth", detail: "Dependency failures, resource exhaustion, and cache-layer faults." },
  { label: "Zero-dependency replay", detail: "Every investigation replays instantly, with no backend required." },
];

export default function IncidentsPage() {
  return (
    <PageContainer size="wide">
      <PageHeader
        eyebrow="Investigation gallery"
        title="Incidents"
        description="Accepted investigations, engineering evolution, fault-class breadth, and zero-dependency replay."
      />
      <div className="grid grid-cols-1 gap-3 pb-10 sm:grid-cols-2 lg:grid-cols-4">
        {FUTURE_FACETS.map((facet) => (
          <div key={facet.label} className="rounded-lg border border-border-subtle bg-surface p-4">
            <p className="font-mono text-meta uppercase tracking-wider text-text-muted">{facet.label}</p>
            <p className="mt-2 text-sm text-text-secondary">{facet.detail}</p>
          </div>
        ))}
      </div>
      <div className="pb-20">
        <EmptyState
          icon={<Layers className="size-6" />}
          title="Incident data is not yet connected"
          description="Real accepted investigations will populate this gallery next."
        />
      </div>
    </PageContainer>
  );
}
