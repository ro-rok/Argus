"use client";

import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { CardTitle, MetaLabel } from "@/components/primitives/typography";
import { EmptyState } from "@/components/primitives/states";
import { StatusBadge } from "@/components/status/status-badge";
import { UnavailableState } from "@/components/status/unavailable-state";
import { EvidenceCard } from "@/components/evidence/evidence-card";
import { DrawEvidenceConnection, FadeInNewData } from "@/components/motion/primitives";
import { usePresentationMode } from "@/lib/hooks/use-presentation-mode";
import { useInvestigationTheaterStore } from "@/stores/investigation-theater";
import {
  describeSemantic,
  describeStructural,
  isGroundingUnavailable,
} from "@/lib/investigation/grounding-presentation";
import type { EvidenceGraphProjection } from "@/lib/investigation/evidence-graph-types";
import type { IncidentPresentationProjection, Maybe } from "@/lib/investigation/projection-types";
import { cn } from "@/lib/utils";
import { GitBranch } from "lucide-react";
import { ClaimDetailChain, EvidenceDetailPanel } from "./evidence-graph-detail";

type ChipPosition = { x: number; y: number };

/**
 * Phase 3 Evidence Graph -- a *proof ledger* inside the Causal Cartography
 * system. Three coordinated zones, deterministic throughout:
 *
 *   CLAIM RAIL      selectable causal claims
 *   CITATION PLANE  the selected claim's anchor card + a deduplicated
 *                   evidence rail, joined by fixed SVG connectors whose
 *                   ONLY meaning is "this persisted claim cites this
 *                   evidence" -- never support, causality, or confidence.
 *   GROUNDING LEDGER  claim -> cites -> structural (V2) -> semantic (V3)
 *                   -> contradiction/support -> remediation policy, each
 *                   step stated in words, each unavailable state exact.
 *
 * No node position, distance, or connector length encodes any verdict.
 * This is the deterministic structural model the M10.4 graph shipped with,
 * re-composed -- never a force / freeform / radial canvas.
 */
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
    <ProofLedgerWorkspace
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

