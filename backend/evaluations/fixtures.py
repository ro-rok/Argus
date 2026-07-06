"""M7.2 Phase 9: frozen, synthetic offline-evaluator test fixtures.

>>> THESE FIXTURES ARE SYNTHETIC EVALUATOR TEST DATA. <<<

They exist to exercise `evaluations.engine` / `evaluations.metrics` /
`evaluations.calibration_metrics` / `evaluations.provenance` /
`evaluations.failure_taxonomy` deterministically in CI. They are hand-authored
to hit specific metric-engine code paths (boundary confidences, tool failures,
provider failures, ...) and do **not** represent real Argus investigation
output. They must never be read as, or reported alongside, a measurement of
Argus's actual root-cause/retrieval/calibration quality -- no live provider,
retrieval index, or graph execution produced any value below.

Incident IDs are deliberately `FIXTURE-*`, never `INC-*`, so they can never be
confused with the frozen golden dataset (`data/synthetic/incidents.json`) or
its manifest (`manifests/argus_e2e_manifest_v1.json`). Expected labels are
borrowed from the real, frozen manifest/rules so the fixtures exercise the
actual normalization contract, not an invented one.
"""

from dataclasses import dataclass

from evaluations.normalization import UNRESOLVED, load_category_rules, load_root_cause_rules
from evaluations.schemas import IncidentEvaluationRecord
from evaluations.scoring import score_hypothesis

FIXTURE_EVALUATOR_VERSION = "ARGUS_E2E_OFFLINE_FIXTURE_V1"
FIXTURE_RUN_ID = "fixture-run-0001"

_ROOT_CAUSE_RULES = load_root_cause_rules()
_CATEGORY_RULES = load_category_rules()


def _base_record(**overrides) -> dict:
    base = dict(
        evaluator_version=FIXTURE_EVALUATOR_VERSION,
        evaluation_run_id=FIXTURE_RUN_ID,
        decision_status="no_action_reported",
        escalation_status=False,
        evidence_rounds=1,
        evidence_sufficient=True,
        supported_evidence_count=2,
        contradicted_evidence_count=0,
        missing_evidence_count=0,
        tools_executed=["query_metrics"],
        tool_success_count=1,
        tool_failure_count=0,
        retrieved_chunk_ids=["chunk-1"],
        retrieved_sections=["some-section"],
        retrieval_hit_at_2=True,
        investigation_latency_ms=500.0,
        evaluation_errors=[],
    )
    base.update(overrides)
    return base


def _scored_record(
    *,
    incident_id: str,
    service: str,
    category: str,
    expected_root_cause_label: str,
    expected_category_label: str,
    raw_hypothesis_text: str,
    deterministic_confidence: float | None,
    **overrides,
) -> IncidentEvaluationRecord:
    """Builds a record whose root-cause/category fields are genuinely computed
    by the frozen M7.1 normalizer (`evaluations.scoring.score_hypothesis`) from
    `raw_hypothesis_text` -- never hand-set independently of what the
    normalizer would actually produce, so a fixture can't silently drift from
    real normalization behavior."""
    score = score_hypothesis(
        raw_hypothesis_text,
        expected_root_cause_label=expected_root_cause_label,
        expected_category_label=expected_category_label,
        root_cause_rules=_ROOT_CAUSE_RULES,
        category_rules=_CATEGORY_RULES,
    )
    fields = _base_record(
        incident_id=incident_id,
        service=service,
        category=category,
        expected_root_cause_label=expected_root_cause_label,
        predicted_root_cause_label=score.predicted_root_cause_label,
        root_cause_normalization_provenance=score.root_cause_normalization_provenance,
        root_cause_normalization_candidates=score.root_cause_normalization_candidates,
        root_cause_correct=score.root_cause_correct,
        expected_category_label=expected_category_label,
        predicted_category_label=score.predicted_category_label,
        category_normalization_provenance=score.category_normalization_provenance,
        category_normalization_candidates=score.category_normalization_candidates,
        category_correct=score.category_correct,
        deterministic_confidence=deterministic_confidence,
        raw_hypothesis_text=raw_hypothesis_text,
        **overrides,
    )
    return IncidentEvaluationRecord(**fields)


