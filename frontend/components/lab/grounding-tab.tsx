"use client";

import { useEffect, useMemo } from "react";
import { CardTitle, MetaLabel, Body, Caption } from "@/components/primitives/typography";
import { StatusBadge } from "@/components/status/status-badge";
import { UnavailableState } from "@/components/status/unavailable-state";
import { LoadingState, ErrorState } from "@/components/primitives/states";
import { EvidenceGraphView } from "@/components/theater/evidence-graph/evidence-graph-view";
import { buildEvidenceGraphFromReplay } from "@/lib/investigation/evidence-graph-projection";
import { projectShowcaseWindow } from "@/lib/investigation/showcase-reducer";
import { useShowcaseIncident } from "@/lib/hooks/use-showcase-incident";
import { useLimitations, useRealInc001Falsification, useRealInc005Falsification, useSemanticGroundingEvalSummary } from "@/lib/hooks/use-showcase-comparisons";
import { buildGroundingLabView, type FalsificationCaseView } from "@/lib/lab/grounding";
import { usePresentationMode } from "@/lib/hooks/use-presentation-mode";
import { useInvestigationTheaterStore } from "@/stores/investigation-theater";
import { SourceAuthority } from "./source-authority";
import { ArtifactInspectorButton } from "./artifact-inspector";
import { EngineeringTakeaway } from "./engineering-takeaway";

