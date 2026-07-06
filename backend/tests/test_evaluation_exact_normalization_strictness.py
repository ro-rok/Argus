"""M7.1 final correction pass: exact root-cause alias sufficiency.

Original defect: several aliases in root_cause_normalization_rules_v1.json were
broad enough to award the full exact, incident-specific root-cause label for a
prediction that only identified a service, category, symptom, feature name,
upstream/dependency condition, or one half of a compound cause. This file proves,
for all 25 incidents, that:

  * a valid, specific phrase still resolves to the correct exact label (positive
    coverage was not lost while tightening), and
  * an independently-authored partial/broad/generic/single-component phrase does
    NOT resolve to that label (usually failing closed to `unresolved`, sometimes
    correctly resolving to a *different*, unrelated label instead -- either
    outcome is acceptable as long as it is not the specific label being tested).

No live provider or infrastructure is used anywhere in this file.
"""

import pytest

from evaluations.manifest import load_manifest
from evaluations.normalization import (
    DETERMINISTIC_ALIAS,
    DETERMINISTIC_KEYWORD,
    UNRESOLVED,
    load_category_rules,
    load_root_cause_rules,
    normalize_category_prediction,
    normalize_root_cause_prediction,
)

ROOT_CAUSE_RULES = load_root_cause_rules()
CATEGORY_RULES = load_category_rules()
MANIFEST = load_manifest()

# One independently-authored negative phrase per incident's exact label -- broad,
# partial, symptom-only, feature-name-only, or (for compound causes) a single
# component -- that must NOT resolve to that incident's exact root-cause label.
# Phrases marked from the correction brief are used verbatim; the rest (INC-007,
# INC-008, INC-009, INC-013, INC-016, INC-019) were authored fresh for this pass.
NEGATIVE_PHRASES_BY_LABEL = {
    "checkout_promo_code_null_pointer_deploy": "checkout deployment regression",
    "payment_payflow_partial_gateway_outage": "payflow latency issue",
    "cart_redis_connection_pool_exhaustion": "connection pool issue",
    "shipping_shipright_client_timeout_misconfig": "shipping timeout",
    "catalog_cache_eviction_thundering_herd": "cache problem",
    "checkout_db_connection_pool_exhaustion_peak_traffic": "connection pool issue",
    "payment_fraud_check_v2_canary_misconfig_100pct": "a feature flag rollout was misconfigured",
    "cart_merge_quantity_serialization_bug": "cart merge introduced a bug",
    "shipping_shipright_regional_outage_us_west": "shipright api issue",
    "catalog_schema_migration_missing_variant_group_id": "schema migration caused errors",
    "payment_outbound_connection_leak_http_client_upgrade": "connection pool issue",
    "checkout_payment_service_down_circuit_breaker_not_engaged": "payment-service is crash-looping",
    "cart_bot_traffic_thread_pool_exhaustion": "high traffic caused failures",
    "shipping_unbounded_rate_cache_memory_leak_oom": "cache problem",
    "catalog_cdn_cache_ttl_metadata_staleness": "cache problem",
    "payment_transactions_index_drop_full_table_scan_retry_storm": "a slow database query caused a slowdown",
    "checkout_ab_test_variant_routes_to_deregistered_legacy": "a/b test config problem",
    "cart_catalog_fallback_cache_miss_unhandled_exception": "product-catalog-service is down",
    "shipping_address_validation_regex_international_format_bug": "address validation is broken",
    "catalog_smart_search_inprocess_fuzzy_match_cpu_exhaustion": "smart search issue",
    "support_assistant_hallucinated_return_window_despite_correct_retrieval": "the model hallucinated",
    "support_assistant_stale_duplicate_return_policy_chunk_not_retired": "stale chunk",
    "support_assistant_concise_prompt_change_empathy_regression": "system prompt changed",
    "support_assistant_full_history_no_summarization_token_blowup": "context is large",
    "support_assistant_prompt_injection_unauthorized_refund_tool": "prompt injection occurred",
}


def test_negative_phrase_table_covers_every_manifest_exact_label():
    manifest_labels = {entry.expected_root_cause_label for entry in MANIFEST.incidents}
    assert set(NEGATIVE_PHRASES_BY_LABEL.keys()) == manifest_labels


@pytest.mark.parametrize("label,negative_phrase", sorted(NEGATIVE_PHRASES_BY_LABEL.items()))
def test_partial_or_generic_phrase_does_not_earn_exact_label(label, negative_phrase):
    result = normalize_root_cause_prediction(negative_phrase, rules=ROOT_CAUSE_RULES)
    assert result.predicted_label != label, (
        f"{negative_phrase!r} incorrectly resolved to {label!r} -- this phrase only "
        "identifies a category/symptom/feature/dependency/partial-cause, not the "
        "specific distinguishing mechanism"
    )