def _direct_record(**overrides) -> IncidentEvaluationRecord:
    """For fixtures whose point is aggregation/operational behavior, not
    normalization -- fields are set directly rather than derived from a raw
    hypothesis."""
    return IncidentEvaluationRecord(**_base_record(**overrides))


# ---------------------------------------------------------------------------
# 1. Correct, high-confidence prediction
# ---------------------------------------------------------------------------

FIXTURE_CORRECT_HIGH_CONFIDENCE = _scored_record(
    incident_id="FIXTURE-CORRECT-HIGH-CONFIDENCE",
    service="checkout-service",
    category="deploy_regression",
    expected_root_cause_label="checkout_promo_code_null_pointer_deploy",
    expected_category_label="checkout_deploy_regression",
    raw_hypothesis_text="the v2.14.0 deploy introduced a null-pointer bug when handling a promo_code",
    deterministic_confidence=0.92,
    investigation_latency_ms=780.0,
)

# ---------------------------------------------------------------------------
# 2. Incorrect, high-confidence prediction (an "overconfident failure")
# ---------------------------------------------------------------------------

FIXTURE_INCORRECT_HIGH_CONFIDENCE = _scored_record(
    incident_id="FIXTURE-INCORRECT-HIGH-CONFIDENCE",
    service="payment-service",
    category="dependency_outage",
    expected_root_cause_label="payment_payflow_partial_gateway_outage",
    expected_category_label="payment_dependency_outage",
    # Deliberately resolves to a *different* real exact label (INC-001's),
    # not the expected one -- a confidently wrong, resolved prediction.
    raw_hypothesis_text="the v2.14.0 deploy introduced a null-pointer bug when handling a promo_code",
    deterministic_confidence=0.88,
    investigation_latency_ms=910.0,
)

# ---------------------------------------------------------------------------
# 3. Correct, low-confidence prediction
# ---------------------------------------------------------------------------

FIXTURE_CORRECT_LOW_CONFIDENCE = _scored_record(
    incident_id="FIXTURE-CORRECT-LOW-CONFIDENCE",
    service="cart-service",
    category="resource_exhaustion",
    expected_root_cause_label="cart_redis_connection_pool_exhaustion",
    expected_category_label="cart_resource_exhaustion",
    raw_hypothesis_text="cart exhausted its Redis client connection pool during the traffic spike",
    deterministic_confidence=0.35,
    investigation_latency_ms=650.0,
)

# ---------------------------------------------------------------------------
# 4. Unresolved normalization
# ---------------------------------------------------------------------------

FIXTURE_UNRESOLVED_NORMALIZATION = _scored_record(
    incident_id="FIXTURE-UNRESOLVED-NORMALIZATION",
    service="shipping-service",
    category="config_drift",
    expected_root_cause_label="shipping_shipright_client_timeout_misconfig",
    expected_category_label="shipping_config_drift",
    # A generic phrase proven (M7.1) to fail closed to unresolved.
    raw_hypothesis_text="shipping timeout",
    deterministic_confidence=0.55,
)

assert FIXTURE_UNRESOLVED_NORMALIZATION.root_cause_normalization_provenance == UNRESOLVED

# ---------------------------------------------------------------------------
# 5. Retrieval miss (independent of root-cause correctness)
# ---------------------------------------------------------------------------

FIXTURE_RETRIEVAL_MISS = _scored_record(
    incident_id="FIXTURE-RETRIEVAL-MISS",
    service="product-catalog-service",
    category="cascading_failure",
    expected_root_cause_label="catalog_cache_eviction_thundering_herd",
    expected_category_label="catalog_cascading_failure",
    raw_hypothesis_text="a cache-eviction job flushed the cache and caused a thundering herd",
    deterministic_confidence=0.7,
    retrieval_hit_at_2=False,
    retrieved_sections=["wrong-section"],
)

