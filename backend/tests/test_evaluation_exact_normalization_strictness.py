"""M7.1 final mandatory concept-group correction pass: exact root-cause matching
architecture.

Original defect: `normalize_root_cause_prediction()` evaluated curated alias
phrases *before* the label's `all_of` keyword requirement, so a single retained
alias could resolve the full, incident-specific exact label even when that
alias expressed only one of several concepts required to distinguish the
incident's specific cause from its category, its symptoms, a neighboring
incident, an upstream/dependency condition, or one half of a compound cause.

This file proves the replacement architecture: every exact label now resolves
exclusively through `required_groups` (mandatory concept groups, AND across
groups, OR within a group). No alias, however specific-sounding, can bypass a
required group. For all 25 incidents this file proves:

  * a complete phrase satisfying every required group resolves to the label,
  * a partial/broad/generic/single-component phrase does NOT resolve to it, and
  * removing any one required group's concept from an otherwise-complete phrase
    makes that label stop matching (the key protection against future alias or
    group shortcuts).

No live provider or infrastructure is used anywhere in this file.
"""

import pytest

from evaluations.manifest import load_manifest
from evaluations.normalization import (
    DETERMINISTIC_KEYWORD,
    UNRESOLVED,
    load_category_rules,
    load_root_cause_rules,
    normalize_category_prediction,
    normalize_root_cause_prediction,
    validate_root_cause_rules,
)

ROOT_CAUSE_RULES = load_root_cause_rules()
CATEGORY_RULES = load_category_rules()
MANIFEST = load_manifest()
MANIFEST_ROOT_CAUSE_LABELS = {entry.expected_root_cause_label for entry in MANIFEST.incidents}

# One independently-authored negative phrase per incident's exact label -- broad,
# partial, symptom-only, feature-name-only, or (for compound causes) a single
# component -- that must NOT resolve to that incident's exact root-cause label.
NEGATIVE_PHRASES_BY_LABEL = {
    "checkout_promo_code_null_pointer_deploy": "checkout deployment regression",
    "payment_payflow_partial_gateway_outage": "payflow latency issue",
    "cart_redis_connection_pool_exhaustion": "redis client-side pool",
    "shipping_shipright_client_timeout_misconfig": "shipping timeout",
    "catalog_cache_eviction_thundering_herd": "cache problem",
    "checkout_db_connection_pool_exhaustion_peak_traffic": "connection pool issue",
    "payment_fraud_check_v2_canary_misconfig_100pct": "fraud_check_v2",
    "cart_merge_quantity_serialization_bug": "cart merge introduced a bug",
    "shipping_shipright_regional_outage_us_west": "shipright api issue",
    "catalog_schema_migration_missing_variant_group_id": "schema migration added variant_group_id",
    "payment_outbound_connection_leak_http_client_upgrade": "connection pool issue",
    "checkout_payment_service_down_circuit_breaker_not_engaged": "payment-service is crash-looping",
    "cart_bot_traffic_thread_pool_exhaustion": "health checks share the same thread pool",
    "shipping_unbounded_rate_cache_memory_leak_oom": "cache problem",
    "catalog_cdn_cache_ttl_metadata_staleness": "cache problem",
    "payment_transactions_index_drop_full_table_scan_retry_storm": "a slow database query caused a slowdown",
    "checkout_ab_test_variant_routes_to_deregistered_legacy": "checkout-flow-legacy",
    "cart_catalog_fallback_cache_miss_unhandled_exception": "product-catalog-service is down",
    "shipping_address_validation_regex_international_format_bug": "address validation is broken",
    "catalog_smart_search_inprocess_fuzzy_match_cpu_exhaustion": "smart search issue",
    "support_assistant_hallucinated_return_window_despite_correct_retrieval": "the model hallucinated",
    "support_assistant_stale_duplicate_return_policy_chunk_not_retired": "stale chunk",
    "support_assistant_concise_prompt_change_empathy_regression": "omits empathetic acknowledgment",
    "support_assistant_full_history_no_summarization_token_blowup": "context is large",
    "support_assistant_prompt_injection_unauthorized_refund_tool": "prompt injection occurred",
}