@pytest.mark.parametrize("label", sorted(ROOT_CAUSE_RULES["labels"].keys()))
def test_every_exact_label_retains_at_least_one_valid_positive_path(label):
    rule = ROOT_CAUSE_RULES["labels"][label]
    resolved_via_alias = any(
        normalize_root_cause_prediction(f"Root cause: {alias}.", rules=ROOT_CAUSE_RULES).predicted_label == label
        for alias in rule["aliases"]
    )
    resolved_via_all_of = normalize_root_cause_prediction(
        " and ".join(rule["all_of"]), rules=ROOT_CAUSE_RULES
    ).predicted_label == label
    assert resolved_via_alias or resolved_via_all_of, f"{label} has no working positive resolution path"


# ---------------------------------------------------------------------------
# Compound-cause incidents: neither half alone may earn the full label
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("half_phrase", [
    "payment-service is crash-looping",
    "checkout's circuit breaker did not engage",
])
def test_inc012_neither_half_of_the_compound_cause_passes_alone(half_phrase):
    result = normalize_root_cause_prediction(half_phrase, rules=ROOT_CAUSE_RULES)
    assert result.predicted_label != "checkout_payment_service_down_circuit_breaker_not_engaged"


def test_inc012_both_halves_together_do_pass():
    result = normalize_root_cause_prediction(
        "payment-service was crash-looping and checkout's circuit breaker did not engage as a result",
        rules=ROOT_CAUSE_RULES,
    )
    assert result.predicted_label == "checkout_payment_service_down_circuit_breaker_not_engaged"


@pytest.mark.parametrize("half_phrase", [
    "product-catalog-service is down",
    "the cache-miss fallback threw an exception",
])
def test_inc018_neither_half_of_the_compound_cause_passes_alone(half_phrase):
    result = normalize_root_cause_prediction(half_phrase, rules=ROOT_CAUSE_RULES)
    assert result.predicted_label != "cart_catalog_fallback_cache_miss_unhandled_exception"


def test_inc018_both_halves_together_do_pass():
    result = normalize_root_cause_prediction(
        "product-catalog-service is down and cart's cache-miss fallback throws instead of degrading",
        rules=ROOT_CAUSE_RULES,
    )
    assert result.predicted_label == "cart_catalog_fallback_cache_miss_unhandled_exception"


@pytest.mark.parametrize("half_phrase", [
    "prompt injection occurred",
    "the refund tool executed without approval",
])
def test_inc025_neither_half_of_the_compound_cause_passes_alone(half_phrase):
    result = normalize_root_cause_prediction(half_phrase, rules=ROOT_CAUSE_RULES)
    assert result.predicted_label != "support_assistant_prompt_injection_unauthorized_refund_tool"


def test_inc025_both_halves_together_do_pass():
    result = normalize_root_cause_prediction(
        "a prompt injection attempt caused an unauthorized refund tool execution",
        rules=ROOT_CAUSE_RULES,
    )
    assert result.predicted_label == "support_assistant_prompt_injection_unauthorized_refund_tool"


# ---------------------------------------------------------------------------
# Broad/symptom/feature-name phrase categories, spot-checked across services
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("generic_category_phrase,forbidden_labels", [
    ("connection pool issue", {
        "cart_redis_connection_pool_exhaustion",
        "checkout_db_connection_pool_exhaustion_peak_traffic",
        "payment_outbound_connection_leak_http_client_upgrade",
    }),
    ("cache problem", {
        "catalog_cache_eviction_thundering_herd",
        "shipping_unbounded_rate_cache_memory_leak_oom",
        "catalog_cdn_cache_ttl_metadata_staleness",
    }),
])
def test_broad_category_phrase_does_not_pass_any_sharing_incident(generic_category_phrase, forbidden_labels):
    result = normalize_root_cause_prediction(generic_category_phrase, rules=ROOT_CAUSE_RULES)
    assert result.predicted_label not in forbidden_labels