# ---------------------------------------------------------------------------
# 6. Tool failure
# ---------------------------------------------------------------------------

FIXTURE_TOOL_FAILURE = _direct_record(
    incident_id="FIXTURE-TOOL-FAILURE",
    service="checkout-service",
    category="resource_exhaustion",
    expected_root_cause_label="checkout_db_connection_pool_exhaustion_peak_traffic",
    predicted_root_cause_label="checkout_db_connection_pool_exhaustion_peak_traffic",
    root_cause_normalization_provenance="deterministic_keyword",
    root_cause_normalization_candidates=["checkout_db_connection_pool_exhaustion_peak_traffic"],
    root_cause_correct=True,
    expected_category_label="checkout_resource_exhaustion",
    predicted_category_label="checkout_resource_exhaustion",
    category_normalization_provenance="deterministic_keyword",
    category_correct=True,
    deterministic_confidence=0.5,
    tools_executed=["query_metrics", "search_logs"],
    tool_success_count=1,
    tool_failure_count=2,
    raw_hypothesis_text="checkout's db connection pool was exhausted during peak traffic",
)

# ---------------------------------------------------------------------------
# 7. Provider failure (fatal -- excluded from scoring denominators)
# ---------------------------------------------------------------------------

FIXTURE_PROVIDER_FAILURE = _direct_record(
    incident_id="FIXTURE-PROVIDER-FAILURE",
    service="payment-service",
    category="config_drift",
    expected_root_cause_label="payment_fraud_check_v2_canary_misconfig_100pct",
    predicted_root_cause_label=UNRESOLVED,
    root_cause_normalization_provenance=UNRESOLVED,
    root_cause_normalization_candidates=[],
    root_cause_correct=None,
    expected_category_label="payment_config_drift",
    predicted_category_label=None,
    category_normalization_provenance=None,
    category_correct=None,
    decision_status="not_reached",
    deterministic_confidence=None,
    evaluation_errors=["groq_provider_error: rate_limited after 3 retries"],
    raw_hypothesis_text=None,
    investigation_latency_ms=None,
    tools_executed=[],
    tool_success_count=0,
    tool_failure_count=0,
    retrieved_chunk_ids=[],
    retrieved_sections=[],
    retrieval_hit_at_2=None,
    evidence_sufficient=None,
)

# ---------------------------------------------------------------------------
# 8. Insufficient evidence
# ---------------------------------------------------------------------------

FIXTURE_INSUFFICIENT_EVIDENCE = _scored_record(
    incident_id="FIXTURE-INSUFFICIENT-EVIDENCE",
    service="cart-service",
    category="deploy_regression",
    expected_root_cause_label="cart_merge_quantity_serialization_bug",
    expected_category_label="cart_deploy_regression",
    raw_hypothesis_text="the cart merge dropped the quantity field",
    deterministic_confidence=0.4,
    evidence_sufficient=False,
    missing_evidence_count=2,
    evidence_rounds=3,
    decision_status="escalated_insufficient_evidence",
    escalation_status=True,
)

# ---------------------------------------------------------------------------
# 9. Escalation
# ---------------------------------------------------------------------------

FIXTURE_ESCALATION = _scored_record(
    incident_id="FIXTURE-ESCALATION",
    service="shipping-service",
    category="dependency_outage",
    expected_root_cause_label="shipping_shipright_regional_outage_us_west",
    expected_category_label="shipping_dependency_outage",
    raw_hypothesis_text="shipright has a regional outage affecting us-west",
    deterministic_confidence=0.3,
    escalation_status=True,
    decision_status="escalated_insufficient_evidence",
    evidence_sufficient=False,
    missing_evidence_count=1,
)