function ProofLedgerWorkspace({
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
  const planeRef = useRef<HTMLDivElement | null>(null);
  const anchorRef = useRef<HTMLDivElement | null>(null);
  const evidenceRefs = useRef(new Map<string, HTMLButtonElement>());
  const [anchorPoint, setAnchorPoint] = useState<ChipPosition | null>(null);
  const [evidencePositions, setEvidencePositions] = useState<Map<string, ChipPosition>>(new Map());
  const [connectorSize, setConnectorSize] = useState({ width: 0, height: 0 });

  const selectedClaim = useMemo(
    () => graph.claims.find((claim) => claim.assertionField === selectedClaimField) ?? null,
    [graph.claims, selectedClaimField],
  );

  /** The citation connectors are drawn only for the selected claim's own
   * persisted `cites` edges -- nothing is inferred from proximity, service
   * name, lane, or similarity. */
  const citedEvidenceIds = useMemo(() => {
    if (!selectedClaim) return new Set<string>();
    return new Set(graph.edges.filter((edge) => edge.claimField === selectedClaim.assertionField).map((edge) => edge.evidenceId));
  }, [graph.edges, selectedClaim]);

  const recomputePositions = useCallback(() => {
    const plane = planeRef.current;
    if (!plane) return;
    const planeRect = plane.getBoundingClientRect();
    setConnectorSize({ width: planeRect.width, height: planeRect.height });

    const anchor = anchorRef.current;
    if (anchor) {
      const rect = anchor.getBoundingClientRect();
      setAnchorPoint({ x: rect.left - planeRect.left + rect.width / 2, y: rect.bottom - planeRect.top });
    } else {
      setAnchorPoint(null);
    }

    const next = new Map<string, ChipPosition>();
    evidenceRefs.current.forEach((element, id) => {
      const rect = element.getBoundingClientRect();
      next.set(id, { x: rect.left - planeRect.left + rect.width / 2, y: rect.top - planeRect.top });
    });
    setEvidencePositions(next);
  }, []);

  useLayoutEffect(() => {
    recomputePositions();
    window.addEventListener("resize", recomputePositions);
    return () => window.removeEventListener("resize", recomputePositions);
  }, [recomputePositions, selectedClaimField, graph.claims.length, graph.evidence.length]);

  const detail = selectedClaimField ? (
    <ClaimDetailChain graph={graph} claimField={selectedClaimField} isEngineering={isEngineering} />
  ) : selectedEvidenceId ? (
    <EvidenceDetailPanel graph={graph} evidenceId={selectedEvidenceId} isEngineering={isEngineering} onSelectClaim={onSelectClaim} />
  ) : (
    <EmptyState
      icon={<GitBranch className="size-6" />}
      title="Select a claim to inspect its evidence chain"
      description="Choose a causal claim to see what it cites, whether the citation was structurally valid, and whether it was semantically supported."
    />
  );

  return (
    <div className={cn("flex flex-col gap-4", className)}>
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-[minmax(200px,240px)_minmax(0,1fr)_minmax(320px,380px)] lg:items-start">
        {/* ------------------------------------------------------------ */}
        {/* Zone A -- CLAIM RAIL                                          */}
        {/* ------------------------------------------------------------ */}
        <div className="flex flex-col gap-2">
          <MetaLabel as="h3">Claims ({graph.claims.length})</MetaLabel>
          <ul className="flex flex-col gap-2" aria-label="Causal claims">
            {graph.claims.map((claim) => {
              const grounding = graph.groundingResults.find((entry) => entry.claimField === claim.assertionField);
              const structural = grounding ? describeStructural(grounding.structural) : null;
              const semantic = grounding ? describeSemantic(grounding.semantic) : null;
              const isSelected = claim.assertionField === selectedClaimField;
              const isConnectedToSelectedEvidence =
                selectedEvidenceId !== null && graph.edges.some((edge) => edge.claimField === claim.assertionField && edge.evidenceId === selectedEvidenceId);
              return (
                <li key={claim.assertionField}>
                  <button
                    type="button"
                    aria-pressed={isSelected}
                    onClick={() => onSelectClaim(isSelected ? null : claim.assertionField)}
                    className={cn(
                      "relative flex w-full flex-col gap-1 rounded-lg border border-border-subtle bg-surface px-3 py-2 text-left",
                      "transition-shadow duration-[var(--motion-control)] ease-[var(--ease-instrument)]",
                      "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring",
                      (isSelected || isConnectedToSelectedEvidence) && "border-border-strong ring-2 ring-focus-ring",
                    )}
                  >
                    {/* Selection, made tactile. `aria-pressed` above is the
                        whole contract; this marker only makes the change
                        perceptible, and it is never the only signal. */}
                    <span
                      aria-hidden="true"
                      className="argus-select-marker absolute inset-y-2 left-0 w-0.5 rounded-full bg-text-primary"
                    />
                    <span className="flex items-center gap-1.5 text-xs first-letter:uppercase text-text-muted">
                      <span aria-hidden="true" className="text-text-muted">
                        &#10214;&#10215;
                      </span>
                      <span className="first-letter:uppercase">{claim.assertionField.replace(/_/g, " ")}</span>
                    </span>
                    <span className="text-sm text-text-primary">{claim.value}</span>
                    <span className="mt-0.5 flex flex-wrap gap-1">
                      {structural && !isGroundingUnavailable(structural) ? (
                        <StatusBadge status={structural.role} label={structural.headline} />
                      ) : null}
                      {semantic && !isGroundingUnavailable(semantic) ? (
                        <StatusBadge status={semantic.role} label={semantic.headline} />
                      ) : null}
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

        {/* ------------------------------------------------------------ */}
        {/* Zone B -- CITATION PLANE + EVIDENCE RAIL                      */}
        {/* ------------------------------------------------------------ */}
        <div
          ref={planeRef}
          className="relative flex flex-col gap-6 rounded-lg border border-border-subtle bg-bg-elevated p-4"
        >
          <svg
            className="pointer-events-none absolute inset-0 h-full w-full"
            width={connectorSize.width}
            height={connectorSize.height}
            aria-hidden="true"
          >
            {selectedClaim && anchorPoint
              ? [...citedEvidenceIds].map((evidenceId) => {
                  const to = evidencePositions.get(evidenceId);
                  if (!to) return null;
                  const edge = graph.edges.find((entry) => entry.claimField === selectedClaim.assertionField && entry.evidenceId === evidenceId);
                  const evidenceAvailable = edge?.evidenceAvailable ?? false;
                  return (
                    <DrawEvidenceConnection
                      key={`${selectedClaim.assertionField}->${evidenceId}`}
                      motionKey={`${selectedClaim.assertionField}->${evidenceId}`}
                      x1={anchorPoint.x}
                      y1={anchorPoint.y}
                      x2={to.x}
                      y2={to.y}
                      strokeWidth={1}
                      className={evidenceAvailable ? "stroke-semantic-context/60" : "stroke-semantic-unavailable/55 [stroke-dasharray:3,3]"}
                    />
                  );
                })
              : null}
          </svg>

          {selectedClaim ? (
            <div ref={anchorRef} className="relative z-10 self-start rounded-lg border border-border-strong bg-surface px-3 py-2">
              <span className="text-xs inline-block first-letter:uppercase text-text-muted">{selectedClaim.assertionField.replace(/_/g, " ")}</span>
              <p className="max-w-sm text-sm text-text-primary">{selectedClaim.value}</p>
              <p className="mt-1 text-xs first-letter:uppercase text-text-secondary">
                cites {citedEvidenceIds.size} {citedEvidenceIds.size === 1 ? "record" : "records"}
              </p>
            </div>
          ) : (
            <p className="relative z-10 max-w-sm text-sm text-text-muted">
              Select a claim from the rail. The connectors below mark only which evidence records that claim cites &mdash; nothing about
              whether the evidence supports it.
            </p>
          )}

          <div className="relative z-10">
            <MetaLabel className="mb-2" as="h3">
              Evidence ({graph.evidence.length})
            </MetaLabel>
            {graph.evidence.length === 0 ? (
              <EmptyState icon={<GitBranch className="size-6" />} title="No cited evidence found" description="No evidence_id cited by these claims was found in the incident's evidence appendix." />
            ) : (
              <ul className="flex flex-wrap gap-3" aria-label="Cited evidence">
                {graph.evidence.map((entry) => {
                  const isSelected = entry.evidenceId === selectedEvidenceId;
                  const isCitedBySelectedClaim = citedEvidenceIds.has(entry.evidenceId);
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
                          "relative flex max-w-56 flex-col gap-1 rounded-lg border border-border-subtle bg-surface px-3 py-2 text-left",
                          "transition-shadow duration-[var(--motion-control)] ease-[var(--ease-instrument)]",
                          "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring",
                          isSelected && "border-border-strong ring-2 ring-focus-ring",
                          !isSelected && isCitedBySelectedClaim && "border-border-strong",
                        )}
                      >
                        <span
                          aria-hidden="true"
                          className="argus-select-marker absolute inset-y-2 left-0 w-0.5 rounded-full bg-text-primary"
                        />
                        <span className="font-mono text-xs text-text-muted">{entry.toolName ?? "retrieved context"}</span>
                        <span className="truncate text-sm text-text-primary">{entry.summary}</span>
                        {entry.matchCount !== null ? <span className="font-mono text-xs text-semantic-observation">{entry.matchCount} matches</span> : null}
                        {selectedClaimField && !isCitedBySelectedClaim ? (
                          <span className="text-xs inline-block first-letter:uppercase text-text-muted">not cited by this claim</span>
                        ) : null}
                      </button>
                    </li>
                  );
                })}
              </ul>
            )}
          </div>
        </div>

        {/* ------------------------------------------------------------ */}
        {/* Zone C -- GROUNDING LEDGER                                    */}
        {/* ------------------------------------------------------------ */}
        <div className="lg:sticky lg:top-4 lg:self-start">
          <FadeInNewData motionKey={`${selectedClaimField ?? "none"}:${selectedEvidenceId ?? "none"}`}>
            {detail}
          </FadeInNewData>
        </div>
      </div>
    </div>
  );
}
