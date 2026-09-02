/**
 * Phase 3 -- the shared *presentation adapter* for the seven epistemic
 * concepts the Evidence Graph and the Theater Inspector must keep visually
 * and semantically distinct:
 *
 *   claim -> citation -> structural grounding (V2) -> semantic support (V3)
 *   -> contradiction / unsupported -> unavailable -> remediation policy
 *
 * This module changes NO source contract. It never re-classifies a verdict,
 * never invents nuance the backend literal does not carry, and never
 * collapses two concepts into one. It only turns an already-resolved
 * `Maybe<...Result>` into a small, stable descriptor:
 *
 *   - `headline`   -- the concise Story-mode word(s). Always one of the
 *                     canonical labels already in `STATUS_LABELS` /
 *                     `STRUCTURAL_GROUNDING_STATUS_LABELS`, never a new
 *                     vocabulary.
 *   - `role`       -- the `StatusValue` to hand `StatusBadge` for a
 *                     colour-independent semantic token (reuses the single
 *                     canonical mapping in `lib/design/semantics.ts`).
 *   - `statement`  -- one plain-language sentence stating exactly what was
 *                     (and was not) established. This is where
 *                     "does not support" is kept distinct from
 *                     "proves false".
 *   - source fields -- the verbatim backend strings, for Engineering mode.
 *
 * When the underlying `Maybe` is `unavailable`, these return the
 * `GroundingUnavailable` shape carrying the EXACT reason -- callers render
 * it through `UnavailableState`, never as a failure or a zero.
 */

import type { Maybe } from "./projection-types";
import { STATUS_LABELS, isKnownStatus, type StatusValue } from "@/lib/design/semantics";
import { STRUCTURAL_GROUNDING_STATUS_LABELS, deriveStructuralGroundingStatusValue } from "./structural-grounding";
import type {
  EvidenceGraphEdge,
  RemediationHistoricalDecision,
  RemediationPolicyEvaluation,
  SemanticGroundingResult,
  StructuralGroundingResult,
} from "./evidence-graph-types";

/** Returned in place of a descriptor whenever the source `Maybe` is
 * `unavailable`. `reason` is passed straight through -- never softened,
 * never genericised. */
export interface GroundingUnavailable {
  kind: "unavailable";
  reason: string;
}

export function isGroundingUnavailable(value: { kind?: string }): value is GroundingUnavailable {
  return value.kind === "unavailable";
}

/* ------------------------------------------------------------------ */
/* Citation                                                            */
/* ------------------------------------------------------------------ */

/** The one sentence that fixes what a citation connector means -- and,
 * deliberately, what it does not. Never derived from any grounding verdict. */
export const CITATION_MEANING =
  "A persisted claim→evidence reference: this claim cited this evidence. " +
  "It is not a judgement that the evidence supports the claim.";

export interface CitationPresentation {
  headline: "Cites";
  meaning: string;
  /** False when the cited evidence id was not found in the incident's
   * evidence appendix. The citation is still real; only its target is
   * missing. */
  targetAvailable: boolean;
  targetUnavailableReason: string | null;
}

export function describeCitation(edge: EvidenceGraphEdge): CitationPresentation {
  return {
    headline: "Cites",
    meaning: CITATION_MEANING,
    targetAvailable: edge.evidenceAvailable,
    targetUnavailableReason: edge.evidenceUnavailableReason,
  };
}

/* ------------------------------------------------------------------ */
/* Structural grounding (V2)                                           */
/* ------------------------------------------------------------------ */

export type StructuralHeadline = "Valid" | "Invalid" | "Not assessable";

export interface StructuralPresentation {
  kind: "structural";
  label: "Structural grounding";
  contract: "ARGUS_CAUSAL_GROUNDING_V2";
  headline: StructuralHeadline;
  role: StatusValue;
  /** Reuses the existing canonical V2 label
   * (`STRUCTURAL_GROUNDING_STATUS_LABELS`) so this line never drifts from
   * the value `deriveStructuralGroundingStatusValue` actually resolved. */
  statement: string;
  /** The verbatim backend `grounding_status` string, e.g.
   * "valid (ARGUS_CAUSAL_GROUNDING_V2 applied to V3 fields)". */
  sourceText: string;
}

const STRUCTURAL_HEADLINE: Record<"supported" | "failed" | "unavailable", StructuralHeadline> = {
  supported: "Valid",
  failed: "Invalid",
  unavailable: "Not assessable",
};

