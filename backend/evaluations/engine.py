"""M7.2 offline evaluation engine: ties `metrics.py` / `calibration_metrics.py`
/ `provenance.py` / `failure_taxonomy.py` together into one
`EvaluationRunSummary` (the frozen M7.1 typed model) plus a fully-typed
`EvaluationMetricsDetail` (M7.2 correction pass, Fix 2) carrying the complete
numerator/denominator/bin-level detail the M7.2 brief requires.

Pure and deterministic: takes an already-built list of `IncidentEvaluationRecord`
and returns a result. Does not run the production graph, call any provider, or
perform file/network I/O -- that is `artifacts.py`'s job, given this module's
output.

M7.2 correction pass, Fix 3 -- explicit run-mode identity
----------------------------------------------------------
Baseline status is no longer inferred from an arbitrary `evaluator_version`
string. `evaluate_records()` requires an explicit `run_mode`
(`evaluations.schemas.EvaluationRunMode`) and enforces the matching
evaluator-version invariant:

* `"offline_fixture"` -- `evaluator_version` must NOT be the reserved
  `RESERVED_BASELINE_EVALUATOR_VERSION` ("ARGUS_E2E_BASELINE_V1"). Always
  produces `is_baseline=False`, `baseline_locked=False`.
* `"live_baseline"` -- `evaluator_version` must be EXACTLY
  `RESERVED_BASELINE_EVALUATOR_VERSION`. Produces `is_baseline=True`, but
  `baseline_locked` is always `False` on the object this function returns --
  locking is deferred to `evaluations.artifacts.finalize_and_write_evaluation_run()`,
  which is the only code path that may set `baseline_locked=True`, and only
  once the immutable artifact commit actually succeeds.
* `"live_nonbaseline"` -- `evaluator_version` must NOT be the reserved
  version. Always `is_baseline=False`, `baseline_locked=False`.

`OFFLINE_FIXTURE_EVALUATOR_VERSION` is deliberately NOT the reserved baseline
identifier -- this pass never performs a live run.
"""

from dataclasses import dataclass

from evaluations import calibration_metrics, failure_taxonomy, metrics, provenance
from evaluations.metric_schemas import (
    ConsistencyViolationMetric,
    EvaluationMetricsDetail,
)
from evaluations.schemas import (
    RESERVED_BASELINE_EVALUATOR_VERSION,
    EvaluationRunMode,
    EvaluationRunSummary,
    IncidentEvaluationRecord,
    RunModeViolationError,
)
from evaluations.thresholds import HIGH_CONFIDENCE_THRESHOLD, HIGH_CONFIDENCE_THRESHOLD_SOURCE

OFFLINE_FIXTURE_EVALUATOR_VERSION = "ARGUS_E2E_OFFLINE_FIXTURE_V1"

assert OFFLINE_FIXTURE_EVALUATOR_VERSION != RESERVED_BASELINE_EVALUATOR_VERSION


@dataclass(frozen=True)
class EvaluationRunResult:
    summary: EvaluationRunSummary
    metrics_detail: EvaluationMetricsDetail
    scored_records: list[IncidentEvaluationRecord]  # input records with failure_categories populated


def _finalize_records(
    records: list[IncidentEvaluationRecord], *, evaluation_run_id: str, evaluator_version: str
) -> list[IncidentEvaluationRecord]:
    """Populates `failure_categories` and stamps this run's `evaluation_run_id`
    / `evaluator_version` onto every record. Stamping run identity here --
    rather than trusting it was already set correctly on each input record --
    is what lets `artifacts.write_evaluation_run()`'s cross-file identity
    check (M7.2 correction pass, Fix 1) be a meaningful guarantee instead of a
    footgun every caller has to remember to satisfy by hand."""
    return [
        r.model_copy(update={
            "failure_categories": failure_taxonomy.classify(r),
            "evaluation_run_id": evaluation_run_id,
            "evaluator_version": evaluator_version,
        })
        for r in records
    ]