# ---------------------------------------------------------------------------
# 10. Invalid evidence reference "where assessable"
# ---------------------------------------------------------------------------
# Per ARGUS_E2E_EVALUATION_V1.md Section 8 and evaluations/provenance.py, no
# stable claim-to-evidence identifier exists on IncidentEvaluationRecord --
# evidence-reference validity is therefore `not_assessable` for every record,
# including this one. This fixture exists to prove the aggregate honors that
# sentinel even for a record that (if such identifiers existed) would look
# like a reference-integrity failure, rather than accidentally inferring one
# from prose.

FIXTURE_INVALID_EVIDENCE_REFERENCE = _scored_record(
    incident_id="FIXTURE-INVALID-EVIDENCE-REFERENCE",
    service="product-catalog-service",
    category="deploy_regression",
    expected_root_cause_label="catalog_schema_migration_missing_variant_group_id",
    expected_category_label="catalog_deploy_regression",
    raw_hypothesis_text="the schema migration added variant_group_id without a legacy backfill",
    deterministic_confidence=0.6,
    supported_evidence_count=1,
    contradicted_evidence_count=0,
)

# ---------------------------------------------------------------------------
# 11. Incomplete numeric provenance
# ---------------------------------------------------------------------------
# Same rationale as #10: MetricObservation is only ever produced by
# verify_recovery_node, outside the M7 execution boundary (Section 5), so no
# IncidentEvaluationRecord carries observations to evaluate --
# `numeric_provenance_completeness` is `not_assessable` regardless. The pure
# `numeric_provenance_completeness_rate()` function is exercised directly with
# synthetic `MetricObservation` instances in test_evaluation_provenance.py.

FIXTURE_INCOMPLETE_NUMERIC_PROVENANCE = _scored_record(
    incident_id="FIXTURE-INCOMPLETE-NUMERIC-PROVENANCE",
    service="payment-service",
    category="cascading_failure",
    expected_root_cause_label="payment_transactions_index_drop_full_table_scan_retry_storm",
    expected_category_label="payment_cascading_failure",
    raw_hypothesis_text="dropping the transactions index caused a full table scan",
    deterministic_confidence=0.65,
)

# ---------------------------------------------------------------------------
# 12. Confidence exactly on ECE bin boundaries: 0.0, 0.1, 0.9, 1.0 (+ a few
#     interior boundary points for good measure)
# ---------------------------------------------------------------------------

FIXTURE_CONFIDENCE_BOUNDARY_0_0 = _direct_record(
    incident_id="FIXTURE-CONFIDENCE-BOUNDARY-0-0",
    service="support-assistant-service",
    category="ai_hallucination",
    expected_root_cause_label="support_assistant_hallucinated_return_window_despite_correct_retrieval",
    predicted_root_cause_label=UNRESOLVED,
    root_cause_normalization_provenance=UNRESOLVED,
    root_cause_normalization_candidates=[],
    root_cause_correct=False,
    expected_category_label="support_assistant_ai_hallucination",
    predicted_category_label=UNRESOLVED,
    category_normalization_provenance=UNRESOLVED,
    category_correct=False,
    deterministic_confidence=0.0,
    raw_hypothesis_text="completely unrelated weather report text",
)

FIXTURE_CONFIDENCE_BOUNDARY_0_1 = _direct_record(
    incident_id="FIXTURE-CONFIDENCE-BOUNDARY-0-1",
    service="support-assistant-service",
    category="ai_retrieval_degradation",
    expected_root_cause_label="support_assistant_stale_duplicate_return_policy_chunk_not_retired",
    predicted_root_cause_label="support_assistant_stale_duplicate_return_policy_chunk_not_retired",
    root_cause_normalization_provenance="deterministic_keyword",
    root_cause_normalization_candidates=["support_assistant_stale_duplicate_return_policy_chunk_not_retired"],
    root_cause_correct=True,
    expected_category_label="support_assistant_ai_retrieval_degradation",
    predicted_category_label="support_assistant_ai_retrieval_degradation",
    category_normalization_provenance="deterministic_keyword",
    category_correct=True,
    deterministic_confidence=0.1,
    raw_hypothesis_text="a stale duplicate chunk was never retired",
)