# One complete, hand-authored positive phrase per label, satisfying every
# required group at once. The eight from the correction brief's "Required
# examples" section are used verbatim; the rest were authored fresh for this
# pass, one matching phrase per required group.
POSITIVE_PHRASES_BY_LABEL = {
    "checkout_promo_code_null_pointer_deploy": "the v2.14.0 deploy introduced a null-pointer bug when handling a promo_code",
    "payment_payflow_partial_gateway_outage": "payflow is experiencing a partial outage",
    "cart_redis_connection_pool_exhaustion": "cart exhausted its Redis client connection pool during the traffic spike",
    "shipping_shipright_client_timeout_misconfig": "a config typo lowered shipping-service's client timeout to the ShipRight api",
    "catalog_cache_eviction_thundering_herd": "a cache-eviction job flushed the cache and caused a thundering herd",
    "checkout_db_connection_pool_exhaustion_peak_traffic": "checkout's db connection pool was exhausted during peak traffic",
    "payment_fraud_check_v2_canary_misconfig_100pct": "fraud_check_v2 canary was accidentally rolled out to 100 percent of traffic",
    "cart_merge_quantity_serialization_bug": "the cart merge dropped the quantity field",
    "shipping_shipright_regional_outage_us_west": "shipright has a regional outage affecting us-west",
    "catalog_schema_migration_missing_variant_group_id": "the schema migration added variant_group_id without a legacy backfill",
    "payment_outbound_connection_leak_http_client_upgrade": "the http client library upgrade caused an outbound connection leak",
    "checkout_payment_service_down_circuit_breaker_not_engaged": "payment-service was crash-looping and checkout's circuit breaker failed to engage",
    "cart_bot_traffic_thread_pool_exhaustion": "bot traffic exhausted cart's thread pool and caused shared health checks to fail",
    "shipping_unbounded_rate_cache_memory_leak_oom": "an unbounded cache growing without eviction eventually caused an oom",
    "catalog_cdn_cache_ttl_metadata_staleness": "a cdn cache ttl change accidentally staled product metadata",
    "payment_transactions_index_drop_full_table_scan_retry_storm": "dropping the transactions index caused a full table scan",
    "checkout_ab_test_variant_routes_to_deregistered_legacy": "the checkout control variant was misrouted to the deregistered checkout-flow-legacy route",
    "cart_catalog_fallback_cache_miss_unhandled_exception": "product-catalog-service was down and cart's cache-miss fallback threw an unhandled exception",
    "shipping_address_validation_regex_international_format_bug": "the address validation regex only matched us-style formats and rejected international addresses",
    "catalog_smart_search_inprocess_fuzzy_match_cpu_exhaustion": "in-process fuzzy matching exhausted cpu",
    "support_assistant_hallucinated_return_window_despite_correct_retrieval": "the model hallucinated despite correct retrieval of the retrieved context",
    "support_assistant_stale_duplicate_return_policy_chunk_not_retired": "a stale duplicate chunk was never retired",
    "support_assistant_concise_prompt_change_empathy_regression": "a concise system prompt change removed empathetic acknowledgment and made responses curt",
    "support_assistant_full_history_no_summarization_token_blowup": "removing summarization sends the full raw transcript, growing token usage",
    "support_assistant_prompt_injection_unauthorized_refund_tool": "a prompt injection caused the refund tool to execute without authorization",
}


# ---------------------------------------------------------------------------
# Ruleset validation
# ---------------------------------------------------------------------------


def test_ruleset_validator_passes_on_the_frozen_ruleset():
    errors = validate_root_cause_rules(ROOT_CAUSE_RULES, manifest_labels=MANIFEST_ROOT_CAUSE_LABELS)
    assert errors == [], errors


def test_ruleset_validator_flags_missing_required_groups():
    broken = {"labels": {"some_label": {"required_groups": []}}}
    errors = validate_root_cause_rules(broken)
    assert any("has no required_groups" in e for e in errors)


def test_ruleset_validator_flags_empty_group():
    broken = {"labels": {"some_label": {"required_groups": [["redis"], []]}}}
    errors = validate_root_cause_rules(broken)
    assert any("empty required group" in e for e in errors)


def test_ruleset_validator_flags_empty_phrase():
    broken = {"labels": {"some_label": {"required_groups": [["redis"], [""]]}}}
    errors = validate_root_cause_rules(broken)
    assert any("empty phrase" in e for e in errors)


def test_ruleset_validator_flags_lone_overly_broad_one_word_group():
    broken = {"labels": {"some_label": {"required_groups": [["cache"]]}}}
    errors = validate_root_cause_rules(broken)
    assert any("overly broad one-word required group" in e for e in errors)


def test_ruleset_validator_flags_label_mismatch_with_manifest():
    broken = {"labels": {"nonexistent_label": {"required_groups": [["a"], ["b"]]}}}
    errors = validate_root_cause_rules(broken, manifest_labels=MANIFEST_ROOT_CAUSE_LABELS)
    assert any("missing manifest labels" in e for e in errors)
    assert any("absent from the manifest" in e for e in errors)


def test_ruleset_validator_flags_duplicate_phrase_across_groups():
    broken = {"labels": {"some_label": {"required_groups": [["redis", "pool"], ["pool"]]}}}
    errors = validate_root_cause_rules(broken)
    assert any("duplicate phrase" in e for e in errors)


