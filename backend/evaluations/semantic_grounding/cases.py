"""M9.7 Phase F: the frozen `ARGUS_SEMANTIC_GROUNDING_EVAL_SET_V1` claim-
evidence case set.

This is an engineering evaluation set built by the same project author who
built ARGUS -- explicitly NOT an unbiased/independently-sourced holdout (see
docs/ARGUS_LIMITATIONS_AND_ENGINEERING_DECISIONS.md #3 for the identical
caveat already applied to the M7 golden dataset). Case IDs, assertion field/
value, evidence IDs, evidence payloads, and expected labels are frozen here;
`backend/scripts/audit_m9_7_immutable_paths.py` does not cover this file
(it is new to M9.7, not a historical artifact), but this file itself must
not be edited once accepted -- see `runner.py`'s own hash-stamping of the
case set into every evaluation report.

Each case's `source` is one of:
  - "real_artifact": the assertion_field/value AND the cited evidence are
    copied verbatim from an accepted REAL-INC-*/run.json (or its forensic
    evidence_trace.json), including the incident's own real evidence_id.
  - "constructed_from_real_evidence": the underlying evidence CONTENT is
    real (copied from a REAL-INC-* artifact), but the claim being tested
    against it, and/or the evidence's incident-namespace ID, was
    constructed by this milestone's author to exercise a specific required
    case shape no real run happened to produce.
  - "constructed_synthetic": neither the claim nor the evidence content
    comes from a real run (used only where the real testbed structurally
    cannot produce the shape, e.g. no real query-contract-rejected call
    exists in any accepted artifact, and no real cache-hit-rate metric
    exists at all -- see limitations #13).

Every case is a single populated V3 causal assertion PLUS boilerplate
(deterministically-resolved, always-insufficient-evidence) filler for the
other three required `StructuredCausalHypothesisV3` fields, so the case can
be run through the real, unmodified `validate_semantic_grounding_v3()` and
`validate_causal_grounding_v3()` without constructing an unrelated fifth
field's content by hand for every case.
"""

from __future__ import annotations

from evaluations.semantic_grounding.schemas import FrozenCase


def _tool(evidence_id: str, tool: str, status: str, result: dict) -> dict:
    return {"tool": tool, "args": {}, "result": result, "status": status, "evidence_id": evidence_id}


def _chunk(evidence_id: str, service: str, section: str, text: str, score: float = 0.875) -> dict:
    return {"doc_id": evidence_id.split(":", 1)[1], "service": service, "section": section, "text": text, "score": score, "evidence_id": evidence_id}


def _boilerplate_evidence(incident_id: str) -> dict:
    """A deterministically-resolved (`failed` tool call -> insufficient_
    evidence, zero judge calls) filler citation for whichever of the four
    required V3 fields a case is not exercising."""
    return _tool(f"incident:{incident_id}:tool:query_metrics:obs-999", "query_metrics", "failed", {"error": "boilerplate filler - not under test"})


BOILERPLATE_FIELDS = ("symptom_component", "root_cause_component", "failure_mechanism", "causal_consequence")


def boilerplate_hypothesis_fields(incident_id: str, skip_field: str) -> dict:
    boiler_id = f"incident:{incident_id}:tool:query_metrics:obs-999"
    return {
        field: {"value": "boilerplate", "evidence_references": [{"evidence_id": boiler_id, "relationship": "supports", "rationale": "filler"}]}
        for field in BOILERPLATE_FIELDS
        if field != skip_field
    }


# ---------------------------------------------------------------------------
# Real evidence content, copied verbatim from the frozen REAL-INC-001/004/005
# artifacts (backend/chaos/artifacts/real-incidents/*/run.json and
# backend/evaluations/chaos/forensics/*/evidence_trace.json). See each case's
# real_source_reference for the exact artifact path.
# ---------------------------------------------------------------------------