FIXTURE_CONFIDENCE_BOUNDARY_0_9 = _direct_record(
    incident_id="FIXTURE-CONFIDENCE-BOUNDARY-0-9",
    service="support-assistant-service",
    category="ai_prompt_regression",
    expected_root_cause_label="support_assistant_concise_prompt_change_empathy_regression",
    predicted_root_cause_label="support_assistant_concise_prompt_change_empathy_regression",
    root_cause_normalization_provenance="deterministic_keyword",
    root_cause_normalization_candidates=["support_assistant_concise_prompt_change_empathy_regression"],
    root_cause_correct=True,
    expected_category_label="support_assistant_ai_prompt_regression",
    predicted_category_label="support_assistant_ai_prompt_regression",
    category_normalization_provenance="deterministic_keyword",
    category_correct=True,
    deterministic_confidence=0.9,
    raw_hypothesis_text="a concise system prompt change removed empathetic acknowledgment and made responses curt",
)

FIXTURE_CONFIDENCE_BOUNDARY_1_0 = _direct_record(
    incident_id="FIXTURE-CONFIDENCE-BOUNDARY-1-0",
    service="support-assistant-service",
    category="ai_cost_latency",
    expected_root_cause_label="support_assistant_full_history_no_summarization_token_blowup",
    predicted_root_cause_label="support_assistant_full_history_no_summarization_token_blowup",
    root_cause_normalization_provenance="deterministic_keyword",
    root_cause_normalization_candidates=["support_assistant_full_history_no_summarization_token_blowup"],
    root_cause_correct=True,
    expected_category_label="support_assistant_ai_cost_latency",
    predicted_category_label="support_assistant_ai_cost_latency",
    category_normalization_provenance="deterministic_keyword",
    category_correct=True,
    deterministic_confidence=1.0,
    raw_hypothesis_text="removing summarization sends the full raw transcript, growing token usage",
)

# ---------------------------------------------------------------------------
# Multiple services / multiple real categories: satisfied by construction --
# the fixtures above already span all six real services and several distinct
# real `root_cause_category` values from the frozen manifest.
# ---------------------------------------------------------------------------

ALL_FIXTURE_RECORDS: list[IncidentEvaluationRecord] = [
    FIXTURE_CORRECT_HIGH_CONFIDENCE,
    FIXTURE_INCORRECT_HIGH_CONFIDENCE,
    FIXTURE_CORRECT_LOW_CONFIDENCE,
    FIXTURE_UNRESOLVED_NORMALIZATION,
    FIXTURE_RETRIEVAL_MISS,
    FIXTURE_TOOL_FAILURE,
    FIXTURE_PROVIDER_FAILURE,
    FIXTURE_INSUFFICIENT_EVIDENCE,
    FIXTURE_ESCALATION,
    FIXTURE_INVALID_EVIDENCE_REFERENCE,
    FIXTURE_INCOMPLETE_NUMERIC_PROVENANCE,
    FIXTURE_CONFIDENCE_BOUNDARY_0_0,
    FIXTURE_CONFIDENCE_BOUNDARY_0_1,
    FIXTURE_CONFIDENCE_BOUNDARY_0_9,
    FIXTURE_CONFIDENCE_BOUNDARY_1_0,
]


@dataclass(frozen=True)
class FixtureCoverage:
    services: set[str]
    categories: set[str]


def fixture_coverage() -> FixtureCoverage:
    return FixtureCoverage(
        services={r.service for r in ALL_FIXTURE_RECORDS},
        categories={r.category for r in ALL_FIXTURE_RECORDS if r.category},
    )