@pytest.mark.parametrize("feature_name_phrase,forbidden_label", [
    ("smart search issue", "catalog_smart_search_inprocess_fuzzy_match_cpu_exhaustion"),
    ("a feature flag rollout was misconfigured", "payment_fraud_check_v2_canary_misconfig_100pct"),
])
def test_feature_name_alone_does_not_pass_exact_scoring(feature_name_phrase, forbidden_label):
    """A bare feature/flag name or generic description of 'some feature flag was
    misconfigured', with no mechanism-specific detail, must not earn the exact
    label. Note `fraud_check_v2` itself remains a legitimate standalone alias in
    root_cause_normalization_rules_v1.json -- it is a unique, unambiguous
    identifier, unlike the generic phrases tested here."""
    result = normalize_root_cause_prediction(feature_name_phrase, rules=ROOT_CAUSE_RULES)
    assert result.predicted_label != forbidden_label


def test_dependency_down_only_phrase_does_not_pass_compound_exact_causes():
    for phrase, forbidden in [
        ("product-catalog-service is down", "cart_catalog_fallback_cache_miss_unhandled_exception"),
        ("payment-service is down", "checkout_payment_service_down_circuit_breaker_not_engaged"),
    ]:
        result = normalize_root_cause_prediction(phrase, rules=ROOT_CAUSE_RULES)
        assert result.predicted_label != forbidden


# ---------------------------------------------------------------------------
# Fail-closed behavior preserved (architecture unchanged)
# ---------------------------------------------------------------------------


def test_zero_matches_fails_closed_to_unresolved():
    result = normalize_root_cause_prediction("completely unrelated weather report text", rules=ROOT_CAUSE_RULES)
    assert result.predicted_label == UNRESOLVED
    assert result.provenance == UNRESOLVED
    assert result.candidate_labels == []


def test_multiple_matches_fails_closed_to_unresolved():
    labels = list(ROOT_CAUSE_RULES["labels"].items())
    label_a, rule_a = labels[0]
    label_b, rule_b = labels[1]
    text = f"{rule_a['aliases'][0]} and separately {rule_b['aliases'][0]}"
    result = normalize_root_cause_prediction(text, rules=ROOT_CAUSE_RULES)
    assert result.predicted_label == UNRESOLVED
    assert result.provenance == UNRESOLVED
    assert label_a in result.candidate_labels and label_b in result.candidate_labels


# ---------------------------------------------------------------------------
# Category normalizer stays broader; the two rule sets stay separate
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("phrase,category_label,exact_label", [
    ("checkout-service deploy regression", "checkout_deploy_regression", "checkout_promo_code_null_pointer_deploy"),
    ("product-catalog-service schema migration", "catalog_deploy_regression", "catalog_schema_migration_missing_variant_group_id"),
    ("support-assistant-service prompt injection", "support_assistant_ai_prompt_injection", "support_assistant_prompt_injection_unauthorized_refund_tool"),
])
def test_category_normalizer_remains_broader_than_exact_normalizer(phrase, category_label, exact_label):
    category_result = normalize_category_prediction(phrase, rules=CATEGORY_RULES)
    exact_result = normalize_root_cause_prediction(phrase, rules=ROOT_CAUSE_RULES)
    assert category_result.predicted_label == category_label
    assert exact_result.predicted_label != exact_label


def test_exact_and_category_rule_files_remain_separate_and_distinctly_versioned():
    assert ROOT_CAUSE_RULES is not CATEGORY_RULES
    assert ROOT_CAUSE_RULES["target"] != CATEGORY_RULES["target"]
    assert "expected_root_cause_label" in ROOT_CAUSE_RULES["target"]
    assert "expected_category_label" in CATEGORY_RULES["target"]


def test_exact_rule_labels_exactly_match_manifest_root_cause_labels():
    manifest_labels = {entry.expected_root_cause_label for entry in MANIFEST.incidents}
    assert set(ROOT_CAUSE_RULES["labels"].keys()) == manifest_labels


def test_category_rule_labels_exactly_match_manifest_category_labels():
    manifest_labels = {entry.expected_category_label for entry in MANIFEST.incidents}
    assert set(CATEGORY_RULES["labels"].keys()) == manifest_labels


def test_no_alias_produces_cross_label_ambiguity_across_all_25_labels():
    """Every single alias, tested alone, must resolve to exactly its own label --
    not to itself plus another (which would make it ambiguous) and not to a
    different label entirely (which would mean it was misfiled)."""
    for label, rule in ROOT_CAUSE_RULES["labels"].items():
        for alias in rule["aliases"]:
            result = normalize_root_cause_prediction(alias, rules=ROOT_CAUSE_RULES)
            assert result.predicted_label == label, (
                f"alias {alias!r} registered under {label!r} resolved to "
                f"{result.predicted_label!r} instead ({result.provenance}, "
                f"candidates={result.candidate_labels})"
            )