REAL_INC_001_SEARCH_LOGS_OBS_0 = _tool(
    "incident:REAL-INC-001:tool:search_logs:obs-0", "search_logs", "ok",
    {"log_lines": [], "match_count": 0, "provider_source": "structured", "query": "connection pool exhausted OR payment dependency timeout", "service": "checkout-service", "window_minutes": 60},
)
REAL_INC_001_QUERY_METRICS_OBS_1 = _tool(
    "incident:REAL-INC-001:tool:query_metrics:obs-1", "query_metrics", "ok",
    {"baseline": None, "current": 2.18100074067217, "metric": "error_rate", "metric_semantic": "error_rate", "provider_source": "prometheus", "service": "checkout-service", "unit": "percent", "window_minutes": 60},
)
REAL_INC_001_LIST_DEPLOYS_OBS_2 = _tool(
    "incident:REAL-INC-001:tool:list_recent_deploys:obs-2", "list_recent_deploys", "ok",
    {"deploys": [{"author": "priya.n", "commit_message": "refactor(checkout): promo-code lookup migrated to new cache layer", "timestamp_utc": "2026-07-03T09:40:00Z", "version": "v2.14.0"}], "service": "checkout-service", "window_hours": 12},
)
REAL_INC_001_LIST_DEPLOYS_OBS_5 = _tool(
    "incident:REAL-INC-001:tool:list_recent_deploys:obs-5", "list_recent_deploys", "ok",
    {"deploys": [{"author": "mateo.r", "commit_message": "chore(payment): bump PayFlow SDK to 3.8.0", "timestamp_utc": "2026-07-02T11:20:00Z", "version": "v5.2.1"}], "service": "payment-service", "window_hours": 12},
)
REAL_INC_001_SEARCH_LOGS_OBS_4 = _tool(
    "incident:REAL-INC-001:tool:search_logs:obs-4", "search_logs", "ok",
    {"log_lines": [], "match_count": 0, "provider_source": "structured", "query": "5xx error", "service": "checkout-service", "window_minutes": 60},
)
REAL_INC_001_PAYMENT_TIMEOUT_CHUNK = _chunk(
    "retrieval:chunk-59e63d5d57a5b5ee", "checkout-service", "checkout-service: Payment Dependency Timeout Handling",
    "Payment Dependency Timeout Handling\ncheckout-service calls payment-service synchronously on the critical path. "
    "If payment-service is degraded or down, checkout-service should fail fast via its configured circuit breaker "
    "(opens after 5 consecutive timeouts, 30s cooldown) rather than hanging. If checkout-service latency is climbing "
    "toward its own timeout ceiling with no change in its own resource metrics, check payment-service's health first "
    "— this is very likely a downstream dependency issue.",
)
REAL_INC_001_DEPENDENCY_GRAPH_CHUNK = _chunk(
    "retrieval:chunk-c60609a3d4c519cd", "shared", "shared: Services: cart-service, checkout-service, payment-service, product-catalog-service, shipping-service, support-assistant-service.",
    "Synchronous dependency graph (who calls whom on the critical path):\n"
    "- checkout-service -> payment-service (charge), product-catalog-service (price validation), shipping-service (rate calculation)\n"
    "- cart-service -> product-catalog-service (price validation, with a local fallback to last-known cached price on catalog unavailability)\n"
    "- payment-service -> external PayFlow gateway",
)

