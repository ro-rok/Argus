import type { Metadata } from "next";
import Link from "next/link";
import { PageContainer } from "@/components/shell/page-container";
import { PageTitle } from "@/components/primitives/typography";
import { ExperimentLibrary } from "@/components/experiments/experiment-library";

export const metadata: Metadata = { title: "Experiments" };

export default function ExperimentsPage() {
  return (
    <PageContainer size="wide">
      <div className="flex flex-col gap-8 py-10 sm:py-14">
        <header className="flex flex-col gap-2">
          <PageTitle>Experiments</PageTitle>
          <p className="max-w-[70ch] text-sm text-text-secondary">
            Faults injected into a four-service testbed and simulated ones, each stored with its telemetry and the
            investigations run on it. Exploring them calls no backend and no model. To generate your own, open the{" "}
            <Link href="/chaos" className="text-text-primary underline underline-offset-2">Chaos Lab</Link>.
          </p>
        </header>
        <ExperimentLibrary />
      </div>
    </PageContainer>
  );
}