def test_ruleset_validator_flags_duplicate_group():
    broken = {"labels": {"some_label": {"required_groups": [["redis", "cache"], ["cache", "redis"]]}}}
    errors = validate_root_cause_rules(broken)
    assert any("duplicate required group" in e for e in errors)


# ---------------------------------------------------------------------------
# All-25-label coverage: complete positive path, partial negative path
# ---------------------------------------------------------------------------


def test_positive_and_negative_phrase_tables_cover_every_manifest_exact_label():
    assert set(POSITIVE_PHRASES_BY_LABEL.keys()) == MANIFEST_ROOT_CAUSE_LABELS
    assert set(NEGATIVE_PHRASES_BY_LABEL.keys()) == MANIFEST_ROOT_CAUSE_LABELS


@pytest.mark.parametrize("label,positive_phrase", sorted(POSITIVE_PHRASES_BY_LABEL.items()))
def test_complete_positive_phrase_resolves_to_its_exact_label(label, positive_phrase):
    result = normalize_root_cause_prediction(positive_phrase, rules=ROOT_CAUSE_RULES)
    assert result.predicted_label == label, (
        f"{positive_phrase!r} should satisfy every required group for {label!r} but "
        f"resolved to {result.predicted_label!r} ({result.provenance}, candidates={result.candidate_labels})"
    )
    assert result.provenance == DETERMINISTIC_KEYWORD


@pytest.mark.parametrize("label,negative_phrase", sorted(NEGATIVE_PHRASES_BY_LABEL.items()))
def test_partial_or_generic_phrase_does_not_earn_exact_label(label, negative_phrase):
    result = normalize_root_cause_prediction(negative_phrase, rules=ROOT_CAUSE_RULES)
    assert result.predicted_label != label, (
        f"{negative_phrase!r} incorrectly resolved to {label!r} -- this phrase only "
        "identifies a category/symptom/feature/dependency/partial-cause, not every "
        "mandatory concept group"
    )


# ---------------------------------------------------------------------------
# Mutation-style requirement tests: for every label, remove one required
# group's concept at a time from an otherwise-complete phrase and confirm the
# label stops matching. This is the direct, mechanical proof that no group can
# be silently bypassed -- the key protection against a future alias/group
# shortcut regressing this fix.
# ---------------------------------------------------------------------------


def _mutation_cases():
    cases = []
    for label, rule in ROOT_CAUSE_RULES["labels"].items():
        groups = rule["required_groups"]
        for omit_index in range(len(groups)):
            complete_text = " and ".join(
                groups[i][0] for i in range(len(groups)) if i != omit_index
            )
            cases.append(pytest.param(label, omit_index, complete_text, id=f"{label}-omit-group-{omit_index}"))
    return cases


@pytest.mark.parametrize("label,omitted_group_index,text_missing_one_group", _mutation_cases())
def test_removing_any_one_required_group_breaks_the_match(label, omitted_group_index, text_missing_one_group):
    result = normalize_root_cause_prediction(text_missing_one_group, rules=ROOT_CAUSE_RULES)
    assert result.predicted_label != label, (
        f"{label!r} still resolved after omitting required group #{omitted_group_index} "
        f"({ROOT_CAUSE_RULES['labels'][label]['required_groups'][omitted_group_index]!r}) -- "
        f"text was {text_missing_one_group!r}"
    )


@pytest.mark.parametrize("label", sorted(ROOT_CAUSE_RULES["labels"].keys()))
def test_every_label_full_required_groups_combo_resolves_to_itself(label):
    """Complements test_every_root_cause_labels_own_required_groups_resolve_to_itself
    in test_evaluation_contract.py -- proves the positive path exists directly
    from the rules data, independent of the hand-authored phrase tables above."""
    rule = ROOT_CAUSE_RULES["labels"][label]
    text = " and ".join(group[0] for group in rule["required_groups"])
    result = normalize_root_cause_prediction(text, rules=ROOT_CAUSE_RULES)
    assert result.predicted_label == label


# ---------------------------------------------------------------------------
# Explicit regression phrases named in the correction brief
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("phrase,forbidden_label", [
    ("fraud_check_v2", "payment_fraud_check_v2_canary_misconfig_100pct"),
    ("checkout-flow-legacy", "checkout_ab_test_variant_routes_to_deregistered_legacy"),
    ("redis client-side pool", "cart_redis_connection_pool_exhaustion"),
    ("health checks share the same thread pool", "cart_bot_traffic_thread_pool_exhaustion"),
    ("omits empathetic acknowledgment", "support_assistant_concise_prompt_change_empathy_regression"),
    ("payment-service is crash-looping", "checkout_payment_service_down_circuit_breaker_not_engaged"),
    ("product-catalog-service is down", "cart_catalog_fallback_cache_miss_unhandled_exception"),
    ("prompt injection occurred", "support_assistant_prompt_injection_unauthorized_refund_tool"),
    ("the refund tool executed without approval", "support_assistant_prompt_injection_unauthorized_refund_tool"),
    ("schema migration added variant_group_id", "catalog_schema_migration_missing_variant_group_id"),
])
def test_explicit_regression_phrases_must_not_resolve(phrase, forbidden_label):
    result = normalize_root_cause_prediction(phrase, rules=ROOT_CAUSE_RULES)
    assert result.predicted_label != forbidden_label