def _validate_run_mode(run_mode: EvaluationRunMode, evaluator_version: str) -> tuple[bool, bool]:
    """Returns `(is_baseline, baseline_locked)` for the pre-persistence
    summary, or raises `RunModeViolationError`. `baseline_locked` is always
    `False` here regardless of mode -- see the module docstring."""
    if run_mode == "offline_fixture":
        if evaluator_version == RESERVED_BASELINE_EVALUATOR_VERSION:
            raise RunModeViolationError(
                f"run_mode='offline_fixture' may never use the reserved evaluator_version "
                f"{RESERVED_BASELINE_EVALUATOR_VERSION!r}"
            )
        return False, False
    if run_mode == "live_baseline":
        if evaluator_version != RESERVED_BASELINE_EVALUATOR_VERSION:
            raise RunModeViolationError(
                f"run_mode='live_baseline' requires evaluator_version == "
                f"{RESERVED_BASELINE_EVALUATOR_VERSION!r}, got {evaluator_version!r}"
            )
        return True, False
    if run_mode == "live_nonbaseline":
        if evaluator_version == RESERVED_BASELINE_EVALUATOR_VERSION:
            raise RunModeViolationError(
                f"run_mode='live_nonbaseline' may never use the reserved evaluator_version "
                f"{RESERVED_BASELINE_EVALUATOR_VERSION!r}"
            )
        return False, False
    raise RunModeViolationError(f"unknown run_mode {run_mode!r}")


def evaluate_records(
    records: list[IncidentEvaluationRecord],
    *,
    evaluator_version: str,
    evaluation_run_id: str,
    dataset_version: str,
    corpus_identifier: str,
    timestamp: str,
    run_mode: EvaluationRunMode,
) -> EvaluationRunResult:
    """Compute every M7.2 metric over `records` and assemble the frozen
    `EvaluationRunSummary` plus the fully-typed `EvaluationMetricsDetail`.

    `records` should already carry their normalization-derived fields (see
    `evaluations.scoring.score_hypothesis`) and their operational/confidence
    fields -- this function only aggregates, it does not itself normalize
    hypothesis text or invoke any node.

    Raises `RunModeViolationError` if `evaluator_version` does not match the
    invariant required by `run_mode` (Fix 3) -- this happens before any metric
    is computed.
    """
    is_baseline, baseline_locked = _validate_run_mode(run_mode, evaluator_version)

    computed_records = _finalize_records(
        records, evaluation_run_id=evaluation_run_id, evaluator_version=evaluator_version
    )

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

    # M7.2 final correction pass, Fix 3: built once and reused for both
    # `metrics_detail.service_breakdown`/`.category_breakdown` and
    # `EvaluationRunSummary.service_breakdown`/`.category_breakdown` below, so
    # the two copies are equal by construction -- `EvaluationRunSummary`'s own
    # validator re-proves this, but there is no reason to compute it twice.
    service_breakdown_payload = {k: v.as_dict() for k, v in service_bd.items()}
    category_breakdown_payload = {k: v.as_dict() for k, v in category_bd.items()} if category_bd is not None else None

    metrics_detail = EvaluationMetricsDetail(
        root_cause_hit_at_1=rc_hit.as_dict(),
        category_hit_at_1=cat_hit.as_dict(),
        retrieval_hit_at_2=retrieval_hit.as_dict(),
        evidence_sufficiency=evidence_suff.as_dict(),
        escalation=escalation.as_dict(),
        tool_success=tool_success.as_dict(),
        evidence_rounds=evidence_rounds.as_dict(),
        latency=latency.as_dict(),
        confidence_contract_violations=contract_violations,
        brier_score=brier,
        expected_calibration_error=ece.as_dict(),
        confidence_bands=[b.as_dict() for b in bands],
        selective_accuracy=[s.as_dict() for s in selective],
        confidently_wrong=conf_wrong.as_dict(),
        overconfident_failures=[f.as_dict() for f in overconfident],
        failure_taxonomy=taxonomy.as_dict(),
        evidence_reference_validity_rule=provenance.EVIDENCE_REFERENCE_VALIDITY_RULE,
        supported_contradicted_violations=[
            ConsistencyViolationMetric(incident_id=v.incident_id, reason=v.reason) for v in consistency_violations
        ],
        missing_evidence_summary=missing_evidence.as_dict(),
        service_breakdown=service_breakdown_payload,
        category_breakdown=category_breakdown_payload,
    )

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
        high_confidence_threshold=HIGH_CONFIDENCE_THRESHOLD,
        high_confidence_threshold_source=HIGH_CONFIDENCE_THRESHOLD_SOURCE,
        failure_category_counts=taxonomy.counts,
        service_breakdown=service_breakdown_payload,
        category_breakdown=category_breakdown_payload,
        evidence_reference_validity=evidence_ref_validity,
        numeric_provenance_completeness=numeric_provenance,
        is_baseline=is_baseline,
        baseline_locked=baseline_locked,
        metrics_detail=metrics_detail,
    )

    return EvaluationRunResult(summary=summary, metrics_detail=metrics_detail, scored_records=computed_records)