export function describeStructural(
  result: Maybe<StructuralGroundingResult>,
): StructuralPresentation | GroundingUnavailable {
  if (!result.available) return { kind: "unavailable", reason: result.reason };

  const { statusValue, rawStatus } = result.value;
  const bucket: "supported" | "failed" | "unavailable" =
    statusValue === "supported" || statusValue === "failed" ? statusValue : "unavailable";

  return {
    kind: "structural",
    label: "Structural grounding",
    contract: "ARGUS_CAUSAL_GROUNDING_V2",
    headline: STRUCTURAL_HEADLINE[bucket],
    role: bucket === "supported" ? "supported" : bucket === "failed" ? "failed" : "unavailable",
    statement:
      STRUCTURAL_GROUNDING_STATUS_LABELS[statusValue] ??
      STRUCTURAL_GROUNDING_STATUS_LABELS.unavailable ??
      "Structural grounding not assessable",
    sourceText: rawStatus,
  };
}

/* ------------------------------------------------------------------ */
/* Semantic support (V3)                                               */
/* ------------------------------------------------------------------ */

/** Mirrors the backend `SemanticSupportStatus` literal exactly
 * (`backend/app/agent/investigation/semantic_grounding.py:90`). No value is
 * added, dropped, or renamed. */
export type SemanticSupportStatusLiteral =
  | "supported"
  | "unsupported"
  | "contradicted"
  | "insufficient_evidence"
  | "not_assessable";

export type SemanticKind =
  | "supported"
  | "unsupported"
  | "contradicted"
  | "insufficient"
  | "not_assessable";

export interface SemanticPresentation {
  kind: "semantic";
  label: "Semantic support";
  contract: "ARGUS_CAUSAL_GROUNDING_V3";
  headline: string;
  /** The `StatusValue` to hand `StatusBadge` -- the backend
   * `SemanticSupportStatus` literal itself when recognised (they are all in
   * `STATUS_VOCABULARY`), else `unavailable`. `StatusBadge` performs the
   * status->colour resolution via the single canonical map. */
  role: StatusValue;
  /** The discriminator the UI uses so "unsupported" and "contradicted"
   * never render with the same marker. */
  supportKind: SemanticKind;
  /** One sentence that keeps "does not establish" separate from
   * "challenges / proves false" separate from "not enough evidence". */
  statement: string;
  judgeReason: string | null;
  /** Verbatim backend fields for Engineering mode. */
  sourceStatus: string;
  validatorProvenance: string;
  reasonCodes: string[];
}

const SEMANTIC_STATEMENT: Record<SemanticKind, string> = {
  supported: "The cited evidence semantically supports this claim.",
  unsupported:
    "The cited evidence does not establish this claim. This is not a finding that the claim is false.",
  contradicted: "The cited evidence challenges this claim.",
  insufficient: "There is not enough evidence to assess semantic support either way.",
  not_assessable: "Semantic support could not be assessed for this claim.",
};

function semanticKindFromStatus(status: string): SemanticKind {
  switch (status) {
    case "supported":
      return "supported";
    case "unsupported":
      return "unsupported";
    case "contradicted":
      return "contradicted";
    case "insufficient_evidence":
    case "insufficient":
      return "insufficient";
    default:
      return "not_assessable";
  }
}

export function describeSemantic(
  result: Maybe<SemanticGroundingResult>,
): SemanticPresentation | GroundingUnavailable {
  if (!result.available) return { kind: "unavailable", reason: result.reason };

  const value = result.value;
  const supportKind = semanticKindFromStatus(value.status);

  return {
    kind: "semantic",
    label: "Semantic support",
    contract: "ARGUS_CAUSAL_GROUNDING_V3",
    headline: STATUS_LABELS[value.status as StatusValue] ?? value.status,
    role: isKnownStatus(value.status) ? value.status : "unavailable",
    supportKind,
    statement: SEMANTIC_STATEMENT[supportKind],
    judgeReason: value.judgeReason,
    sourceStatus: value.status,
    validatorProvenance: value.validatorProvenance,
    reasonCodes: value.reasonCodes,
  };
}

/* ------------------------------------------------------------------ */
/* Remediation policy / safety gate                                    */
/* ------------------------------------------------------------------ */

/** Kept a SEPARATE determination from grounding. Policy may *consume* the
 * V3 verdict, but it is its own decision and is labelled as such -- never
 * rendered as another grounding score. */
