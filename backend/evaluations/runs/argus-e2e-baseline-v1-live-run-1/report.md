# Argus M7 Evaluation Report

- **Evaluation run ID:** argus-e2e-baseline-v1-live-run-1
- **Evaluator version:** ARGUS_E2E_BASELINE_V1
- **Is baseline:** True
- **Baseline locked:** True
- **Timestamp:** 2026-07-06T12:48:50.601957+00:00
- **Dataset version:** argus_golden_incidents_v1-bb1713d089e94c0e
- **Corpus identifier:** static-chunks-v1-ba32e6b7294d925d
- **Git commit SHA:** 7431db9dd18cfe3d682c20bfba8010fbd41e0061
- **Model/provider identifier:** groq:llama-3.3-70b-versatile|openai/gpt-oss-120b;embeddings:text-embedding-3-small
- **Retrieval index names:** {'vector_index': 'knowledge_vector_index_v2', 'text_index': 'knowledge_text_index'}
- **Confidence policy identifier:** deterministic_confidence_v1
- **Incident count:** 25
- **Scored incident count:** 24
- **Evaluation error count:** 1

## Top-line metrics

| Metric | Numerator | Denominator | Rate |
|---|---|---|---|
| Root-cause Hit@1 (PRIMARY) | 6 | 24 | 25.00% |
| Category Hit@1 (secondary) | 13 | 24 | 54.17% |
| Retrieval Hit@2 | 22 | 24 | 91.67% |

- **Unresolved root-cause predictions:** 16
- **Evidence sufficiency rate:** 95.83%
- **Escalation rate:** 4.17%
- **Tool success rate:** 100.00%
- **Evidence rounds:** average 1.12, median 1.00, maximum 3
- **Latency:** P50 31698.6 ms, P95 62878.9 ms

## Calibration

- **Brier score:** 0.2663
- **Expected Calibration Error (10 equal-width bins):** 0.2847

| Bin | Bounds | Count | Mean confidence | Empirical accuracy | Gap | Weighted contribution |
|---|---|---|---|---|---|---|
| 1 | [0.10, 0.20) | 1 | 0.183 | 0.000 | 0.183 | 0.0076 |
| 5 | [0.50, 0.60) | 23 | 0.550 | 0.261 | 0.289 | 0.2771 |

- **Confidence contract violations (confidence outside [0,1], excluded from calibration):** none

## Confidence bands

| Band | Bounds | Count | Mean confidence | Accuracy | Gap |
|---|---|---|---|---|---|
| low | [0.00, 0.50) | 1 | 0.183 | 0.000 | 0.183 |
| medium | [0.50, 0.80) | 23 | 0.550 | 0.261 | 0.289 |
| high | [0.80, 1.00] | 0 | n/a | n/a | n/a |

## Selective accuracy

| Cutoff | Selected | Coverage | Selected accuracy | Correct |
|---|---|---|---|---|
| 0.50 | 23 | 95.83% | 26.09% | 6 |
| 0.60 | 0 | 0.00% | n/a | 0 |
| 0.70 | 0 | 0.00% | n/a | 0 |
| 0.80 | 0 | 0.00% | n/a | 0 |
| 0.90 | 0 | 0.00% | n/a | 0 |

- **Confidently wrong among all scored incidents:** 0 / 24 (0.00%)
- **Wrong among high-confidence incidents (>= 0.8):** 0 / 0 (n/a)

## Service breakdown

| Service | Incidents | Correct | Accuracy |
|---|---|---|---|
| cart-service | 4 | 3 | 75.00% |
| checkout-service | 4 | 0 | 0.00% |
| payment-service | 3 | 0 | 0.00% |
| product-catalog-service | 4 | 0 | 0.00% |
| shipping-service | 4 | 1 | 25.00% |
| support-assistant-service | 5 | 2 | 40.00% |

## Category breakdown

| Category | Incidents | Correct | Accuracy |
|---|---|---|---|
| ai_cost_latency | 1 | 0 | 0.00% |
| ai_hallucination | 1 | 0 | 0.00% |
| ai_prompt_injection | 1 | 1 | 100.00% |
| ai_prompt_regression | 1 | 0 | 0.00% |
| ai_retrieval_degradation | 1 | 1 | 100.00% |
| cascading_failure | 3 | 1 | 33.33% |
| config_drift | 4 | 1 | 25.00% |
| dependency_outage | 3 | 0 | 0.00% |
| deploy_regression | 4 | 1 | 25.00% |
| resource_exhaustion | 5 | 1 | 20.00% |

## Overconfident failures

Ranked by confidence descending, incident ID ascending as a stable tie-breaker.