function FalsificationCard({ view }: { view: FalsificationCaseView }) {
  const { isEngineering } = usePresentationMode();
  return (
    <div className="flex flex-col gap-4 rounded-lg border border-border-subtle bg-surface p-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <MetaLabel>{view.incidentId} falsification</MetaLabel>
        <StatusBadge status={view.falsificationResult === "PASS" ? "supported" : "failed"} label={view.falsificationResult} />
      </div>
      <Body>{view.claimUnderTest}</Body>
      <div className="flex flex-wrap gap-6">
        <div className="flex flex-col gap-1">
          <MetaLabel className="text-[0.65rem]">V2 &middot; structural ({view.headlineField})</MetaLabel>
          <StatusBadge status={view.headlineV2Result === "grounded" ? "supported" : "failed"} label={view.headlineV2Result === "grounded" ? "Structurally grounded" : view.headlineV2Result} />
        </div>
        <div className="flex flex-col gap-1">
          <MetaLabel className="text-[0.65rem]">V3 &middot; semantic ({view.headlineField})</MetaLabel>
          <StatusBadge status={view.headlineV3Status} />
        </div>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[560px] border-collapse text-sm">
          <thead>
            <tr className="border-b border-border-subtle text-left text-text-muted">
              <th className="py-1 pr-3 font-mono text-xs uppercase">Field</th>
              <th className="py-1 pr-3 font-mono text-xs uppercase">Value</th>
              <th className="py-1 pr-3 font-mono text-xs uppercase">V2 structural</th>
              <th className="py-1 font-mono text-xs uppercase">V3 semantic</th>
            </tr>
          </thead>
          <tbody>
            {view.assertions.map((assertion) => (
              <tr key={assertion.field} className="border-b border-border-subtle/60 align-top">
                <td className="py-2 pr-3 font-mono text-xs text-text-muted">{assertion.field.replace(/_/g, " ")}</td>
                <td className="max-w-xs py-2 pr-3 text-text-primary">{assertion.value}</td>
                <td className="py-2 pr-3">
                  <StatusBadge status={assertion.structurallyValid ? "supported" : "failed"} label={assertion.structurallyValid ? "Valid" : "Invalid"} />
                </td>
                <td className="py-2">
                  <div className="flex max-w-sm flex-col gap-1">
                    <StatusBadge status={assertion.semanticSupportStatus} />
                    {isEngineering && assertion.judgeReason ? <Caption>{assertion.judgeReason}</Caption> : null}
                    {isEngineering ? <span className="font-mono text-[0.65rem] italic text-text-muted">{assertion.validatorProvenance}</span> : null}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {isEngineering ? (
        <SourceAuthority
          info={{
            artifact: `showcase/semantic-grounding/${view.incidentId === "REAL-INC-001" ? "real-inc-001" : "real-inc-005"}-falsification.json`,
            contract: view.contractVersion,
            derivedFrom: `backend/evaluations/semantic_grounding/runs/${view.incidentId === "REAL-INC-001" ? "real-inc-001" : "real-inc-005"}-falsification-v1/report.json`,
            availability: "Frozen, accepted",
            classification: "evaluator_result",
          }}
        />
      ) : null}
    </div>
  );
}

/** M10.5 Phase B: Grounding tab -- structural validity, semantic support,
 * and causal correctness are always kept distinct; the frozen 19-case
 * evaluation is artifact-backed with a cross-checked denominator. */
export function GroundingTab() {
  const evalSummaryQuery = useSemanticGroundingEvalSummary();
  const inc001FalsificationQuery = useRealInc001Falsification();
  const inc005FalsificationQuery = useRealInc005Falsification();
  const limitationsQuery = useLimitations();
  const { replayQuery: inc005ReplayQuery, evidenceQuery: inc005EvidenceQuery } = useShowcaseIncident("REAL-INC-005");

  const setActiveIncident = useInvestigationTheaterStore((state) => state.setActiveIncident);
  const selectClaim = useInvestigationTheaterStore((state) => state.selectClaim);
  useEffect(() => {
    setActiveIncident("REAL-INC-005");
    selectClaim("failure_mechanism");
    // Runs once on mount to pre-select the falsified claim for inspection.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const labView = useMemo(() => {
    if (!evalSummaryQuery.data || !inc001FalsificationQuery.data || !inc005FalsificationQuery.data) return null;
    return buildGroundingLabView(evalSummaryQuery.data, inc001FalsificationQuery.data, inc005FalsificationQuery.data, limitationsQuery.data ?? null);
  }, [evalSummaryQuery.data, inc001FalsificationQuery.data, inc005FalsificationQuery.data, limitationsQuery.data]);

  const evidenceGraph = useMemo(() => {
    if (!inc005ReplayQuery.data || !inc005EvidenceQuery.data) return null;
    return buildEvidenceGraphFromReplay(inc005ReplayQuery.data, inc005EvidenceQuery.data, inc005FalsificationQuery.data ?? null);
  }, [inc005ReplayQuery.data, inc005EvidenceQuery.data, inc005FalsificationQuery.data]);

  const projection = useMemo(() => {
    if (!inc005ReplayQuery.data) return null;
    return projectShowcaseWindow(inc005ReplayQuery.data, null, { evidenceAppendix: inc005EvidenceQuery.data });
  }, [inc005ReplayQuery.data, inc005EvidenceQuery.data]);

  if (evalSummaryQuery.isLoading || inc001FalsificationQuery.isLoading || inc005FalsificationQuery.isLoading) {
    return <LoadingState label="Loading semantic-grounding evaluation artifacts…" />;
  }
  if (evalSummaryQuery.isError || inc001FalsificationQuery.isError || inc005FalsificationQuery.isError) {
    return <ErrorState description="One or more semantic-grounding evaluation artifacts failed to load." />;
  }
  if (!labView) {
    return <LoadingState label="Assembling grounding view…" />;
  }
  if (!labView.available) {
    return <UnavailableState reason={labView.reason} />;
  }

  const { frozenSummary, realInc001, realInc005, v3Status } = labView.value;

  return (
    <div className="flex flex-col gap-10">
      <section className="flex flex-col gap-3">
        <CardTitle>Structural validity &ne; semantic support &ne; causal correctness</CardTitle>
        <Body>
          ARGUS_CAUSAL_GROUNDING_V2 only checks that a populated causal assertion cites at least one structurally valid evidence ID -- it never checks whether that citation is
          semantically relevant to the asserted value, and neither V2 nor V3 verifies that the claimed mechanism is the actual, physically correct cause. A claim can be
          structurally grounded, semantically supported, and still be the wrong root cause. The false-support rate below is the primary safety metric precisely because it
          measures the most dangerous failure mode: the system stating a claim is supported when it is not.
        </Body>
        {v3Status.available ? (
          <div className="flex items-center gap-2">
            <StatusBadge status="pending_human" label="Opt-in &middot; default OFF" />
            <Caption>{v3Status.value.limitationTitle}</Caption>
          </div>
        ) : (
          <UnavailableState reason={v3Status.reason} variant="inline" />
        )}
      </section>

      <section className="flex flex-col gap-4">
        <MetaLabel>Frozen evaluation summary &middot; {frozenSummary.contractVersion}</MetaLabel>
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <StatTile label="Total frozen cases" value={String(frozenSummary.caseCount)} />
          <StatTile label="False-support cases" value={`${frozenSummary.falseSupport.count} / ${frozenSummary.falseSupport.denominator}`} emphasis />
          <StatTile label="False-rejection cases" value={`${frozenSummary.falseRejection.count} / ${frozenSummary.falseRejection.denominator}`} />
          <StatTile label="Contradiction detection" value={`${frozenSummary.contradictionDetection.correctCount} / ${frozenSummary.contradictionDetection.assessableCount} correct`} />
        </div>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[420px] border-collapse text-sm">
            <thead>
              <tr className="border-b border-border-subtle text-left text-text-muted">
                <th className="py-1 pr-3 font-mono text-xs uppercase">Expected</th>
                <th className="py-1 pr-3 font-mono text-xs uppercase">Actual</th>
                <th className="py-1 font-mono text-xs uppercase">Count</th>
              </tr>
            </thead>
            <tbody>
              {frozenSummary.confusionMatrix.map((row, index) => (
                <tr key={`${row.expected}-${row.actual}-${index}`} className="border-b border-border-subtle/60">
                  <td className="py-1.5 pr-3 font-mono text-xs">{row.expected}</td>
                  <td className="py-1.5 pr-3 font-mono text-xs">{row.actual}</td>
                  <td className="py-1.5 font-mono text-xs">{row.count}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <ArtifactInspectorButton
          data={{
            artifactName: "semantic-grounding/eval-summary.json",
            contractVersion: frozenSummary.contractVersion,
            sourceClassification: "evaluator_result",
            frozen: true,
            json: frozenSummary,
          }}
          className="self-start"
        />
      </section>

      <section className="flex flex-col gap-6">
        <MetaLabel>Falsification replays</MetaLabel>
        <FalsificationCard view={realInc001} />
        <FalsificationCard view={realInc005} />
      </section>

      <section className="flex flex-col gap-4">
        <MetaLabel>REAL-INC-005 claim/evidence graph</MetaLabel>
        <Body>The same claim-evidence topology used in the Investigation Theater, reused here rather than rebuilt.</Body>
        {evidenceGraph && projection ? (
          <EvidenceGraphView graph={evidenceGraph} projection={projection} />
        ) : (
          <LoadingState label="Loading evidence graph…" />
        )}
      </section>

      <EngineeringTakeaway>
        A valid evidence reference is only a structural guarantee. Semantic grounding is required to determine whether the cited evidence actually supports the claim --
        structural validity, semantic support, and causal correctness are three separate questions, never one.
      </EngineeringTakeaway>
    </div>
  );
}

function StatTile({ label, value, emphasis }: { label: string; value: string; emphasis?: boolean }) {
  return (
    <div className="flex flex-col gap-1 rounded-lg border border-border-subtle bg-surface p-3">
      <MetaLabel className="text-[0.65rem]">{label}</MetaLabel>
      <span className={emphasis ? "font-mono text-2xl text-semantic-supported" : "font-mono text-2xl text-text-primary"}>{value}</span>
    </div>
  );
}