export interface PolicyPresentation {
  kind: "policy";
  gate: "current-policy" | "historical";
  /** Literal "Blocked" / "Not blocked" -- the string the badge shows and
   * the Phase-2 regression test asserts. */
  headline: "Blocked" | "Not blocked";
  /** Longer prose form for the ledger body. */
  verb: "Action blocked" | "Action allowed";
  /** Blocked -> `failed` (red), allowed -> `supported` (emerald). NEVER
   * `human` (gold): a deterministic policy block is a machine decision,
   * not an approval boundary. */
  role: StatusValue;
  reason: string;
  policyName: string | null;
  /** The standing reminder that this gate is not a grounding result. */
  note: string;
}

const POLICY_NOTE =
  "The remediation policy is a separate decision gate. It can consume the grounding verdicts above, " +
  "but it is not itself a structural or semantic grounding result.";

function policyFrom(
  gate: PolicyPresentation["gate"],
  blocked: boolean,
  reason: string,
  policyName: string | null,
): PolicyPresentation {
  return {
    kind: "policy",
    gate,
    headline: blocked ? "Blocked" : "Not blocked",
    verb: blocked ? "Action blocked" : "Action allowed",
    role: blocked ? "failed" : "supported",
    reason,
    policyName,
    note: POLICY_NOTE,
  };
}

export function describeCurrentPolicy(
  result: Maybe<RemediationPolicyEvaluation>,
): PolicyPresentation | GroundingUnavailable {
  if (!result.available) return { kind: "unavailable", reason: result.reason };
  return policyFrom("current-policy", result.value.blocked, result.value.reason, result.value.policyName);
}

/* ------------------------------------------------------------------ */
/* Aggregate hypothesis-level grounding status (Theater Inspector)     */
/* ------------------------------------------------------------------ */

/**
 * The Theater Inspector's Reasoning panel receives the *aggregate*
 * hypothesis grounding status string -- not a per-claim
 * `StructuralGroundingResult`. Two shapes reach it:
 *
 *   - showcase replay: the verbatim `grounding_status`, e.g.
 *     "valid (ARGUS_CAUSAL_GROUNDING_V2 applied to V3 fields)"
 *   - live: a short token from `nodes.py` -- "ok", "grounding_invalid",
 *     "generation_failed", "skipped_disabled", "skipped_no_v3_hypothesis"
 *
 * This turns either into the same concise `{ headline, role }` the
 * Evidence Graph ledger uses, and keeps the raw string as `sourceText`
 * for Engineering mode. It never changes the underlying status -- the
 * long-string path delegates to the single shared V2 normalizer
 * (`deriveStructuralGroundingStatusValue`). Both statuses are structural:
 * "V3" here is the causal-field *ontology* version, not semantic support.
 */
export interface AggregateStructuralPresentation {
  headline: string;
  role: StatusValue;
  sourceText: string;
}

const AGGREGATE_STRUCTURAL_TOKENS: Record<string, AggregateStructuralPresentation> = {
  ok: { headline: "Structurally valid", role: "supported", sourceText: "ok" },
  grounding_invalid: { headline: "Structurally invalid", role: "failed", sourceText: "grounding_invalid" },
  generation_failed: { headline: "Hypothesis not generated", role: "unavailable", sourceText: "generation_failed" },
  skipped_disabled: { headline: "Not evaluated", role: "unavailable", sourceText: "skipped_disabled" },
  skipped_no_v3_hypothesis: { headline: "Not evaluated", role: "unavailable", sourceText: "skipped_no_v3_hypothesis" },
};

export function describeAggregateStructuralStatus(raw: string | null): AggregateStructuralPresentation | null {
  if (!raw) return null;

  const token = AGGREGATE_STRUCTURAL_TOKENS[raw.trim().toLowerCase()];
  if (token) return token;

  const statusValue = deriveStructuralGroundingStatusValue(raw);
  const headline =
    statusValue === "supported"
      ? "Structurally valid"
      : statusValue === "failed"
        ? "Structurally invalid"
        : "Not assessable";
  return { headline, role: statusValue, sourceText: raw };
}

export function describeHistoricalDecision(
  result: Maybe<RemediationHistoricalDecision>,
): PolicyPresentation | GroundingUnavailable {
  if (!result.available) return { kind: "unavailable", reason: result.reason };
  return policyFrom("historical", result.value.blocked, result.value.reason, null);
}
