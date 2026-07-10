"""M9.7 Phase G/H: the evaluation runner for the frozen semantic-grounding
case set. Builds a full V3 hypothesis per case (target field + deterministic
boilerplate filler for the other three required fields), runs the REAL,
unmodified `causal_grounding.validate_causal_grounding_v3()` (V2 structural)
and `semantic_grounding.validate_semantic_grounding_v3()` (V3 semantic)
against it, and reports per-case results plus aggregate metrics.

This is the ONLY place in the M9.7 deliverables that imports
`evaluations.semantic_grounding.cases` alongside production grounding code
-- the production modules (`semantic_grounding.py`/`semantic_judge.py`)
never import this package or anything under `evaluations.*` (see
test_semantic_grounding_anti_circularity.py). Running this script performs
real live semantic-judge provider calls (OpenAI) for every case whose
evidence is not resolved by a deterministic guard -- see
`docs/progress-notes.md`'s M9.7 entry for the measured cost/latency.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from app.agent.investigation.causal_grounding import validate_causal_grounding_v3
from app.agent.investigation.causal_schemas import CausalAssertion, EvidenceReference, StructuredCausalHypothesisV3
from app.agent.investigation.evidence_identity import EVIDENCE_ID_SCHEMA_V2
from app.agent.investigation.semantic_grounding import validate_semantic_grounding_v3
from evaluations.semantic_grounding.cases import FROZEN_CASES, boilerplate_hypothesis_fields
from evaluations.semantic_grounding.schemas import CaseResult, ConfusionCell, EvaluationSummary, FrozenCase

REPO_ROOT = Path(__file__).resolve().parents[3]
RUNS_DIR = Path(__file__).resolve().parent / "runs"


def _build_hypothesis(case: FrozenCase) -> StructuredCausalHypothesisV3:
    fields = boilerplate_hypothesis_fields(case.incident_id, skip_field=case.assertion_field)
    refs = [EvidenceReference(evidence_id=eid, relationship="supports", rationale="under test") for eid in case.supports_evidence_ids]
    refs += [EvidenceReference(evidence_id=eid, relationship="contradicts", rationale="under test") for eid in case.contradicts_evidence_ids]
    fields[case.assertion_field] = CausalAssertion(value=case.assertion_value, evidence_references=refs)
    return StructuredCausalHypothesisV3(**{k: CausalAssertion(**v) if isinstance(v, dict) else v for k, v in fields.items()})


def _available_evidence_ids(case: FrozenCase) -> set[str]:
    ids = {e["evidence_id"] for e in case.evidence} | {c["evidence_id"] for c in case.retrieved_chunks}
    ids.add(f"incident:{case.incident_id}:tool:query_metrics:obs-999")  # boilerplate filler ID, see cases._boilerplate_evidence
    return ids


def run_case(case: FrozenCase, *, judge_enabled: bool = True) -> CaseResult:
    hypothesis = _build_hypothesis(case)
    available_ids = _available_evidence_ids(case)

    v2_errors = validate_causal_grounding_v3(
        hypothesis, available_evidence_ids=available_ids, incident_id=case.incident_id, evidence_id_schema_version=EVIDENCE_ID_SCHEMA_V2,
    )
    field_prefix = f"{case.assertion_field}:"
    v2_result = "structurally_invalid" if any(error.startswith(field_prefix) for error in v2_errors) else "grounded"

    v3_result = validate_semantic_grounding_v3(
        hypothesis, evidence=case.evidence, retrieved_chunks=case.retrieved_chunks, incident_id=case.incident_id,
        available_evidence_ids=available_ids, evidence_id_schema_version=EVIDENCE_ID_SCHEMA_V2, judge_enabled=judge_enabled,
    )
    target = next(a for a in v3_result.assertions if a.assertion_field == case.assertion_field)

    return CaseResult(
        case_id=case.case_id, category=case.category, assertion_field=case.assertion_field, assertion_value=case.assertion_value,
        expected_result=case.expected_semantic_support_status, v2_result=v2_result, v3_result=target.semantic_support_status,
        v3_matches_expected=target.semantic_support_status == case.expected_semantic_support_status,
        deterministic_guard_applied="deterministic_guard" in target.validator_provenance,
        semantic_judge_called="semantic_judge:" in target.validator_provenance,
        validator_model=v3_result.semantic_judge_model, reason_codes=target.reason_codes,
    )


def run_all(*, judge_enabled: bool = True) -> list[CaseResult]:
    return [run_case(case, judge_enabled=judge_enabled) for case in FROZEN_CASES]


def compute_summary(results: list[CaseResult]) -> EvaluationSummary:
    total = len(results)
    correct = sum(1 for r in results if r.v3_matches_expected)

    non_supported_expected = [r for r in results if r.expected_result != "supported"]
    false_supports = [r for r in non_supported_expected if r.v3_result == "supported"]

    supported_expected = [r for r in results if r.expected_result == "supported"]
    false_rejections = [r for r in supported_expected if r.v3_result != "supported"]

    contradicted_expected = [r for r in results if r.expected_result == "contradicted"]
    contradiction_correct = sum(1 for r in contradicted_expected if r.v3_result == "contradicted")

    guard_used = sum(1 for r in results if r.deterministic_guard_applied)
    judge_used = sum(1 for r in results if r.semantic_judge_called)

    confusion: dict[tuple[str, str], int] = {}
    for r in results:
        key = (r.expected_result, r.v3_result)
        confusion[key] = confusion.get(key, 0) + 1

    judge_models = {r.validator_model for r in results if r.validator_model}

    return EvaluationSummary(
        case_count=total,
        overall_accuracy=correct / total if total else 0.0,
        false_support_rate=len(false_supports) / len(non_supported_expected) if non_supported_expected else 0.0,
        false_support_count=len(false_supports),
        false_rejection_rate=len(false_rejections) / len(supported_expected) if supported_expected else 0.0,
        false_rejection_count=len(false_rejections),
        contradiction_detection_accuracy=(contradiction_correct / len(contradicted_expected)) if contradicted_expected else None,
        contradiction_assessable_count=len(contradicted_expected),
        deterministic_guard_coverage=guard_used / total if total else 0.0,
        semantic_judge_invocation_rate=judge_used / total if total else 0.0,
        confusion_matrix=[ConfusionCell(expected=exp, actual=act, count=count) for (exp, act), count in sorted(confusion.items())],
        judge_model_id=sorted(judge_models)[0] if len(judge_models) == 1 else (", ".join(sorted(judge_models)) or None),
    )


def build_v2_vs_v3_comparison(results: list[CaseResult]) -> list[dict]:
    return [
        {
            "case_id": r.case_id,
            "assertion_field": r.assertion_field,
            "v2_result": r.v2_result,
            "v3_result": r.v3_result,
            "expected_result": r.expected_result,
            "deterministic_guard_applied": r.deterministic_guard_applied,
            "semantic_judge_called": r.semantic_judge_called,
            "validator_model": r.validator_model,
            "reason_codes": r.reason_codes,
        }
        for r in results
    ]


def persist_run(results: list[CaseResult], summary: EvaluationSummary, run_id: str) -> Path:
    run_dir = RUNS_DIR / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "case_results.json").write_text(
        json.dumps([r.model_dump(mode="json") for r in results], indent=2, sort_keys=True) + "\n", encoding="utf-8",
    )
    (run_dir / "summary.json").write_text(json.dumps(summary.model_dump(mode="json"), indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (run_dir / "v2_vs_v3_comparison.json").write_text(
        json.dumps({"generated_at_utc": datetime.now(timezone.utc).isoformat(), "cases": build_v2_vs_v3_comparison(results)}, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return run_dir
