import { CardTitle, IdentifierLabel, MetaLabel } from "@/components/primitives/typography";
import { StatusBadge } from "@/components/status/status-badge";
import { UnavailableState } from "@/components/status/unavailable-state";
import { EvidenceCard } from "@/components/evidence/evidence-card";
import { STRUCTURAL_GROUNDING_STATUS_LABELS } from "@/lib/investigation/structural-grounding";
import { REMEDIATION_GATING_SEMANTIC_FIELDS, type EvidenceGraphProjection } from "@/lib/investigation/evidence-graph-types";
import { cn } from "@/lib/utils";

/** Claim -> cites -> evidence -> structural grounding (V2) -> semantic
 * grounding (V3) -> safety-gate chain for a single selected claim (Phase C/
 * D/E/F). Every field is read straight off the `EvidenceGraphProjection` --
 * this component derives no new facts, only lays out ones already resolved
 * by `buildEvidenceGraphFromReplay`. */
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

  return (
    <div className={cn("flex flex-col gap-4", className)}>
      <section aria-label={`Claim: ${claimField.replace(/_/g, " ")}`} className="rounded-lg border border-border-subtle bg-surface p-4">
        <MetaLabel as="h4">Claim &middot; {claimField.replace(/_/g, " ")}</MetaLabel>
        <p className="mt-1 text-lg font-medium text-text-primary">{claim.value}</p>
        {isEngineering ? (
          <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1">
            <IdentifierLabel>source: {claim.sourceEventId}</IdentifierLabel>
            <IdentifierLabel>{claim.contractVersion === "causal_hypothesis_v3" ? "ARGUS_CAUSAL_GROUNDING_V3 fields" : "ARGUS_CAUSAL_GROUNDING_V2 fields"}</IdentifierLabel>
            {claim.uncertainty !== null ? <IdentifierLabel>uncertainty: {claim.uncertainty}</IdentifierLabel> : null}
          </div>
        ) : null}
      </section>

      <section aria-label={`Cited evidence (${edges.length})`} className="rounded-lg border border-border-subtle bg-surface p-4">
        <MetaLabel as="h4">Cites ({edges.length})</MetaLabel>
        {edges.length === 0 ? (
          <UnavailableState className="mt-2" reason="No evidence references were recorded for this claim." />
        ) : (
          <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-2">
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

      <section aria-label="Structural grounding, ARGUS_CAUSAL_GROUNDING_V2" className="rounded-lg border border-border-subtle bg-surface p-4">
        <MetaLabel as="h4">Structural grounding &middot; ARGUS_CAUSAL_GROUNDING_V2</MetaLabel>
        {grounding?.structural.available ? (
          <div className="mt-2 flex flex-col gap-1">
            <StatusBadge status={grounding.structural.value.statusValue} label={STRUCTURAL_GROUNDING_STATUS_LABELS[grounding.structural.value.statusValue]} />
            {isEngineering ? <IdentifierLabel className="mt-1">{grounding.structural.value.rawStatus}</IdentifierLabel> : null}
          </div>
        ) : (
          <UnavailableState className="mt-2" reason={grounding?.structural.available === false ? grounding.structural.reason : "Structural grounding was not evaluated for this claim."} />
        )}
      </section>

      <section aria-label="Semantic grounding, ARGUS_CAUSAL_GROUNDING_V3" className="rounded-lg border border-border-subtle bg-surface p-4">
        <MetaLabel as="h4">Semantic grounding &middot; ARGUS_CAUSAL_GROUNDING_V3</MetaLabel>
        {grounding?.semantic.available ? (
          <div className="mt-2 flex flex-col gap-1">
            <StatusBadge status={grounding.semantic.value.status} />
            {grounding.semantic.value.judgeReason ? <p className="mt-1 text-sm text-text-secondary">{grounding.semantic.value.judgeReason}</p> : null}
            {isEngineering ? <IdentifierLabel className="mt-1 italic">{grounding.semantic.value.validatorProvenance}</IdentifierLabel> : null}
          </div>
        ) : (
          <UnavailableState className="mt-2" reason={grounding?.semantic.available === false ? grounding.semantic.reason : "Semantic grounding was not evaluated for this claim."} />
        )}
      </section>

      {isGatingField ? (
        <section aria-label="Remediation safety gate" className="rounded-lg border border-border-subtle bg-surface p-4">
          <CardTitle as="h4" className="mb-2">
            Remediation safety gate
          </CardTitle>
          <div className="flex flex-col gap-3">
            <div>
              <MetaLabel>Historical safety decision</MetaLabel>
              {safety?.historicalDecision.available ? (
                <StatusBadge status={safety.historicalDecision.value.blocked ? "pending_human" : "supported"} label={safety.historicalDecision.value.blocked ? "Blocked" : "Not blocked"} />
              ) : (
                <UnavailableState className="mt-1" reason={safety?.historicalDecision.available === false ? safety.historicalDecision.reason : "No historical safety-gate execution record exists for this claim."} />
              )}
            </div>
            <div>
              <MetaLabel>Current policy evaluation</MetaLabel>
              {safety?.policyEvaluation.available ? (
                <div className="mt-1 flex flex-col gap-1">
                  <StatusBadge status={safety.policyEvaluation.value.blocked ? "pending_human" : "supported"} label={safety.policyEvaluation.value.blocked ? "Blocked" : "Not blocked"} />
                  <p className="text-sm text-text-secondary">{safety.policyEvaluation.value.reason}</p>
                  {isEngineering ? <IdentifierLabel>{safety.policyEvaluation.value.policyName}</IdentifierLabel> : null}
                </div>
              ) : (
                <UnavailableState className="mt-1" reason={safety?.policyEvaluation.available === false ? safety.policyEvaluation.reason : "A current policy evaluation is not available for this claim."} />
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
      <section className="rounded-lg border border-border-subtle bg-surface p-4">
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

      <section className="rounded-lg border border-border-subtle bg-surface p-4">
        <MetaLabel as="h4">Cited by ({citingClaims.length})</MetaLabel>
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
