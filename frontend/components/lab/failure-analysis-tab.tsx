"use client";

import { useEffect, useMemo } from "react";
import { CardTitle, Display, MetaLabel, Body, Caption } from "@/components/primitives/typography";
import { UnavailableState } from "@/components/status/unavailable-state";
import { LoadingState, ErrorState } from "@/components/primitives/states";
import { EvidenceGraphView } from "@/components/theater/evidence-graph/evidence-graph-view";
import { buildEvidenceGraphFromReplay } from "@/lib/investigation/evidence-graph-projection";
import { projectShowcaseWindow } from "@/lib/investigation/showcase-reducer";
import { useShowcaseForensic, useShowcaseIncident } from "@/lib/hooks/use-showcase-incident";
import { useRealInc005Falsification } from "@/lib/hooks/use-showcase-comparisons";
import { buildFailureAnalysisView } from "@/lib/lab/failure-analysis";
import { usePresentationMode } from "@/lib/hooks/use-presentation-mode";
import { useInvestigationTheaterStore } from "@/stores/investigation-theater";
import { provenanceLabel } from "./source-authority";
import { EngineeringTakeaway } from "./engineering-takeaway";

/** M10.5 Phase F: Failure Analysis tab -- "when plausible context becomes
 * the wrong answer." REAL-INC-005's forensic chain, every step provenance-
 * labeled, ending in the reused claim/evidence graph rather than a rebuilt
 * one. No hidden chain-of-thought is ever exposed -- only real evidence,
 * agent outputs, and evaluator results. */
export function FailureAnalysisTab() {
  const forensicQuery = useShowcaseForensic("REAL-INC-005");
  const { replayQuery, evidenceQuery } = useShowcaseIncident("REAL-INC-005");
  const falsificationQuery = useRealInc005Falsification();
  const { isEngineering } = usePresentationMode();

  const setActiveIncident = useInvestigationTheaterStore((state) => state.setActiveIncident);
  const selectClaim = useInvestigationTheaterStore((state) => state.selectClaim);
  useEffect(() => {
    setActiveIncident("REAL-INC-005");
    selectClaim("failure_mechanism");
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const chainView = useMemo(() => {
    if (!forensicQuery.data || !evidenceQuery.data) return null;
    return buildFailureAnalysisView(forensicQuery.data, evidenceQuery.data);
  }, [forensicQuery.data, evidenceQuery.data]);

  const evidenceGraph = useMemo(() => {
    if (!replayQuery.data || !evidenceQuery.data) return null;
    return buildEvidenceGraphFromReplay(replayQuery.data, evidenceQuery.data, falsificationQuery.data ?? null);
  }, [replayQuery.data, evidenceQuery.data, falsificationQuery.data]);

  const projection = useMemo(() => {
    if (!replayQuery.data) return null;
    return projectShowcaseWindow(replayQuery.data, null, { evidenceAppendix: evidenceQuery.data });
  }, [replayQuery.data, evidenceQuery.data]);

  if (forensicQuery.isLoading || evidenceQuery.isLoading) {
    return <LoadingState label="Loading REAL-INC-005 forensic package…" />;
  }
  if (forensicQuery.isError || evidenceQuery.isError) {
    return <ErrorState description="The REAL-INC-005 forensic package failed to load." />;
  }
  if (!chainView) {
    return <LoadingState label="Assembling failure chain…" />;
  }
  if (!chainView.available) {
    return <UnavailableState reason={chainView.reason} />;
  }

  const { chain, forensicNotes, forensicRunId, sourcePath } = chainView.value;

  return (
    <div className="flex flex-col gap-10">
      <section className="flex flex-col gap-3">
        <Display as="h2" className="text-3xl">
          When plausible context becomes the wrong answer.
        </Display>
        <Body>REAL-INC-005: a resource-pressure fault the testbed has no direct CPU signal for -- and the exact chain that produced a confident, wrong mechanism.</Body>
      </section>

      <section className="flex flex-col gap-0">
        {chain.map((step, index) => (
          <div key={step.id} className="flex gap-4">
            <div className="flex flex-col items-center">
              <div className="flex size-8 shrink-0 items-center justify-center rounded-full border border-border-strong font-mono text-xs text-text-primary">{index + 1}</div>
              {index < chain.length - 1 ? <div className="w-px flex-1 bg-border-subtle" /> : null}
            </div>
            <div className="flex flex-col gap-1 pb-8">
              <div className="flex flex-wrap items-center gap-2">
                <CardTitle as="h3" className="text-base">
                  {step.title}
                </CardTitle>
                {isEngineering ? <span className="font-mono text-[0.65rem] uppercase text-text-muted">{provenanceLabel(step.provenanceClass)}</span> : null}
              </div>
              <Body className="text-sm">{step.narrative}</Body>
              {isEngineering && step.evidenceIds.length > 0 ? <Caption className="font-mono">{step.evidenceIds.join(", ")}</Caption> : null}
            </div>
          </div>
        ))}
      </section>

      {isEngineering ? (
        <section className="flex flex-col gap-2 rounded-lg border border-border-subtle bg-surface p-4">
          <MetaLabel>Forensic notes &middot; {forensicRunId}</MetaLabel>
          <ul className="flex flex-col gap-2">
            {forensicNotes.map((note, index) => (
              <li key={index} className="text-sm text-text-secondary">
                {note}
              </li>
            ))}
          </ul>
          <Caption>{sourcePath}</Caption>
        </section>
      ) : null}

      <section className="flex flex-col gap-4">
        <MetaLabel>Claim/evidence graph</MetaLabel>
        <Body>The exact same Evidence Graph used in the Investigation Theater and the Grounding tab, reused here for claim-level inspection.</Body>
        {evidenceGraph && projection ? <EvidenceGraphView graph={evidenceGraph} projection={projection} /> : <LoadingState label="Loading evidence graph…" />}
      </section>

      <EngineeringTakeaway>
        Missing observability can push an agent toward plausible context, but claim-level provenance and semantic validation make that failure inspectable instead of invisible
        -- the wrong mechanism was caught, not hidden.
      </EngineeringTakeaway>
    </div>
  );
}
