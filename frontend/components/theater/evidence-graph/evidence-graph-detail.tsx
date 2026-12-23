import type { ReactNode } from "react";
import { CardTitle, IdentifierLabel, MetaLabel } from "@/components/primitives/typography";
import { StatusBadge } from "@/components/status/status-badge";
import { UnavailableState } from "@/components/status/unavailable-state";
import { EvidenceCard } from "@/components/evidence/evidence-card";
import { REMEDIATION_GATING_SEMANTIC_FIELDS, type EvidenceGraphProjection } from "@/lib/investigation/evidence-graph-types";
import {
  CITATION_MEANING,
  describeCurrentPolicy,
  describeHistoricalDecision,
  describeSemantic,
  describeStructural,
  isGroundingUnavailable,
  type SemanticKind,
} from "@/lib/investigation/grounding-presentation";
import { cn } from "@/lib/utils";

/**
 * The GROUNDING LEDGER for one selected claim. It reads the sequence
 * top-to-bottom as a proof chain:
 *
 *   1  Claim            -- what is asserted
 *   2  Cites            -- which evidence the claim references (a citation,
 *                          explicitly NOT a support judgement)
 *   3  Structural (V2)  -- was the citation/causal structure contract met
 *   4  Semantic (V3)    -- does the evidence actually support the claim
 *   5  Contradiction /  -- the explicit factual status: supported /
 *      support             unsupported / contradicted / undetermined
 *   6  Remediation       -- a SEPARATE policy decision gate, not a grounding
 *      policy               score
 *
 * Every value is read straight off the `EvidenceGraphProjection` via the
 * shared `grounding-presentation` adapter; this component derives no new
 * facts. Unavailable steps show their exact reason, never an empty or
 * failure-looking placeholder.
 */

const LEDGER_SECTION_CLASS = "rounded-lg border border-border-subtle bg-surface p-4";

function LedgerHeadline({ index, children }: { index: number; children: ReactNode }) {
  return (
    <div className="flex items-baseline gap-2">
      <span aria-hidden="true" className="font-mono text-xs text-text-muted">
        {String(index).padStart(2, "0")}
      </span>
      {children}
    </div>
  );
}

const CONTRADICTION_STATEMENT: Record<SemanticKind, string> = {
  supported: "Not contradicted. The cited evidence supports this claim.",
  unsupported:
    "Not contradicted, but not established either — the cited evidence does not support this claim.",
  contradicted: "Contradicted — the cited evidence challenges this claim.",
  insufficient: "Undetermined — there is not enough evidence to support or contradict this claim.",
  not_assessable: "Not assessable — semantic support could not be evaluated for this claim.",
};

