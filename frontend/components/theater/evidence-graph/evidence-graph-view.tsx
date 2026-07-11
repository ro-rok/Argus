"use client";

import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { CardTitle, MetaLabel } from "@/components/primitives/typography";
import { EmptyState } from "@/components/primitives/states";
import { StatusBadge } from "@/components/status/status-badge";
import { UnavailableState } from "@/components/status/unavailable-state";
import { EvidenceCard } from "@/components/evidence/evidence-card";
import { DrawEvidenceConnection } from "@/components/motion/primitives";
import { usePresentationMode } from "@/lib/hooks/use-presentation-mode";
import { useInvestigationTheaterStore } from "@/stores/investigation-theater";
import { STRUCTURAL_GROUNDING_STATUS_LABELS } from "@/lib/investigation/structural-grounding";
import type { EvidenceGraphProjection } from "@/lib/investigation/evidence-graph-types";
import type { IncidentPresentationProjection, Maybe } from "@/lib/investigation/projection-types";
import { cn } from "@/lib/utils";
import { GitBranch } from "lucide-react";
import { ClaimDetailChain, EvidenceDetailPanel } from "./evidence-graph-detail";

type ChipPosition = { x: number; y: number };

/** M10.4 Evidence Graph: claim rail + evidence rail + a fixed two-row SVG
 * connector (Phase J -- a bounded fan layout, never a generic freeform
 * force-directed canvas). Selecting a claim reveals its cited evidence and
 * the V2/V3/safety-gate chain (Phase C/D/E/F); selecting an evidence node
 * shows which claim(s) cite it (Completion gates 19/20). */
export function EvidenceGraphView({
  graph,
  projection,
  className,
}: {
  graph: Maybe<EvidenceGraphProjection>;
  projection: IncidentPresentationProjection;
  className?: string;
}) {
  const { isEngineering } = usePresentationMode();
  const selectedClaimField = useInvestigationTheaterStore((state) => state.selectedClaimField);
  const selectedEvidenceId = useInvestigationTheaterStore((state) => state.selectedEvidenceId);
  const selectClaim = useInvestigationTheaterStore((state) => state.selectClaim);
  const selectEvidence = useInvestigationTheaterStore((state) => state.selectEvidence);

  // M10.6 Phase E: a `?claim=` deep link (or any other origin of
  // `selectedClaimField`) that names a claim not actually present on this
  // incident's graph must clear itself rather than leave the store pointing
  // at a nonexistent selection. This never invents a claim and never fails
  // the page; it only clears the stale selection, after which the URL
  // sync in `useEvidenceGraphUrlState` strips `?claim=` on its own.
  useEffect(() => {
    if (!graph.available) return;
    if (!graph.value.metadata.claimLevelDataAvailable) return;
    if (!selectedClaimField) return;
    const claimExists = graph.value.claims.some((claim) => claim.assertionField === selectedClaimField);
    if (!claimExists) {
      selectClaim(null);
    }
  }, [graph, selectedClaimField, selectClaim]);

  if (!graph.available) {
    return (
      <div className={className}>
        <CardTitle className="mb-3">Evidence graph</CardTitle>
        <UnavailableState reason={graph.reason} />
      </div>
    );
  }

  if (!graph.value.metadata.claimLevelDataAvailable) {
    return (
      <div className={cn("flex flex-col gap-4", className)}>
        <CardTitle>Evidence graph</CardTitle>
        <UnavailableState reason={graph.value.metadata.unavailableReason ?? "Claim-level evidence data is not available for this investigation."} />
        {projection.hypothesis.available ? (
          <div className="flex flex-wrap gap-2">
            {projection.hypothesis.value.structuredCausalStatus ? (
              <StatusBadge status={projection.hypothesis.value.structuredCausalStatus} label={`V2: ${projection.hypothesis.value.structuredCausalStatus}`} />
            ) : null}
            {projection.hypothesis.value.structuredCausalStatusV3 ? (
              <StatusBadge status={projection.hypothesis.value.structuredCausalStatusV3} label={`V3: ${projection.hypothesis.value.structuredCausalStatusV3}`} />
            ) : null}
          </div>
        ) : null}
        {projection.evidence.length > 0 ? (
          <div>
            <MetaLabel className="mb-2">Evidence recorded so far ({projection.evidence.length})</MetaLabel>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              {projection.evidence.map((entry) =>
                entry.kind === "tool_observation" ? (
                  <EvidenceCard key={entry.evidenceId} kind="tool_observation" evidenceId={entry.evidenceId} toolName={entry.sourceName} subject={entry.summary ?? "No summary captured."} status={entry.status} />
                ) : (
                  <EvidenceCard key={entry.evidenceId} kind="retrieved_context" evidenceId={entry.evidenceId} title={entry.sourceName} description={entry.summary ?? undefined} status={entry.status} />
                ),
              )}
            </div>
          </div>
        ) : null}
      </div>
    );
  }

  return (
    <ClaimEvidenceGraph
      graph={graph.value}
      isEngineering={isEngineering}
      selectedClaimField={selectedClaimField}
      selectedEvidenceId={selectedEvidenceId}
      onSelectClaim={selectClaim}
      onSelectEvidence={selectEvidence}
      className={className}
    />
  );
}