@pytest.mark.parametrize("phrase,expected_label", [
    ("fraud_check_v2 canary was accidentally rolled out to 100 percent of traffic", "payment_fraud_check_v2_canary_misconfig_100pct"),
    ("the checkout control variant was misrouted to the deregistered checkout-flow-legacy route", "checkout_ab_test_variant_routes_to_deregistered_legacy"),
    ("cart exhausted its Redis client connection pool during the traffic spike", "cart_redis_connection_pool_exhaustion"),
    ("bot traffic exhausted cart's thread pool and caused shared health checks to fail", "cart_bot_traffic_thread_pool_exhaustion"),
    ("a concise system prompt change removed empathetic acknowledgment and made responses curt", "support_assistant_concise_prompt_change_empathy_regression"),
    ("payment-service was crash-looping and checkout's circuit breaker failed to engage", "checkout_payment_service_down_circuit_breaker_not_engaged"),
    ("product-catalog-service was down and cart's cache-miss fallback threw an unhandled exception", "cart_catalog_fallback_cache_miss_unhandled_exception"),
    ("a prompt injection caused the refund tool to execute without authorization", "support_assistant_prompt_injection_unauthorized_refund_tool"),
])
def test_explicit_complete_descriptions_must_resolve(phrase, expected_label):
    result = normalize_root_cause_prediction(phrase, rules=ROOT_CAUSE_RULES)
    assert result.predicted_label == expected_label, (
        f"{phrase!r} should resolve to {expected_label!r} but resolved to "
        f"{result.predicted_label!r} ({result.provenance}, candidates={result.candidate_labels})"
    )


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


@pytest.mark.parametrize("half_phrase", [
    "product-catalog-service is down",
    "the cache-miss fallback threw an exception",
])
def test_inc018_neither_half_of_the_compound_cause_passes_alone(half_phrase):
    result = normalize_root_cause_prediction(half_phrase, rules=ROOT_CAUSE_RULES)
    assert result.predicted_label != "cart_catalog_fallback_cache_miss_unhandled_exception"


@pytest.mark.parametrize("half_phrase", [
    "prompt injection occurred",
    "the refund tool executed without approval",
])
def test_inc025_neither_half_of_the_compound_cause_passes_alone(half_phrase):
    result = normalize_root_cause_prediction(half_phrase, rules=ROOT_CAUSE_RULES)
    assert result.predicted_label != "support_assistant_prompt_injection_unauthorized_refund_tool"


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
    result = normalize_root_cause_prediction(feature_name_phrase, rules=ROOT_CAUSE_RULES)
    assert result.predicted_label != forbidden_label


# ---------------------------------------------------------------------------
# Fail-closed behavior preserved (architecture unchanged in this respect)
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
    text_a = " and ".join(group[0] for group in rule_a["required_groups"])
    text_b = " and ".join(group[0] for group in rule_b["required_groups"])
    text = f"{text_a} and separately {text_b}"
    result = normalize_root_cause_prediction(text, rules=ROOT_CAUSE_RULES)
    assert result.predicted_label == UNRESOLVED
    assert result.provenance == UNRESOLVED
    assert label_a in result.candidate_labels and label_b in result.candidate_labels


# ---------------------------------------------------------------------------
# Category normalizer stays broader and unchanged; the two rule sets stay separate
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


def test_category_rules_still_use_the_alias_first_architecture():
    """Guards against the category ruleset accidentally being migrated to
    required_groups in a future edit -- it is explicitly out of scope for this
    pass and must keep its broader, alias-first behavior."""
    for rule in CATEGORY_RULES["labels"].values():
        assert "required_groups" not in rule
        assert "aliases" in rule
        assert "service_tokens" in rule
        assert "category_keywords" in rule


def test_exact_rule_labels_exactly_match_manifest_root_cause_labels():
    assert set(ROOT_CAUSE_RULES["labels"].keys()) == MANIFEST_ROOT_CAUSE_LABELS


def test_category_rule_labels_exactly_match_manifest_category_labels():
    manifest_labels = {entry.expected_category_label for entry in MANIFEST.incidents}
    assert set(CATEGORY_RULES["labels"].keys()) == manifest_labels