export function ClaimDetailChain({
  graph,
  claimField,
  isEngineering,
  className,
}: {
  graph: EvidenceGraphProjection;
  claimField: string;
  isEngineering: boolean;
  className?: string;
}) {
  const claim = graph.claims.find((entry) => entry.assertionField === claimField);
  if (!claim) return null;

  const edges = graph.edges.filter((edge) => edge.claimField === claimField);
  const grounding = graph.groundingResults.find((entry) => entry.claimField === claimField);
  const safety = graph.safetyDecisions.find((entry) => entry.claimField === claimField);
  const isGatingField = (REMEDIATION_GATING_SEMANTIC_FIELDS as readonly string[]).includes(claimField);

  const structural = grounding ? describeStructural(grounding.structural) : null;
  const semantic = grounding ? describeSemantic(grounding.semantic) : null;
  const currentPolicy = safety ? describeCurrentPolicy(safety.policyEvaluation) : null;
  const historical = safety ? describeHistoricalDecision(safety.historicalDecision) : null;

  return (
    <div className={cn("flex flex-col gap-3", className)}>
      <MetaLabel className="text-text-secondary">Grounding ledger &middot; a citation is not proof</MetaLabel>

      {/* 1 -- CLAIM */}
      <section aria-label={`Claim: ${claimField.replace(/_/g, " ")}`} className={LEDGER_SECTION_CLASS}>
        <LedgerHeadline index={1}>
          <MetaLabel as="h4">Claim &middot; {claimField.replace(/_/g, " ")}</MetaLabel>
        </LedgerHeadline>
        <p className="mt-1 text-lg font-medium text-text-primary">{claim.value}</p>
        {isEngineering ? (
          <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1">
            <IdentifierLabel>source: {claim.sourceEventId}</IdentifierLabel>
            <IdentifierLabel>{claim.contractVersion === "causal_hypothesis_v3" ? "ARGUS_CAUSAL_GROUNDING_V3 fields" : "ARGUS_CAUSAL_GROUNDING_V2 fields"}</IdentifierLabel>
            {claim.uncertainty !== null ? <IdentifierLabel>uncertainty: {claim.uncertainty}</IdentifierLabel> : null}
          </div>
        ) : null}
      </section>

      {/* 2 -- CITES */}
      <section aria-label={`Cited evidence (${edges.length})`} className={LEDGER_SECTION_CLASS}>
        <LedgerHeadline index={2}>
          <MetaLabel as="h4">Cites ({edges.length})</MetaLabel>
        </LedgerHeadline>
        <p className="mt-1 text-sm text-text-muted">{CITATION_MEANING}</p>
        {edges.length === 0 ? (
          <UnavailableState className="mt-3" reason="No evidence references were recorded for this claim." />
        ) : (
          <div className="mt-3 grid grid-cols-[repeat(auto-fit,minmax(min(100%,16rem),1fr))] gap-3">
            {edges.map((edge) => {
              const evidenceNode = graph.evidence.find((entry) => entry.evidenceId === edge.evidenceId);
              if (!evidenceNode) {
                return (
                  <UnavailableState
                    key={edge.evidenceId}
                    reason={edge.evidenceUnavailableReason ?? `Evidence "${edge.evidenceId}" is unavailable.`}
                  />
                );
              }
              return evidenceNode.kind === "tool_evidence" ? (
                <EvidenceCard
                  key={evidenceNode.evidenceId}
                  kind="tool_observation"
                  evidenceId={evidenceNode.evidenceId}
                  toolName={evidenceNode.toolName ?? "unknown tool"}
                  subject={evidenceNode.summary}
                  status={evidenceNode.matchCount === 0 ? "observed" : evidenceNode.summary.startsWith("status=failed") ? "failed" : "observed"}
                  value={evidenceNode.matchCount ?? undefined}
                  unit={evidenceNode.matchCount !== null ? "matches" : undefined}
                  metadata={isEngineering && evidenceNode.args ? Object.entries(evidenceNode.args).map(([label, value]) => ({ label, value: String(value) })) : undefined}
                />
              ) : (
                <EvidenceCard
                  key={evidenceNode.evidenceId}
                  kind="retrieved_context"
                  evidenceId={evidenceNode.evidenceId}
                  title={evidenceNode.summary}
                  description={isEngineering ? evidenceNode.detail : undefined}
                  status="retrieved"
                />
              );
            })}
          </div>
        )}
      </section>

      {/* 3 -- STRUCTURAL GROUNDING (V2) */}
      <section aria-label="Structural grounding, ARGUS_CAUSAL_GROUNDING_V2" className={LEDGER_SECTION_CLASS}>
        <LedgerHeadline index={3}>
          <MetaLabel as="h4">Structural grounding &middot; ARGUS_CAUSAL_GROUNDING_V2</MetaLabel>
        </LedgerHeadline>
        {structural && !isGroundingUnavailable(structural) ? (
          <div className="mt-2 flex flex-col gap-1">
            <StatusBadge status={structural.role} label={structural.headline} />
            <p className="text-sm text-text-secondary">{structural.statement}</p>
            {isEngineering ? <IdentifierLabel className="mt-1 block break-words">{structural.sourceText}</IdentifierLabel> : null}
          </div>
        ) : (
          <UnavailableState
            className="mt-2"
            reason={structural && isGroundingUnavailable(structural) ? structural.reason : "Structural grounding was not evaluated for this claim."}
          />
        )}
      </section>

      {/* 4 -- SEMANTIC GROUNDING (V3) */}
      <section aria-label="Semantic grounding, ARGUS_CAUSAL_GROUNDING_V3" className={LEDGER_SECTION_CLASS}>
        <LedgerHeadline index={4}>
          <MetaLabel as="h4">Semantic grounding &middot; ARGUS_CAUSAL_GROUNDING_V3</MetaLabel>
        </LedgerHeadline>
        {semantic && !isGroundingUnavailable(semantic) ? (
          <div className="mt-2 flex flex-col gap-1">
            <StatusBadge status={semantic.sourceStatus} label={semantic.headline} />
            <p className="text-sm text-text-secondary">{semantic.statement}</p>
            {semantic.judgeReason ? <p className="mt-1 text-sm text-text-secondary">{semantic.judgeReason}</p> : null}
            {isEngineering ? <IdentifierLabel className="mt-1 block break-words italic">{semantic.validatorProvenance}</IdentifierLabel> : null}
          </div>
        ) : (
          <UnavailableState
            className="mt-2"
            reason={semantic && isGroundingUnavailable(semantic) ? semantic.reason : "Semantic grounding was not evaluated for this claim."}
          />
        )}
      </section>

      {/* 5 -- CONTRADICTION / SUPPORT */}
      <section aria-label="Contradiction or support" className={LEDGER_SECTION_CLASS}>
        <LedgerHeadline index={5}>
          <MetaLabel as="h4">Contradiction / support</MetaLabel>
        </LedgerHeadline>
        {semantic && !isGroundingUnavailable(semantic) ? (
          <p className="mt-2 text-sm text-text-secondary">{CONTRADICTION_STATEMENT[semantic.supportKind]}</p>
        ) : (
          <UnavailableState
            className="mt-2"
            reason={
              semantic && isGroundingUnavailable(semantic)
                ? semantic.reason
                : "Contradiction status depends on a semantic grounding (V3) verdict, which was not evaluated for this claim."
            }
          />
        )}
      </section>

      {/* 6 -- REMEDIATION POLICY (gating fields only) */}
      {isGatingField ? (
        <section aria-label="Remediation safety gate" className={LEDGER_SECTION_CLASS}>
          <LedgerHeadline index={6}>
            <CardTitle as="h4" className="mb-0">
              Remediation safety gate
            </CardTitle>
          </LedgerHeadline>
          <p className="mt-1 text-sm text-text-muted">
            {currentPolicy && !isGroundingUnavailable(currentPolicy)
              ? currentPolicy.note
              : "The remediation policy is a separate decision gate from the grounding results above."}
          </p>
          <div className="mt-3 flex flex-col gap-3">
            <div>
              <MetaLabel>Historical safety decision</MetaLabel>
              {historical && !isGroundingUnavailable(historical) ? (
                <StatusBadge status={historical.role} label={historical.headline} />
              ) : (
                <UnavailableState
                  className="mt-1"
                  reason={historical && isGroundingUnavailable(historical) ? historical.reason : "No historical safety-gate execution record exists for this claim."}
                />
              )}
            </div>
            <div>
              <MetaLabel>Current policy evaluation</MetaLabel>
              {currentPolicy && !isGroundingUnavailable(currentPolicy) ? (
                <div className="mt-1 flex flex-col gap-1">
                  <StatusBadge status={currentPolicy.role} label={currentPolicy.headline} />
                  <p className="text-sm text-text-secondary">{currentPolicy.reason}</p>
                  {isEngineering && currentPolicy.policyName ? <IdentifierLabel>{currentPolicy.policyName}</IdentifierLabel> : null}
                </div>
              ) : (
                <UnavailableState
                  className="mt-1"
                  reason={currentPolicy && isGroundingUnavailable(currentPolicy) ? currentPolicy.reason : "A current policy evaluation is not available for this claim."}
                />
              )}
            </div>
          </div>
        </section>
      ) : null}
    </div>
  );
}

