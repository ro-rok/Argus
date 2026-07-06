"""M7.2 offline evaluation engine: ties `metrics.py` / `calibration_metrics.py`
/ `provenance.py` / `failure_taxonomy.py` together into one
`EvaluationRunSummary` (the frozen M7.1 typed model) plus a supplementary
`metrics_detail` dict carrying the full numerator/denominator/bin-level detail
the M7.2 brief requires.

Pure and deterministic: takes an already-built list of `IncidentEvaluationRecord`
and returns a result. Does not run the production graph, call any provider, or
perform file/network I/O -- that is `artifacts.py`'s job, given this module's
output.

`OFFLINE_FIXTURE_EVALUATOR_VERSION` is deliberately NOT `ARGUS_E2E_BASELINE_V1`
-- that identifier is reserved (see ARGUS_E2E_EVALUATION_V1.md Section 9) for
the first genuine live run against real provider output, which this pass does
not perform.
"""

from dataclasses import dataclass

from evaluations import calibration_metrics, failure_taxonomy, metrics, provenance
from evaluations.schemas import EvaluationRunSummary, IncidentEvaluationRecord
from evaluations.thresholds import HIGH_CONFIDENCE_THRESHOLD, HIGH_CONFIDENCE_THRESHOLD_SOURCE

OFFLINE_FIXTURE_EVALUATOR_VERSION = "ARGUS_E2E_OFFLINE_FIXTURE_V1"


@dataclass(frozen=True)
class EvaluationRunResult:
    summary: EvaluationRunSummary
    metrics_detail: dict
    scored_records: list[IncidentEvaluationRecord]  # input records with failure_categories populated


def _with_failure_categories(records: list[IncidentEvaluationRecord]) -> list[IncidentEvaluationRecord]:
    return [r.model_copy(update={"failure_categories": failure_taxonomy.classify(r)}) for r in records]


def evaluate_records(
    records: list[IncidentEvaluationRecord],
    *,
    evaluator_version: str,
    evaluation_run_id: str,
    dataset_version: str,
    corpus_identifier: str,
    timestamp: str,
) -> EvaluationRunResult:
    """Compute every M7.2 metric over `records` and assemble the frozen
    `EvaluationRunSummary` plus the richer `metrics_detail` breakdown.

    `records` should already carry their normalization-derived fields (see
    `evaluations.scoring.score_hypothesis`) and their operational/confidence
    fields -- this function only aggregates, it does not itself normalize
    hypothesis text or invoke any node.
    """
    computed_records = _with_failure_categories(records)

    scored = metrics.scored_records(computed_records)
    rc_hit = metrics.root_cause_hit_at_1(computed_records)
    cat_hit = metrics.category_hit_at_1(computed_records)
    retrieval_hit = metrics.retrieval_hit_at_2(computed_records)
    service_bd = metrics.service_breakdown(computed_records)
    category_bd = metrics.category_breakdown(computed_records)
    evidence_suff = metrics.evidence_sufficiency_rate(computed_records)
    escalation = metrics.escalation_rate(computed_records)
    tool_success = metrics.tool_success_rate(computed_records)
    evidence_rounds = metrics.evidence_round_stats(computed_records)
    latency = metrics.latency_percentiles(computed_records)

    pairs = calibration_metrics.calibration_pairs(computed_records)
    contract_violations = calibration_metrics.confidence_contract_violations(computed_records)
    brier = calibration_metrics.brier_score(pairs)
    ece = calibration_metrics.expected_calibration_error(pairs)
    bands = calibration_metrics.confidence_bands(pairs)
    selective = calibration_metrics.selective_accuracy(pairs)
    conf_wrong = calibration_metrics.confidently_wrong(pairs)
    overconfident = calibration_metrics.overconfident_failures(computed_records)

    taxonomy = failure_taxonomy.aggregate_failure_taxonomy(computed_records)
    consistency_violations = provenance.supported_contradicted_consistency(computed_records)
    missing_evidence = provenance.missing_evidence_summary(computed_records)
    evidence_ref_validity = provenance.evidence_reference_validity(computed_records)
    numeric_provenance = provenance.aggregate_numeric_provenance_completeness(computed_records)

    metrics_detail = {
        "root_cause_hit_at_1": rc_hit.as_dict(),
        "category_hit_at_1": cat_hit.as_dict(),
        "retrieval_hit_at_2": retrieval_hit.as_dict(),
        "evidence_sufficiency": evidence_suff.as_dict(),
        "escalation": escalation.as_dict(),
        "tool_success": tool_success.as_dict(),
        "evidence_rounds": evidence_rounds.as_dict(),
        "latency": latency.as_dict(),
        "confidence_contract_violations": contract_violations,
        "brier_score": brier,
        "expected_calibration_error": ece.as_dict(),
        "confidence_bands": [b.as_dict() for b in bands],
        "selective_accuracy": [s.as_dict() for s in selective],
        "confidently_wrong": conf_wrong.as_dict(),
        "overconfident_failures": [f.as_dict() for f in overconfident],
        "failure_taxonomy": taxonomy.as_dict(),
        "evidence_reference_validity_rule": provenance.EVIDENCE_REFERENCE_VALIDITY_RULE,
        "supported_contradicted_violations": [v.__dict__ for v in consistency_violations],
        "missing_evidence_summary": missing_evidence.as_dict(),
    }

    summary = EvaluationRunSummary(
        evaluator_version=evaluator_version,
        evaluation_run_id=evaluation_run_id,
        timestamp=timestamp,
        dataset_version=dataset_version,
        corpus_identifier=corpus_identifier,
        incident_count=len(computed_records),
        scored_incident_count=len(scored),
        evaluation_error_count=len(computed_records) - len(scored),
        root_cause_hit_at_1=rc_hit.rate,
        category_hit_at_1=cat_hit.rate,
        retrieval_hit_at_2=retrieval_hit.rate,
        evidence_sufficiency_rate=evidence_suff.rate,
        escalation_rate=escalation.rate,
        confidently_wrong_rate=conf_wrong.confidently_wrong_among_scored["rate"],
        high_confidence_error_rate=conf_wrong.wrong_among_high_confidence["rate"],
        tool_success_rate=tool_success.rate,
        average_evidence_rounds=evidence_rounds.average,
        median_evidence_rounds=evidence_rounds.median,
        maximum_evidence_rounds=evidence_rounds.maximum,
        p50_latency_ms=latency.p50_ms,
        p95_latency_ms=latency.p95_ms,
        brier_score=brier,
        expected_calibration_error=ece.ece,
        confidence_band_results={"bands": [b.as_dict() for b in bands]},
        selective_accuracy_results={"cutoffs": [s.as_dict() for s in selective]},
        high_confidence_threshold=HIGH_CONFIDENCE_THRESHOLD,
        high_confidence_threshold_source=HIGH_CONFIDENCE_THRESHOLD_SOURCE,
        failure_category_counts=taxonomy.counts,
        service_breakdown={k: v.as_dict() for k, v in service_bd.items()},
        category_breakdown={k: v.as_dict() for k, v in category_bd.items()} if category_bd is not None else None,
        evidence_reference_validity=evidence_ref_validity,
        numeric_provenance_completeness=numeric_provenance,
        is_baseline=False,
        baseline_locked=False,
        metrics_detail=metrics_detail,
    )

    return EvaluationRunResult(summary=summary, metrics_detail=metrics_detail, scored_records=computed_records)