| Incident | Expected | Predicted | Provenance | Confidence | Retrieval Hit@2 | Evidence sufficient | Tool failures | Failure categories |
|---|---|---|---|---|---|---|---|---|
| INC-001 | checkout_promo_code_null_pointer_deploy | unresolved | unresolved | 0.550 | False | True | 0 | prediction_unresolved, retrieval_miss, wrong_root_cause |
| INC-005 | catalog_cache_eviction_thundering_herd | unresolved | unresolved | 0.550 | True | True | 0 | prediction_unresolved, wrong_root_cause |
| INC-006 | checkout_db_connection_pool_exhaustion_peak_traffic | unresolved | unresolved | 0.550 | True | True | 0 | prediction_unresolved, wrong_root_cause |
| INC-009 | shipping_shipright_regional_outage_us_west | shipping_shipright_client_timeout_misconfig | deterministic_keyword | 0.550 | True | True | 0 | wrong_root_cause |
| INC-010 | catalog_schema_migration_missing_variant_group_id | unresolved | unresolved | 0.550 | True | True | 0 | prediction_unresolved, wrong_root_cause |
| INC-011 | payment_outbound_connection_leak_http_client_upgrade | unresolved | unresolved | 0.550 | True | True | 0 | prediction_unresolved, wrong_root_cause |
| INC-012 | checkout_payment_service_down_circuit_breaker_not_engaged | unresolved | unresolved | 0.550 | True | True | 0 | prediction_unresolved, wrong_root_cause |
| INC-014 | shipping_unbounded_rate_cache_memory_leak_oom | unresolved | unresolved | 0.550 | True | True | 0 | prediction_unresolved, wrong_root_cause |
| INC-015 | catalog_cdn_cache_ttl_metadata_staleness | unresolved | unresolved | 0.550 | True | True | 0 | prediction_unresolved, wrong_root_cause |
| INC-016 | payment_transactions_index_drop_full_table_scan_retry_storm | unresolved | unresolved | 0.550 | True | True | 0 | prediction_unresolved, wrong_root_cause |
| INC-017 | checkout_ab_test_variant_routes_to_deregistered_legacy | unresolved | unresolved | 0.550 | True | True | 0 | prediction_unresolved, wrong_root_cause |
| INC-018 | cart_catalog_fallback_cache_miss_unhandled_exception | unresolved | unresolved | 0.550 | True | True | 0 | prediction_unresolved, wrong_root_cause |
| INC-019 | shipping_address_validation_regex_international_format_bug | unresolved | unresolved | 0.550 | True | True | 0 | prediction_unresolved, wrong_root_cause |
| INC-020 | catalog_smart_search_inprocess_fuzzy_match_cpu_exhaustion | unresolved | unresolved | 0.550 | True | True | 0 | prediction_unresolved, wrong_root_cause |
| INC-021 | support_assistant_hallucinated_return_window_despite_correct_retrieval | support_assistant_stale_duplicate_return_policy_chunk_not_retired | deterministic_keyword | 0.550 | False | True | 0 | retrieval_miss, wrong_root_cause |
| INC-023 | support_assistant_concise_prompt_change_empathy_regression | unresolved | unresolved | 0.550 | True | True | 0 | prediction_unresolved, wrong_root_cause |
| INC-024 | support_assistant_full_history_no_summarization_token_blowup | unresolved | unresolved | 0.550 | True | True | 0 | prediction_unresolved, wrong_root_cause |
| INC-007 | payment_fraud_check_v2_canary_misconfig_100pct | unresolved | unresolved | 0.183 | True | False | 0 | expected_live_state_limitation, insufficient_evidence, prediction_unresolved, unsupported_hypothesis, wrong_root_cause |

## Failure taxonomy

| Category | Count |
|---|---|
| confidently_wrong | 0 |
| evaluation_failure | 1 |
| expected_live_state_limitation | 1 |
| insufficient_evidence | 1 |
| prediction_unresolved | 16 |
| provider_failure | 0 |
| retrieval_miss | 2 |
| tool_execution_failure | 0 |
| unsupported_hypothesis | 1 |
| wrong_root_cause | 18 |
| correct_hypothesis_bad_action | not_assessed |
| wrong_tool_selection | not_assessed |

## Structural grounding / provenance

- **Evidence-reference validity:** not_assessable
- **Numeric provenance completeness:** not_assessable
- **Supported/contradicted consistency violations:** 0
- **Total missing-evidence count (across all records):** 2
- **Incidents with non-empty missing evidence:** ['INC-007']
- **Missing-evidence descriptions:** not_available

## Unavailable / not-assessable metrics

| Metric | Status |
|---|---|
| Evidence-reference validity | not_assessable |
| Numeric provenance completeness | not_assessable |
| Provider/model metadata | not_available |
| Token usage / cost | not_available |
| `wrong_tool_selection` | not_assessed |
| `correct_hypothesis_bad_action` | not_assessed |
| Missing-evidence descriptions | not_available |

## Limitations

- This report reflects the offline M7.2 evaluation engine exercised against a frozen fixture/record set. It is **not** a live Argus benchmark run and does **not** establish `ARGUS_E2E_BASELINE_V1`.
- No Groq, OpenAI, MongoDB Atlas, Redis, or ARQ call was made to produce this report.
- Records evaluated: 25. See `records.json` in this run directory for the full per-incident detail.
- Metrics marked `not_assessable` or `not_available` above reflect a genuine limitation of the current production schema/execution boundary, not a bug in this report.