/** Reverse direction of the same chain: an evidence node was selected
 * directly -- show its own detail plus which claim(s) cite it (Completion
 * gate 20: "evidence selection highlights connected claims"). */
export function EvidenceDetailPanel({
  graph,
  evidenceId,
  isEngineering,
  onSelectClaim,
  className,
}: {
  graph: EvidenceGraphProjection;
  evidenceId: string;
  isEngineering: boolean;
  onSelectClaim: (claimField: string) => void;
  className?: string;
}) {
  const evidenceNode = graph.evidence.find((entry) => entry.evidenceId === evidenceId);
  const citingClaims = graph.edges.filter((edge) => edge.evidenceId === evidenceId).map((edge) => edge.claimField);

  if (!evidenceNode) {
    return <UnavailableState className={className} reason={`Evidence "${evidenceId}" is unavailable.`} />;
  }

  return (
    <div className={cn("flex flex-col gap-4", className)}>
      <section className={LEDGER_SECTION_CLASS}>
        <MetaLabel as="h4">Evidence</MetaLabel>
        {evidenceNode.kind === "tool_evidence" ? (
          <EvidenceCard
            kind="tool_observation"
            evidenceId={evidenceNode.evidenceId}
            toolName={evidenceNode.toolName ?? "unknown tool"}
            subject={evidenceNode.summary}
            status={evidenceNode.summary.startsWith("status=failed") ? "failed" : "observed"}
            value={evidenceNode.matchCount ?? undefined}
            unit={evidenceNode.matchCount !== null ? "matches" : undefined}
            className="mt-2"
            metadata={isEngineering && evidenceNode.args ? Object.entries(evidenceNode.args).map(([label, value]) => ({ label, value: String(value) })) : undefined}
          />
        ) : (
          <EvidenceCard
            kind="retrieved_context"
            evidenceId={evidenceNode.evidenceId}
            title={evidenceNode.summary}
            description={isEngineering ? evidenceNode.detail : undefined}
            status="retrieved"
            className="mt-2"
          />
        )}
      </section>

      <section className={LEDGER_SECTION_CLASS}>
        <MetaLabel as="h4">Cited by ({citingClaims.length})</MetaLabel>
        <p className="mt-1 text-sm text-text-muted">
          A citation records that a claim referenced this evidence. It is not a statement that this evidence supports that claim.
        </p>
        {citingClaims.length === 0 ? (
          <UnavailableState className="mt-2" reason="No claim in this incident cites this evidence." />
        ) : (
          <ul className="mt-2 flex flex-wrap gap-2">
            {citingClaims.map((claimField) => (
              <li key={claimField}>
                <button
                  type="button"
                  onClick={() => onSelectClaim(claimField)}
                  className="rounded-full border border-border-subtle px-3 py-1 text-sm text-text-secondary hover:border-border-strong hover:text-text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring"
                >
                  {claimField.replace(/_/g, " ")}
                </button>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
