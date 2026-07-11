"use client";

import { useSearchParams } from "next/navigation";
import { PageHeader } from "@/components/shell/page-header";
import { LabOverview } from "./lab-overview";
import { LabShell } from "./lab-shell";

/**
 * M10.5.1: `/lab` with no `tab` query param at all shows the editorial
 * overview; any `tab` value that IS present -- valid or invalid -- enters
 * the existing five-tab technical shell, which already fails gracefully to
 * Grounding for an invalid value (`lib/hooks/use-lab-tab.ts`, unchanged).
 * This keeps "absent" and "invalid" as two distinct, separately-tested
 * cases rather than collapsing them into one fallback rule, and needs no
 * second router or second tab-fallback mechanism.
 */
export function LabEntry() {
  const searchParams = useSearchParams();
  const hasTabParam = searchParams.get("tab") !== null;

  if (!hasTabParam) {
    return <LabOverview />;
  }

  return (
    <>
      <PageHeader
        eyebrow="ARGUS Lab"
        title="Lab"
        description="The instrumentation surface for inspecting how ARGUS actually reasons -- grounding, model behavior, retrieval quality, evaluation, and failure analysis. Every figure below is read from an accepted artifact; where data does not exist, that is shown honestly."
      />
      <LabShell />
    </>
  );
}
