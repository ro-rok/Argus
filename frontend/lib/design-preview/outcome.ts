/** The versioned diagnosis outcome (`ARGUS_DIAGNOSIS_OUTCOME_V1`) of a gated run. */
import type { Audit, Diagnosis } from "@/lib/experiments/types";

export type OutcomeStatus =
  | "confirmed_cause"
  | "plausible_hypothesis"
  | "insufficient_evidence"
  | "contradictory_evidence"
  | "no_fault_established";

export interface ChainLink {
  link: string;
  established: boolean;
  detail: string;
  evidence_ids: string[];
}

export interface DiagnosisOutcome {
  status: OutcomeStatus;
  label: string;
  model_assessment: string | null;
  root_cause_component: string | null;
  failure_mechanism: string | null;
  unconfirmed_hypothesis: { root_cause_component: string | null; failure_mechanism: string | null } | null;
  links: ChainLink[];
  missing_evidence: string[];
  recommended_observations: string[];
  remediation_allowed: boolean;
}

export interface RunRecord {
  /** `baseline` is the earlier investigation, which had no way to abstain. */
  mode: "gated" | "baseline";
  outcome: DiagnosisOutcome | null;
}

export type Tone = "supported" | "insufficient" | "failed" | "unavailable";

export interface Finding {
  tone: Tone;
  symbol: string;
  label: string;
  component: string | null;
  mechanism: string | null;
  note: string;
}

const STATUS_STYLE: Record<OutcomeStatus, { tone: Tone; symbol: string }> = {
  confirmed_cause: { tone: "supported", symbol: "✓" },
  plausible_hypothesis: { tone: "insufficient", symbol: "?" },
  insufficient_evidence: { tone: "insufficient", symbol: "∅" },
  contradictory_evidence: { tone: "failed", symbol: "✕" },
  no_fault_established: { tone: "supported", symbol: "○" },
};

const claimValue = (audit: Audit, field: string) => audit.claims.find((c) => c.field === field);

/** What one run concluded, in the same shape for both investigations. */
export function findingOf(run: RunRecord, diagnosis: Diagnosis): Finding {
  if (run.outcome) {
    const { status, label, root_cause_component, failure_mechanism, unconfirmed_hypothesis, links } = run.outcome;
    const established = links.filter((l) => l.established).length;
    return {
      ...STATUS_STYLE[status],
      label,
      component: root_cause_component,
      mechanism: failure_mechanism,
      note:
        status === "no_fault_established"
          ? "Nothing departed from its baseline for long enough to count."
          : root_cause_component
            ? `${established} of ${links.length} causal links established by observations.`
            : unconfirmed_hypothesis?.root_cause_component
              ? `Unconfirmed idea: ${unconfirmed_hypothesis.root_cause_component}.`
              : "No root cause is asserted.",
    };
  }
  const root = claimValue(diagnosis.audit, "root_cause_component") ?? claimValue(diagnosis.audit, "affected_component");
  const supported = root?.verdict === "supported";
  return {
    tone: supported ? "supported" : "insufficient",
    symbol: supported ? "✓" : "?",
    label: root ? (supported ? "Asserted, citation supports it" : "Asserted, citation does not settle it") : "No root cause named",
    component: root?.value ?? null,
    mechanism: claimValue(diagnosis.audit, "failure_mechanism")?.value ?? null,
    note: "Earlier investigation: it always named a cause and could not abstain.",
  };
}