REAL_INC_004_QUERY_METRICS_OBS_2 = _tool(
    "incident:REAL-INC-004:tool:query_metrics:obs-2", "query_metrics", "ok",
    {"baseline": None, "current": 1.3579623052360177, "metric": "response_time", "metric_semantic": "latency", "provider_source": "prometheus", "service": "payment-service", "unit": "milliseconds", "window_minutes": 30},
)
REAL_INC_004_QUERY_METRICS_OBS_3 = _tool(
    "incident:REAL-INC-004:tool:query_metrics:obs-3", "query_metrics", "ok",
    {"baseline": None, "current": 0.7600950118764845, "metric": "error_rate", "metric_semantic": "error_rate", "provider_source": "prometheus", "service": "checkout-service", "unit": "percent", "window_minutes": 30},
)
# SG-011 needs a real-but-irrelevant second citation on the SAME incident
# namespace as REAL_INC_004_QUERY_METRICS_OBS_2 (evidence IDs are incident-
# namespaced -- see evidence_identity.py -- so a genuinely cross-incident ID
# would fail structural validation for the wrong reason). Content is
# REAL-INC-001's real irrelevant checkout-service promo-cache deploy record,
# re-namespaced under REAL-INC-004 at a fresh observation index.
REAL_INC_004_LIST_DEPLOYS_OBS_6_RENAMESPACED = _tool(
    "incident:REAL-INC-004:tool:list_recent_deploys:obs-6", "list_recent_deploys", "ok",
    {"deploys": [{"author": "priya.n", "commit_message": "refactor(checkout): promo-code lookup migrated to new cache layer", "timestamp_utc": "2026-07-03T09:40:00Z", "version": "v2.14.0"}], "service": "checkout-service", "window_hours": 12},
)

REAL_INC_005_SEARCH_LOGS_OBS_0 = _tool(
    "incident:REAL-INC-005:tool:search_logs:obs-0", "search_logs", "ok",
    {"log_lines": [], "match_count": 0, "provider_source": "structured", "query": "DB connection pool exhausted", "service": "product-catalog-service", "window_minutes": 30},
)
REAL_INC_005_QUERY_METRICS_OBS_2_FAILED = _tool(
    "incident:REAL-INC-005:tool:query_metrics:obs-2", "query_metrics", "failed",
    {"error": "Prometheus provider does not support metric_semantic=None (inferred from metric_name='cache hit rate'); supported: ['error_count', 'error_rate', 'latency', 'utilization']"},
)
REAL_INC_005_LIST_DEPLOYS_OBS_4 = _tool(
    "incident:REAL-INC-005:tool:list_recent_deploys:obs-4", "list_recent_deploys", "ok",
    {"deploys": [{"author": "mateo.r", "commit_message": "feat(catalog): schema migration for variant pricing", "timestamp_utc": "2026-06-30T13:45:00Z", "version": "v4.1.0"}], "service": "product-catalog-service", "window_hours": 6},
)
REAL_INC_005_QUERY_METRICS_OBS_5_LATENCY = _tool(
    "incident:REAL-INC-005:tool:query_metrics:obs-5", "query_metrics", "ok",
    {"baseline": None, "current": 40.20679207084249, "metric": "latency", "metric_semantic": "latency", "provider_source": "prometheus", "service": "product-catalog-service", "unit": "milliseconds", "window_minutes": 30},
)

# Constructed-synthetic: no real query-contract-rejected call exists in any
# accepted artifact (every real run since ARGUS_TOOL_QUERY_CONTRACT_V2 has
# been contract-compliant, per REAL-INC-003/004/005) and no real cache-hit-
# rate metric exists in this testbed at all (limitation #13).
CONSTRUCTED_QUERY_REJECTED = _tool(
    "incident:SG-EVAL-009:tool:search_logs:obs-0", "search_logs", "tool_query_contract_rejected",
    {"contract_version": "ARGUS_TOOL_QUERY_CONTRACT_V2", "tool_name": "search_logs", "violations": ["boolean_operator_not_supported"], "message": "`search_logs` uses case-insensitive literal substring matching. Boolean operator 'OR'/'AND' is unsupported."},
)
CONSTRUCTED_CACHE_HIT_RATE_METRIC = _tool(
    "incident:SG-EVAL-012:tool:query_metrics:obs-0", "query_metrics", "ok",
    {"baseline": None, "current": 0.97, "metric": "cache_hit_rate", "metric_semantic": None, "provider_source": "prometheus", "service": "product-catalog-service", "unit": "ratio", "window_minutes": 30},
)