function ClaimEvidenceGraph({
  graph,
  isEngineering,
  selectedClaimField,
  selectedEvidenceId,
  onSelectClaim,
  onSelectEvidence,
  className,
}: {
  graph: EvidenceGraphProjection;
  isEngineering: boolean;
  selectedClaimField: string | null;
  selectedEvidenceId: string | null;
  onSelectClaim: (field: string | null) => void;
  onSelectEvidence: (id: string | null) => void;
  className?: string;
}) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const claimRefs = useRef(new Map<string, HTMLButtonElement>());
  const evidenceRefs = useRef(new Map<string, HTMLButtonElement>());
  const [claimPositions, setClaimPositions] = useState<Map<string, ChipPosition>>(new Map());
  const [evidencePositions, setEvidencePositions] = useState<Map<string, ChipPosition>>(new Map());
  const [connectorSize, setConnectorSize] = useState({ width: 0, height: 0 });

  const visibleEdges = useMemo(
    () => graph.edges.filter((edge) => edge.claimField === selectedClaimField || edge.evidenceId === selectedEvidenceId),
    [graph.edges, selectedClaimField, selectedEvidenceId],
  );

  const recomputePositions = useCallback(() => {
    const container = containerRef.current;
    if (!container) return;
    const containerRect = container.getBoundingClientRect();
    setConnectorSize({ width: containerRect.width, height: containerRect.height });

    const nextClaims = new Map<string, ChipPosition>();
    claimRefs.current.forEach((element, field) => {
      const rect = element.getBoundingClientRect();
      nextClaims.set(field, { x: rect.left - containerRect.left + rect.width / 2, y: rect.bottom - containerRect.top });
    });
    setClaimPositions(nextClaims);

    const nextEvidence = new Map<string, ChipPosition>();
    evidenceRefs.current.forEach((element, id) => {
      const rect = element.getBoundingClientRect();
      nextEvidence.set(id, { x: rect.left - containerRect.left + rect.width / 2, y: rect.top - containerRect.top });
    });
    setEvidencePositions(nextEvidence);
  }, []);

  useLayoutEffect(() => {
    recomputePositions();
    window.addEventListener("resize", recomputePositions);
    return () => window.removeEventListener("resize", recomputePositions);
  }, [recomputePositions, graph.claims.length, graph.evidence.length]);

  return (
    <div className={cn("flex flex-col gap-6", className)}>
      <div ref={containerRef} className="relative flex flex-col gap-8 rounded-lg border border-border-subtle bg-bg-elevated p-4">
        <svg
          className="pointer-events-none absolute inset-0 h-full w-full"
          width={connectorSize.width}
          height={connectorSize.height}
          aria-hidden="true"
        >
          {visibleEdges.map((edge) => {
            const from = claimPositions.get(edge.claimField);
            const to = evidencePositions.get(edge.evidenceId);
            if (!from || !to) return null;
            const highlighted = edge.claimField === selectedClaimField || edge.evidenceId === selectedEvidenceId;
            return (
              <DrawEvidenceConnection
                key={`${edge.claimField}->${edge.evidenceId}`}
                motionKey={`${edge.claimField}->${edge.evidenceId}`}
                x1={from.x}
                y1={from.y}
                x2={to.x}
                y2={to.y}
                strokeWidth={highlighted ? 2 : 1}
                className={edge.evidenceAvailable ? "stroke-semantic-context/70" : "stroke-semantic-unavailable/60 [stroke-dasharray:3,3]"}
              />
            );
          })}
        </svg>

        <div>
          <MetaLabel className="mb-2" as="h3">
            Claims ({graph.claims.length})
          </MetaLabel>
          <ul className="relative flex flex-wrap gap-3" aria-label="Causal claims">
            {graph.claims.map((claim) => {
              const grounding = graph.groundingResults.find((entry) => entry.claimField === claim.assertionField);
              const isSelected = claim.assertionField === selectedClaimField;
              const isConnectedToSelectedEvidence =
                selectedEvidenceId !== null && graph.edges.some((edge) => edge.claimField === claim.assertionField && edge.evidenceId === selectedEvidenceId);
              return (
                <li key={claim.assertionField}>
                  <button
                    ref={(element) => {
                      if (element) claimRefs.current.set(claim.assertionField, element);
                      else claimRefs.current.delete(claim.assertionField);
                    }}
                    type="button"
                    aria-pressed={isSelected}
                    onClick={() => onSelectClaim(isSelected ? null : claim.assertionField)}
                    className={cn(
                      "flex max-w-64 flex-col gap-1 rounded-lg border border-border-subtle bg-surface px-3 py-2 text-left transition-shadow focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring",
                      (isSelected || isConnectedToSelectedEvidence) && "ring-2 ring-focus-ring",
                    )}
                  >
                    <span className="font-mono text-xs uppercase tracking-wide text-text-muted">{claim.assertionField.replace(/_/g, " ")}</span>
                    <span className="truncate text-sm text-text-primary">{claim.value}</span>
                    <span className="flex flex-wrap gap-1">
                      {grounding?.structural.available ? (
                        <StatusBadge status={grounding.structural.value.statusValue} label={STRUCTURAL_GROUNDING_STATUS_LABELS[grounding.structural.value.statusValue] ?? "V2"} />
                      ) : null}
                      {grounding?.semantic.available ? <StatusBadge status={grounding.semantic.value.status} /> : null}
                    </span>
                    <span className="sr-only">
                      Cites: {graph.edges.filter((edge) => edge.claimField === claim.assertionField).map((edge) => edge.evidenceId).join(", ") || "no evidence"}
                    </span>
                  </button>
                </li>
              );
            })}
          </ul>
        </div>

        <div>
          <MetaLabel className="mb-2" as="h3">
            Evidence ({graph.evidence.length})
          </MetaLabel>
          {graph.evidence.length === 0 ? (
            <EmptyState icon={<GitBranch className="size-6" />} title="No cited evidence found" description="No evidence_id cited by these claims was found in the incident's evidence appendix." />
          ) : (
            <ul className="relative flex flex-wrap gap-3" aria-label="Cited evidence">
              {graph.evidence.map((entry) => {
                const isSelected = entry.evidenceId === selectedEvidenceId;
                const isConnectedToSelectedClaim =
                  selectedClaimField !== null && graph.edges.some((edge) => edge.evidenceId === entry.evidenceId && edge.claimField === selectedClaimField);
                return (
                  <li key={entry.evidenceId}>
                    <button
                      ref={(element) => {
                        if (element) evidenceRefs.current.set(entry.evidenceId, element);
                        else evidenceRefs.current.delete(entry.evidenceId);
                      }}
                      type="button"
                      aria-pressed={isSelected}
                      onClick={() => onSelectEvidence(isSelected ? null : entry.evidenceId)}
                      className={cn(
                        "flex max-w-56 flex-col gap-1 rounded-lg border border-border-subtle bg-surface px-3 py-2 text-left transition-shadow focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring",
                        (isSelected || isConnectedToSelectedClaim) && "ring-2 ring-focus-ring",
                      )}
                    >
                      <span className="font-mono text-xs text-text-muted">{entry.toolName ?? "retrieved context"}</span>
                      <span className="truncate text-sm text-text-primary">{entry.summary}</span>
                      {entry.matchCount !== null ? <span className="font-mono text-xs text-semantic-observation">{entry.matchCount} matches</span> : null}
                    </button>
                  </li>
                );
              })}
            </ul>
          )}
        </div>
      </div>

      {selectedClaimField ? (
        <ClaimDetailChain graph={graph} claimField={selectedClaimField} isEngineering={isEngineering} />
      ) : selectedEvidenceId ? (
        <EvidenceDetailPanel graph={graph} evidenceId={selectedEvidenceId} isEngineering={isEngineering} onSelectClaim={onSelectClaim} />
      ) : (
        <EmptyState
          icon={<GitBranch className="size-6" />}
          title="Select a claim to inspect its evidence chain"
          description="Choose a causal claim above to see what it cites, whether the citation was structurally valid, and whether it was semantically supported."
        />
      )}
    </div>
  );
}
