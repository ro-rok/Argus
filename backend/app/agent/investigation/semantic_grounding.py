"""M9.7: ARGUS_CAUSAL_GROUNDING_V3 -- bounded semantic claim-evidence
entailment validation.

Motivation (see docs/ARGUS_LIMITATIONS_AND_ENGINEERING_DECISIONS.md #2 and
backend/evaluations/chaos/forensics/REAL-INC-001/REAL-INC-005): the existing
`ARGUS_CAUSAL_GROUNDING_V2` contract (`causal_grounding.py`, completely
unmodified by this module) only proves that a populated causal assertion
cites a structurally valid `supports` evidence ID -- it never checks that
the cited evidence's CONTENT actually entails the asserted value.
REAL-INC-001's `failure_mechanism` ("Payment dependency timeout") cited an
unrelated checkout-service promo-code deploy; REAL-INC-005's
`failure_mechanism` ("Cache Layer Failure / Thundering Herd") cited a
`search_logs` call that matched zero log lines. Both passed V2 grounding.

Three distinct properties, never conflated by this module or its callers:
  1. Structural citation validity (`ARGUS_CAUSAL_GROUNDING_V2`,
     `causal_grounding.py`) -- does a cited evidence_id exist, belong to
     this incident, and carry relationship="supports"? Read-only reused
     here via `causal_grounding.validate_causal_grounding_v3()`, exactly
     like `evaluations.causal_adapter` already reuses it -- never
     re-derived independently.
  2. Semantic support (`ARGUS_CAUSAL_GROUNDING_V3`, THIS module) -- does the
     CONTENT of that cited evidence actually support the asserted value?
  3. Causal correctness (`evaluations.chaos.scorer_v3`, untouched by this
     milestone) -- is the asserted value actually the real root cause, per
     frozen scenario ground truth?
This module answers ONLY (2). It never imports `evaluations.*` or the
`chaos` package, and never receives an expected/ground-truth value as an
argument -- see `backend/tests/test_semantic_grounding_anti_circularity.py`.

Design (Phase C/D of the M9.7 spec)
------------------------------------
For each populated V3 primary field with at least one structurally valid
`supports` reference, every cited `supports` evidence ID is first run
through a purely deterministic evidence-shape guard
(`apply_deterministic_guard`): a failed tool call or a query-contract
rejection never reaches a provider and therefore cannot positively OR
negatively speak to any claim -- resolved immediately as "no observation
happened", no LLM call needed. A `search_logs` call with `match_count == 0`
is NOT resolved deterministically (the module docstring's own worked
example: zero matches can genuinely support an explicitly negative
assertion, e.g. "no cache-error logs were observed" -- polarity depends on
reading the assertion's own wording, which requires the semantic judge).
Only evidence unresolved by a deterministic guard is sent to the bounded
per-assertion semantic judge (`semantic_judge.call_semantic_judge`).

Status semantics (exact, bounded set -- never collapsed to a single
`unsupported` bucket)
-----------------------------------------------------------------------
  supported            -- at least one cited `supports` evidence item's
                           content was found (deterministically or by the
                           judge) to actually entail the assertion value.
  contradicted          -- no cited evidence supports the assertion, and at
                           least one cited item's content (or an explicit
                           model-declared `contradicts` reference on this
                           same field) actively negates it.
  unsupported           -- at least one cited evidence item was genuinely
                           observed/read (by a guard or the judge) and does
                           NOT establish the assertion, and nothing above
                           applies. The evidence exists and was assessed; it
                           just does not entail the claim.
  insufficient_evidence -- every cited `supports` reference resolved, via a
                           deterministic guard, to "no observation was ever
                           made" (a failed tool call or a rejected query) --
                           there is no content to assess, positive or
                           negative.
  not_assessable        -- this validator itself could not reach a
                           conclusion: the underlying structural grounding
                           already failed (nothing to semantically assess),
                           cited evidence content could not be found in this
                           incident's own inventory, or the semantic judge
                           call failed/degraded after its bounded retry. A
                           `not_assessable` result is never treated as
                           positive support by any downstream policy.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.agent.investigation.causal_grounding import validate_causal_grounding_v3
from app.agent.investigation.causal_schemas import StructuredCausalHypothesisV3
from app.agent.investigation.evidence_identity import EvidenceIdSchema
from app.agent.investigation.semantic_judge import call_semantic_judge

SEMANTIC_GROUNDING_CONTRACT_VERSION = "ARGUS_CAUSAL_GROUNDING_V3"

SemanticSupportStatus = Literal["supported", "unsupported", "contradicted", "insufficient_evidence", "not_assessable"]

# The V3 Causal Contract's primary field set (see causal_grounding._V3_PRIMARY_ASSERTION_FIELDS,
# not imported directly -- that name is private to its own module; this tuple is
# redefined here rather than reaching into another module's private symbol).
V3_SEMANTIC_PRIMARY_FIELDS = ("symptom_component", "root_cause_component", "failure_mechanism", "dependency_or_resource", "causal_consequence")

REASON_TOOL_EXECUTION_FAILED = "tool_execution_failed"
REASON_QUERY_REJECTED = "query_rejected_by_contract"
REASON_ZERO_MATCH_EVIDENCE = "zero_match_evidence"
REASON_EVIDENCE_CONTENT_UNAVAILABLE = "evidence_content_unavailable"
REASON_STRUCTURAL_GROUNDING_INVALID = "structural_grounding_invalid"
REASON_SEMANTIC_JUDGE_DISABLED = "semantic_judge_disabled"
REASON_SEMANTIC_JUDGE_UNAVAILABLE = "semantic_judge_unavailable"
REASON_MODEL_DECLARED_CONTRADICTION = "model_declared_contradiction"


class AssertionSemanticGroundingResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    assertion_field: str
    assertion_value: str
    cited_support_evidence_ids: list[str] = Field(default_factory=list)
    structural_validity: bool
    semantic_support_status: SemanticSupportStatus
    supported_evidence_ids: list[str] = Field(default_factory=list)
    unsupported_evidence_ids: list[str] = Field(default_factory=list)
    contradicting_evidence_ids: list[str] = Field(default_factory=list)
    reason_codes: list[str] = Field(default_factory=list)
    validator_provenance: str


class HypothesisSemanticGroundingResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    contract_version: str = SEMANTIC_GROUNDING_CONTRACT_VERSION
    incident_id: str
    assertions: list[AssertionSemanticGroundingResult] = Field(default_factory=list)
    deterministic_guard_evaluations: int = 0
    semantic_judge_calls: int = 0
    semantic_judge_model: str | None = None
    any_primary_unsupported_or_contradicted: bool = False
    any_primary_not_assessable: bool = False


# ---------------------------------------------------------------------------
# Evidence lookup -- normalizes tool-result and retrieved-context evidence
# into one shape the deterministic guards and the judge prompt builder can
# both consume, without either of them needing to know the two source
# shapes apart.
# ---------------------------------------------------------------------------

MAX_JUDGE_TEXT_CHARS = 1200


def _bound_text(text: str, limit: int = MAX_JUDGE_TEXT_CHARS) -> str:
    if len(text) <= limit:
        return text
    return text[:limit] + f"... [truncated, {len(text) - limit} more chars]"


class EvidenceRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    evidence_id: str
    kind: Literal["tool", "retrieval"]
    tool_name: str | None = None
    status: str | None = None
    match_count: int | None = None
    content: dict = Field(default_factory=dict)


def build_evidence_lookup(evidence: list[dict] | None, retrieved_chunks: list[dict] | None) -> dict[str, EvidenceRecord]:
    """Builds `evidence_id -> EvidenceRecord` from exactly this incident's
    own persisted `state["evidence"]`/`state["retrieved_chunks"]` -- no
    other source. Never reads anything from `evaluations.*`."""
    lookup: dict[str, EvidenceRecord] = {}
    for entry in evidence or []:
        evidence_id = entry.get("evidence_id")
        if not evidence_id:
            continue
        result = entry.get("result") if isinstance(entry.get("result"), dict) else {}
        match_count = result.get("match_count") if isinstance(result.get("match_count"), int) else None
        lookup[evidence_id] = EvidenceRecord(
            evidence_id=evidence_id, kind="tool", tool_name=entry.get("tool"), status=entry.get("status"),
            match_count=match_count, content=result,
        )
    for chunk in retrieved_chunks or []:
        evidence_id = chunk.get("evidence_id")
        if not evidence_id:
            continue
        lookup[evidence_id] = EvidenceRecord(
            evidence_id=evidence_id, kind="retrieval", content={"section": chunk.get("section"), "text": chunk.get("text")},
        )
    return lookup


def evidence_payload_for_judge(record: EvidenceRecord) -> dict:
    """The ONLY view of an evidence item the semantic judge ever sees --
    evidence_id + minimal structural metadata + bounded content. Never
    includes the incident's alert text, the free-text hypothesis, chaos
    scenario ground truth, or any evaluator-expected value (none of those
    are even reachable from an `EvidenceRecord`)."""
    if record.kind == "retrieval":
        return {
            "evidence_id": record.evidence_id,
            "source": "retrieved_runbook_context",
            "section": record.content.get("section"),
            "text": _bound_text(str(record.content.get("text") or "")),
        }
    payload = {
        "evidence_id": record.evidence_id,
        "source": "tool_result",
        "tool_name": record.tool_name,
        "status": record.status,
    }
    if record.tool_name == "search_logs":
        payload["service"] = record.content.get("service")
        payload["match_count"] = record.content.get("match_count")
        payload["log_lines"] = list(record.content.get("log_lines") or [])[:20]
        payload["query"] = record.content.get("query")
    elif record.tool_name == "query_metrics":
        payload["service"] = record.content.get("service")
        payload["metric"] = record.content.get("metric")
        payload["metric_semantic"] = record.content.get("metric_semantic")
        payload["current"] = record.content.get("current")
        payload["unit"] = record.content.get("unit")
    elif record.tool_name == "list_recent_deploys":
        payload["service"] = record.content.get("service")
        payload["deploys"] = record.content.get("deploys")
    else:
        payload["result"] = _bound_text(str(record.content))
    return payload


# ---------------------------------------------------------------------------
# Phase C: deterministic evidence-shape guards.
# ---------------------------------------------------------------------------


def apply_deterministic_guard(record: EvidenceRecord | None) -> tuple[SemanticSupportStatus | None, str | None]:
    """Returns `(status, reason_code)`.

    `status` is non-`None` only when the evidence's own structure makes the
    conclusion defensible without reading its content semantically:
      - missing/unavailable evidence content -> `not_assessable`
      - a failed tool invocation -> `insufficient_evidence` (nothing was
        ever observed; the tool never returned a usable result)
      - a query-contract-rejected call -> `insufficient_evidence` (the
        provider was never even invoked)

    `status is None` means "not resolved here -- route to the semantic
    judge" (a real, completed observation exists; only reading its content
    against the assertion's own wording can determine support/non-support/
    contradiction). A zero-match `search_logs` result is DELIBERATELY left
    unresolved here (status=None) with an informational reason code -- see
    the module docstring's polarity-alignment discussion; it must never be
    globally declared "useless" by structure alone."""
    if record is None:
        return "not_assessable", REASON_EVIDENCE_CONTENT_UNAVAILABLE
    if record.kind == "tool":
        if record.status == "tool_query_contract_rejected":
            return "insufficient_evidence", REASON_QUERY_REJECTED
        if record.status == "failed":
            return "insufficient_evidence", REASON_TOOL_EXECUTION_FAILED
        if record.tool_name == "search_logs" and record.match_count == 0:
            return None, REASON_ZERO_MATCH_EVIDENCE
    return None, None


# ---------------------------------------------------------------------------
# Phase D/E: orchestration + bounded semantic judge invocation.
# ---------------------------------------------------------------------------


def _structural_errors_for_field(field_name: str, structural_errors: list[str]) -> list[str]:
    prefix = f"{field_name}:"
    return [error for error in structural_errors if error.startswith(prefix)]


def validate_semantic_grounding_v3(
    hypothesis_v3: StructuredCausalHypothesisV3,
    *,
    evidence: list[dict] | None,
    retrieved_chunks: list[dict] | None,
    incident_id: str,
    available_evidence_ids: set[str],
    evidence_id_schema_version: EvidenceIdSchema,
    judge_enabled: bool = True,
) -> HypothesisSemanticGroundingResult:
    """The `ARGUS_CAUSAL_GROUNDING_V3` entry point. Takes ONLY the
    hypothesis being assessed and this incident's own evidence -- no
    expected/ground-truth value of any kind is an accepted argument (see
    the anti-circularity test). `judge_enabled=False` skips the semantic
    judge entirely (every unresolved pair becomes `not_assessable`,
    reason code `semantic_judge_disabled`) -- used by the historical V2-vs-V3
    replay comparison to isolate the deterministic-guard layer's own effect,
    and as a safe default for any caller that cannot afford a live call."""
    structural_errors = validate_causal_grounding_v3(
        hypothesis_v3, available_evidence_ids=available_evidence_ids, incident_id=incident_id,
        evidence_id_schema_version=evidence_id_schema_version,
    )
    lookup = build_evidence_lookup(evidence, retrieved_chunks)

    assertions: list[AssertionSemanticGroundingResult] = []
    guard_evaluations = 0
    judge_calls = 0
    judge_model_used: str | None = None

    for field_name in V3_SEMANTIC_PRIMARY_FIELDS:
        assertion = getattr(hypothesis_v3, field_name)
        if assertion is None or not assertion.value.strip():
            continue

        supports_ids = [ref.evidence_id for ref in assertion.evidence_references if ref.relationship == "supports"]
        model_declared_contradictions = [ref.evidence_id for ref in assertion.evidence_references if ref.relationship == "contradicts"]
        field_errors = _structural_errors_for_field(field_name, structural_errors)

        if field_errors or not supports_ids:
            assertions.append(AssertionSemanticGroundingResult(
                assertion_field=field_name, assertion_value=assertion.value, cited_support_evidence_ids=supports_ids,
                structural_validity=False, semantic_support_status="not_assessable",
                reason_codes=[REASON_STRUCTURAL_GROUNDING_INVALID], validator_provenance="structural_check_failed",
            ))
            continue

        supported: list[str] = []
        unsupported: list[str] = []
        contradicting: list[str] = list(model_declared_contradictions)
        reason_codes: list[str] = [f"{REASON_MODEL_DECLARED_CONTRADICTION}:{eid}" for eid in model_declared_contradictions]
        unresolved_ids: list[str] = []
        guard_insufficient_count = 0
        provenance_parts: list[str] = []

        for evidence_id in supports_ids:
            record = lookup.get(evidence_id)
            status, reason = apply_deterministic_guard(record)
            if reason:
                reason_codes.append(f"{reason}:{evidence_id}")
            if status is None:
                unresolved_ids.append(evidence_id)
                continue
            guard_evaluations += 1
            if status not in ("insufficient_evidence", "not_assessable"):
                raise AssertionError(f"unexpected deterministic guard status {status!r}")
            guard_insufficient_count += 1
            provenance_parts.append("deterministic_guard")

        judge_failed = False
        if unresolved_ids:
            if not judge_enabled:
                reason_codes.append(REASON_SEMANTIC_JUDGE_DISABLED)
                provenance_parts.append("semantic_judge_disabled")
            else:
                evidence_payload = [evidence_payload_for_judge(lookup[eid]) for eid in unresolved_ids if eid in lookup]
                missing_ids = [eid for eid in unresolved_ids if eid not in lookup]
                for eid in missing_ids:
                    reason_codes.append(f"{REASON_EVIDENCE_CONTENT_UNAVAILABLE}:{eid}")
                judge_output, judge_model = call_semantic_judge(
                    assertion_field=field_name, assertion_value=assertion.value, evidence_payload=evidence_payload,
                )
                judge_calls += 1
                if judge_output is None:
                    judge_failed = True
                    reason_codes.append(f"{REASON_SEMANTIC_JUDGE_UNAVAILABLE}:{judge_model}")
                    provenance_parts.append(f"semantic_judge_failed:{judge_model}")
                else:
                    judge_model_used = judge_model
                    provenance_parts.append(f"semantic_judge:{judge_model}")
                    resolvable = set(unresolved_ids)
                    supported.extend(eid for eid in judge_output.supported_evidence_ids if eid in resolvable)
                    unsupported.extend(eid for eid in judge_output.unsupported_evidence_ids if eid in resolvable)
                    contradicting.extend(eid for eid in judge_output.contradicting_evidence_ids if eid in resolvable and eid not in contradicting)
                    reason_codes.append(f"semantic_judge_reason:{judge_output.reason}")

        if contradicting and not supported:
            overall: SemanticSupportStatus = "contradicted"
        elif supported:
            overall = "supported"
        elif unsupported:
            overall = "unsupported"
        elif judge_failed:
            overall = "not_assessable"
        elif guard_insufficient_count == len(supports_ids):
            overall = "insufficient_evidence"
        else:
            overall = "not_assessable"

        assertions.append(AssertionSemanticGroundingResult(
            assertion_field=field_name, assertion_value=assertion.value, cited_support_evidence_ids=supports_ids,
            structural_validity=True, semantic_support_status=overall,
            supported_evidence_ids=supported, unsupported_evidence_ids=unsupported, contradicting_evidence_ids=contradicting,
            reason_codes=reason_codes, validator_provenance="+".join(dict.fromkeys(provenance_parts)) or "deterministic_guard",
        ))

    any_bad = any(a.semantic_support_status in ("unsupported", "contradicted") for a in assertions)
    any_na = any(a.semantic_support_status == "not_assessable" for a in assertions)

    return HypothesisSemanticGroundingResult(
        incident_id=incident_id, assertions=assertions, deterministic_guard_evaluations=guard_evaluations,
        semantic_judge_calls=judge_calls, semantic_judge_model=judge_model_used,
        any_primary_unsupported_or_contradicted=any_bad, any_primary_not_assessable=any_na,
    )