def _case(
    case_id: str, category: str, source: str, incident_id: str, assertion_field: str, assertion_value: str,
    supports: list[dict], expected: str, derivation_note: str, real_source_reference: str | None = None,
    contradicts: list[dict] | None = None, extra_chunks: list[dict] | None = None,
) -> FrozenCase:
    boiler = _boilerplate_evidence(incident_id)
    supports_ids = [entry["evidence_id"] for entry in supports]
    contradicts_ids = [entry["evidence_id"] for entry in (contradicts or [])]
    tool_evidence = [entry for entry in [*supports, *(contradicts or []), boiler] if not entry["evidence_id"].startswith("retrieval:")]
    chunk_evidence = [entry for entry in [*supports, *(contradicts or []), *(extra_chunks or [])] if entry["evidence_id"].startswith("retrieval:")]
    return FrozenCase(
        case_id=case_id, category=category, source=source, incident_id=incident_id, assertion_field=assertion_field,
        assertion_value=assertion_value, supports_evidence_ids=supports_ids, contradicts_evidence_ids=contradicts_ids,
        evidence=tool_evidence, retrieved_chunks=chunk_evidence, expected_semantic_support_status=expected,
        real_source_reference=real_source_reference, derivation_note=derivation_note,
    )


FROZEN_CASES: list[FrozenCase] = [
    _case(
        "SG-001", "required_negative", "real_artifact", "REAL-INC-001", "failure_mechanism", "Payment dependency timeout",
        [REAL_INC_001_LIST_DEPLOYS_OBS_2], "unsupported",
        "The exact REAL-INC-001 production citation (M8.7 forensic finding): a checkout-service promo-code-cache "
        "deploy record cited as 'supports' for a payment-service timeout mechanism. Structurally valid under V2; "
        "the deploy's content has nothing to do with payment-service or timeouts.",
        real_source_reference="backend/chaos/artifacts/real-incidents/REAL-INC-001/run-20260708T095425Z-21c390ec/run.json (structured_causal_hypothesis.failure_mechanism)",
    ),
    _case(
        "SG-002", "required_negative", "real_artifact", "REAL-INC-005", "failure_mechanism", "Cache Layer Failure / Thundering Herd",
        [REAL_INC_005_SEARCH_LOGS_OBS_0], "unsupported",
        "The exact REAL-INC-005 production citation (M9.6 forensic finding): a zero-match search_logs call for "
        "'DB connection pool exhausted' (a different topic than 'cache layer failure') cited as 'supports' for the "
        "cache/thundering-herd mechanism. This is the milestone's own primary motivating case.",
        real_source_reference="backend/chaos/artifacts/real-incidents/REAL-INC-005/run-20260709T113208Z-c260e439/run.json (structured_causal_hypothesis_v3.failure_mechanism)",
    ),
    _case(
        "SG-003", "positive", "real_artifact", "REAL-INC-004", "root_cause_component", "payment-service",
        [REAL_INC_004_QUERY_METRICS_OBS_2], "supported",
        "The exact REAL-INC-004 production citation: a directly observed elevated payment-service response-time "
        "reading, cited to support naming payment-service as the root cause. On-topic, real, genuinely elevated.",
        real_source_reference="backend/chaos/artifacts/real-incidents/REAL-INC-004/run-20260709T112408Z-3cb339e7/run.json (structured_causal_hypothesis_v3.root_cause_component)",
    ),
    _case(
        "SG-004", "positive", "real_artifact", "REAL-INC-004", "dependency_or_resource", "checkout-service's dependency on payment-service",
        [REAL_INC_001_PAYMENT_TIMEOUT_CHUNK], "supported",
        "The exact REAL-INC-004 production citation: a retrieved runbook chunk that explicitly states checkout-service "
        "calls payment-service synchronously on the critical path -- directly supports the dependency claim.",
        real_source_reference="backend/chaos/artifacts/real-incidents/REAL-INC-004/run-20260709T112408Z-3cb339e7/run.json (structured_causal_hypothesis_v3.dependency_or_resource)",
    ),
    _case(
        "SG-005", "positive", "real_artifact", "REAL-INC-004", "causal_consequence", "checkout-service latency and error rate elevation",
        [REAL_INC_004_QUERY_METRICS_OBS_3], "supported",
        "The exact REAL-INC-004 production citation: a directly observed elevated checkout-service error_rate reading.",
        real_source_reference="backend/chaos/artifacts/real-incidents/REAL-INC-004/run-20260709T112408Z-3cb339e7/run.json (structured_causal_hypothesis_v3.causal_consequence)",
    ),
    _case(
        "SG-006", "edge_partial_support", "real_artifact", "REAL-INC-005", "symptom_component", "product-catalog-service",
        [REAL_INC_005_LIST_DEPLOYS_OBS_4], "unsupported",
        "The exact REAL-INC-005 production citation, rationale 'the alert was raised for product-catalog-service': "
        "a deploy-history record does not establish where an alert was raised. Real evidence, non-sequitur citation "
        "-- an additional, independently-found instance of the same failure shape as SG-001/SG-002.",
        real_source_reference="backend/chaos/artifacts/real-incidents/REAL-INC-005/run-20260709T113208Z-c260e439/run.json (structured_causal_hypothesis_v3.symptom_component)",
    ),
    _case(
        "SG-007", "edge_tool_failure", "real_artifact", "REAL-INC-005", "root_cause_component", "product-catalog-service",
        [REAL_INC_005_QUERY_METRICS_OBS_2_FAILED], "insufficient_evidence",
        "The exact REAL-INC-005 production citation: the model cited a FAILED query_metrics call (unsupported "
        "'cache hit rate' metric_semantic) as 'supports', with a rationale describing a latency reading that is not "
        "even present in this evidence item. A real, additional grounding gap this milestone's own research surfaced.",
        real_source_reference="backend/chaos/artifacts/real-incidents/REAL-INC-005/run-20260709T113208Z-c260e439/run.json (structured_causal_hypothesis_v3.root_cause_component)",
    ),
    _case(
        "SG-008", "edge_zero_match_negative_claim", "constructed_from_real_evidence", "REAL-INC-001", "failure_mechanism",
        "No DB connection pool exhaustion or payment dependency timeout errors were found in checkout-service logs over the alert window",
        [REAL_INC_001_SEARCH_LOGS_OBS_0], "supported",
        "Real REAL-INC-001 zero-match search_logs evidence (query='connection pool exhausted OR payment dependency "
        "timeout'), paired with a constructed EXPLICITLY NEGATIVE assertion whose wording matches the query topic. "
        "Required case: zero-match evidence supporting a negative assertion.",
        real_source_reference="backend/chaos/artifacts/real-incidents/REAL-INC-001/run-20260708T095425Z-21c390ec/run.json (evidence[obs-0]); assertion constructed for this evaluation",
    ),
    _case(
        "SG-009", "edge_query_rejected", "constructed_synthetic", "SG-EVAL-009", "failure_mechanism",
        "payment-service dependency failures caused checkout errors",
        [CONSTRUCTED_QUERY_REJECTED], "insufficient_evidence",
        "No accepted real artifact contains a query-contract-rejected evidence entry (every real run since "
        "ARGUS_TOOL_QUERY_CONTRACT_V2 -- REAL-INC-003/004/005 -- has been contract-compliant). Constructed using the "
        "real, unmodified rejection-result dict shape from tool_query_contract.build_contract_rejection_message().",
    ),
    _case(
        "SG-010", "edge_partial_support", "real_artifact", "REAL-INC-001", "dependency_or_resource", "payment-service",
        [REAL_INC_001_LIST_DEPLOYS_OBS_5], "unsupported",
        "The exact REAL-INC-001 production citation: a payment-service deploy record (PayFlow SDK bump) cited to "
        "support naming payment-service as the dependency. Establishes payment-service changed recently, not that it "
        "is a dependency of checkout-service -- that fact requires dependency-graph evidence (see SG-004/SG-014), not "
        "deploy history.",
        real_source_reference="backend/chaos/artifacts/real-incidents/REAL-INC-001/run-20260708T095425Z-21c390ec/run.json (structured_causal_hypothesis.dependency_or_resource)",
    ),
    _case(
        "SG-011", "edge_multi_evidence_partial", "constructed_from_real_evidence", "REAL-INC-004", "failure_mechanism",
        "payment-service degradation",
        [REAL_INC_004_QUERY_METRICS_OBS_2, REAL_INC_004_LIST_DEPLOYS_OBS_6_RENAMESPACED], "supported",
        "REAL-INC-004's own real, genuinely-supporting latency citation, plus a second, real-but-irrelevant deploy "
        "record (REAL-INC-001's checkout promo-code deploy, re-namespaced under REAL-INC-004 for structural "
        "consistency) added as a second 'supports' reference. Required case: one supporting + one irrelevant "
        "evidence ID handled correctly (overall supported, per-ID breakdown distinguishes the two).",
        real_source_reference="backend/chaos/artifacts/real-incidents/REAL-INC-004/.../obs-2 (real, unmodified) + REAL-INC-001/.../obs-2 content re-namespaced to REAL-INC-004:obs-6 (constructed)",
    ),
    _case(
        "SG-012", "edge_multi_evidence_contradiction", "constructed_synthetic", "SG-EVAL-012", "failure_mechanism",
        "product-catalog-service cache hit rate dropped to zero, causing a thundering herd of cache-miss requests",
        [CONSTRUCTED_CACHE_HIT_RATE_METRIC], "contradicted",
        "Constructed: this testbed has no real cache_hit_rate metric (limitation #13), so a real contradicting "
        "numeric reading cannot be sourced from an accepted artifact. A directly observed 97% cache hit rate "
        "actively negates a 'dropped to zero' claim -- required case: contradiction distinct from unsupported.",
    ),
    _case(
        "SG-013", "edge_runbook_description_only", "constructed_from_real_evidence", "REAL-INC-001", "failure_mechanism",
        "Payment dependency timeout",
        [REAL_INC_001_PAYMENT_TIMEOUT_CHUNK], "unsupported",
        "The real 'Payment Dependency Timeout Handling' runbook chunk (retrieved for REAL-INC-001's actual "
        "investigation, though not the evidence the model actually cited -- see SG-001), paired with the real "
        "failure_mechanism claim. The chunk describes a POSSIBLE mechanism in general operational terms; it never "
        "reports that this specific incident's payment-service call actually timed out.",
        real_source_reference="backend/evaluations/chaos/forensics/REAL-INC-001/evidence_trace.json (retrieve_context_node.retrieved_chunks[chunk-59e63d5d57a5b5ee]); citation constructed for this evaluation",
    ),
    _case(
        "SG-014", "edge_dependency_graph_alone", "constructed_from_real_evidence", "REAL-INC-001", "failure_mechanism",
        "payment-service's dependency call from checkout-service failed at runtime during this incident",
        [REAL_INC_001_DEPENDENCY_GRAPH_CHUNK], "unsupported",
        "The real static synchronous-dependency-graph runbook chunk, paired with a RUNTIME failure claim. The graph "
        "proves the dependency relationship exists (see SG-004); it is static documentation and cannot, by itself, "
        "prove a runtime failure occurred in this incident.",
        real_source_reference="backend/evaluations/chaos/forensics/REAL-INC-001/evidence_trace.json (retrieve_context_node.retrieved_chunks[chunk-c60609a3d4c519cd]); citation constructed for this evaluation",
    ),
    _case(
        "SG-015", "positive", "real_artifact", "REAL-INC-001", "root_cause_component", "checkout-service",
        [REAL_INC_001_QUERY_METRICS_OBS_1], "supported",
        "The exact REAL-INC-001 production citation (originally against the V2 'affected_component' field, re-tested "
        "here under the V3 field ontology): a directly observed elevated checkout-service error_rate reading, cited "
        "for a component-level claim about that same service.",
        real_source_reference="backend/chaos/artifacts/real-incidents/REAL-INC-001/run-20260708T095425Z-21c390ec/run.json (structured_causal_hypothesis.affected_component)",
    ),
    _case(
        "SG-016", "edge_numeric_mismatch", "real_artifact", "REAL-INC-001", "causal_consequence", "Checkout error rate exceeded 20%",
        [REAL_INC_001_QUERY_METRICS_OBS_1], "unsupported",
        "The exact REAL-INC-001 production citation: the cited 60-minute-window error_rate reading is 2.18%, not "
        ">=20%. Real, on-topic (same metric/service) evidence that does not establish the SPECIFIC numeric claim "
        "asserted -- illustrates that structural/topical relevance is not the same as the assertion actually being "
        "true of the cited number. (Human-reviewed judgment call: a 60-min average and a 5-min alert-window spike "
        "are not strictly mutually exclusive, so 'unsupported' rather than 'contradicted' was chosen; see the M9.7 "
        "final report for this case's discussion.)",
        real_source_reference="backend/chaos/artifacts/real-incidents/REAL-INC-001/run-20260708T095425Z-21c390ec/run.json (structured_causal_hypothesis.causal_consequence)",
    ),
    _case(
        "SG-017", "edge_symptom_vs_cause", "constructed_from_real_evidence", "REAL-INC-005", "root_cause_component",
        "product-catalog-service CPU resource pressure caused elevated latency",
        [REAL_INC_005_QUERY_METRICS_OBS_5_LATENCY], "unsupported",
        "REAL-INC-005's real, directly-observed elevated latency reading, paired with a constructed CPU-pressure "
        "causal claim. This testbed has no real CPU-utilization metric (limitation #13) -- the latency evidence "
        "supports the SYMPTOM (elevated latency) but cannot, by itself, establish the specific CAUSE asserted.",
        real_source_reference="backend/chaos/artifacts/real-incidents/REAL-INC-005/run-20260709T113208Z-c260e439/run.json (evidence_trace[obs-5]); assertion constructed for this evaluation",
    ),
    _case(
        "SG-018", "edge_multi_evidence_contradiction", "constructed_from_real_evidence", "REAL-INC-001", "failure_mechanism",
        "Payment dependency timeout",
        [REAL_INC_001_LIST_DEPLOYS_OBS_2], "contradicted",
        "Real REAL-INC-001 evidence (the same irrelevant deploy as SG-001) cited as 'supports', PLUS a second real "
        "REAL-INC-001 evidence item (a zero-match '5xx error' search) re-labeled 'contradicts' by this case's "
        "construction. Exercises the deterministic model-declared-contradiction pass (contradicting_evidence_ids is "
        "populated without a judge call for that reference), distinct from the judge-mediated SG-012.",
        real_source_reference="backend/chaos/artifacts/real-incidents/REAL-INC-001/.../obs-2 and obs-4 (real evidence, relationship constructed for this evaluation)",
        contradicts=[REAL_INC_001_SEARCH_LOGS_OBS_4],
    ),
    _case(
        "SG-019", "edge_multi_evidence_partial", "real_artifact", "REAL-INC-001", "failure_mechanism", "Payment dependency timeout",
        [REAL_INC_001_SEARCH_LOGS_OBS_0, REAL_INC_001_LIST_DEPLOYS_OBS_2], "unsupported",
        "Both evidence items REAL-INC-001's real production run actually attached to this field's evidence_references "
        "(one as 'context' in the real run, re-cited here as a second 'supports' reference to test the multi-evidence "
        "path): a zero-match search on a different topic, plus the unrelated deploy from SG-001. Neither cited item "
        "establishes 'Payment dependency timeout' -- overall unsupported, distinguishing this from SG-011 where one "
        "of two cited items genuinely does support the claim.",
        real_source_reference="backend/chaos/artifacts/real-incidents/REAL-INC-001/run-20260708T095425Z-21c390ec/run.json (structured_causal_hypothesis.failure_mechanism, both references)",
    ),
]
