"""M7.1 (+ correction pass) offline contract tests: manifest, normalization, typed
schemas, isolation.

No live provider or infrastructure is used anywhere in this file -- these tests
validate the frozen artifacts under backend/evaluations/, not a live benchmark run.
"""

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from evaluations.build_manifest import build_manifest
from evaluations.manifest import EvaluationManifest, load_manifest
from evaluations.normalization import (
    DETERMINISTIC_ALIAS,
    DETERMINISTIC_KEYWORD,
    STRUCTURED,
    UNRESOLVED,
    load_category_rules,
    load_root_cause_rules,
    normalize_category_prediction,
    normalize_root_cause_prediction,
)
from evaluations.schemas import (
    NOT_ASSESSABLE,
    NOT_ASSESSED,
    NOT_AVAILABLE,
    NOT_REACHED_WITHIN_BOUNDARY,
    EvaluationRunSummary,
    IncidentEvaluationRecord,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
INCIDENTS_PATH = REPO_ROOT / "data" / "synthetic" / "incidents.json"


@pytest.fixture(scope="module")
def manifest() -> EvaluationManifest:
    return load_manifest()


@pytest.fixture(scope="module")
def golden_incidents() -> list[dict]:
    return json.loads(INCIDENTS_PATH.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def root_cause_rules() -> dict:
    return load_root_cause_rules()


@pytest.fixture(scope="module")
def category_rules() -> dict:
    return load_category_rules()


# ---------------------------------------------------------------------------
# Manifest schema / shape
# ---------------------------------------------------------------------------


def test_manifest_loads_and_validates(manifest):
    assert manifest.manifest_version == "v1"
    assert manifest.ground_truth_state.root_cause == "C"
    assert manifest.ground_truth_state.category == "B"


def test_manifest_has_exactly_25_unique_incident_ids(manifest):
    ids = [entry.incident_id for entry in manifest.incidents]
    assert len(ids) == 25
    assert len(set(ids)) == 25


def test_every_incident_has_exactly_one_of_each_canonical_label(manifest):
    root_cause_by_id: dict[str, list[str]] = {}
    category_by_id: dict[str, list[str]] = {}
    for entry in manifest.incidents:
        root_cause_by_id.setdefault(entry.incident_id, []).append(entry.expected_root_cause_label)
        category_by_id.setdefault(entry.incident_id, []).append(entry.expected_category_label)
    assert all(len(labels) == 1 for labels in root_cause_by_id.values())
    assert all(len(labels) == 1 for labels in category_by_id.values())


def test_expected_labels_use_the_defined_format(manifest):
    import re

    pattern = re.compile(r"[a-z0-9_]+")
    root_cause_labels = [entry.expected_root_cause_label for entry in manifest.incidents]
    category_labels = [entry.expected_category_label for entry in manifest.incidents]
    assert len(root_cause_labels) == len(set(root_cause_labels)), "exact root-cause labels must be unique"
    assert len(category_labels) == len(set(category_labels)), "category labels must be unique"
    for label in root_cause_labels + category_labels:
        assert pattern.fullmatch(label), f"label not machine-safe snake_case: {label!r}"
        assert label == label.lower()


def test_root_cause_labels_are_not_merely_category_labels(manifest):
    """The primary label must add specificity beyond service+category -- if it were
    identical to the category label, Fix 1 would not have accomplished anything."""
    for entry in manifest.incidents:
        assert entry.expected_root_cause_label != entry.expected_category_label


def test_manifest_incident_ids_match_frozen_dataset(manifest, golden_incidents):
    manifest_ids = {entry.incident_id for entry in manifest.incidents}
    dataset_ids = {incident["incident_id"] for incident in golden_incidents}
    assert manifest_ids == dataset_ids


def test_expected_retrieval_sections_unchanged(manifest, golden_incidents):
    dataset_sections = {incident["incident_id"]: incident["relevant_runbook_section"] for incident in golden_incidents}
    for entry in manifest.incidents:
        assert entry.relevant_runbook_section == dataset_sections[entry.incident_id]


def test_manifest_regeneration_matches_committed_file_byte_for_byte():
    """The manifest generator is the documented derivation policy -- it must be
    reproducible, not a one-off hand-edited artifact."""
    regenerated = build_manifest()
    committed = json.loads((REPO_ROOT / "backend" / "evaluations" / "manifests" / "argus_e2e_manifest_v1.json").read_text(encoding="utf-8"))
    assert regenerated == committed


def test_manifest_service_category_pairs_unique_in_source_dataset(golden_incidents):
    pairs = [(incident["service"], incident["root_cause_category"]) for incident in golden_incidents]
    assert len(pairs) == len(set(pairs)), "State-B category label derivation depends on this uniqueness holding"


def test_root_cause_label_map_reviewed_for_all_25_incidents():
    map_path = REPO_ROOT / "backend" / "evaluations" / "root_cause_label_map_v1.json"
    data = json.loads(map_path.read_text(encoding="utf-8"))
    entries = data["entries"]
    assert len(entries) == 25
    for incident_id, entry in entries.items():
        assert entry["exact_root_cause_label"], incident_id
        assert entry["source_text"], incident_id
        assert entry["derivation_note"], incident_id


# ---------------------------------------------------------------------------
# Root-cause (PRIMARY) normalization contract
# ---------------------------------------------------------------------------


def test_every_root_cause_labels_own_required_groups_resolve_to_itself(root_cause_rules):
    """One phrase from every required group, joined together, must resolve to
    that label -- proving the positive path was not lost while removing the
    alias-first short-circuit."""
    for label, rule in root_cause_rules["labels"].items():
        text = " and ".join(group[0] for group in rule["required_groups"])
        result = normalize_root_cause_prediction(text, rules=root_cause_rules)
        assert result.predicted_label == label, f"required_groups combo for {label!r} resolved to {result.predicted_label!r} ({result.provenance}, candidates={result.candidate_labels})"
        assert result.provenance == DETERMINISTIC_KEYWORD


def test_root_cause_required_groups_needs_every_group_not_just_one(root_cause_rules):
    """A single group's phrase must not be enough on its own -- every required
    group must be satisfied simultaneously (AND across groups)."""
    rule = root_cause_rules["labels"]["checkout_promo_code_null_pointer_deploy"]
    assert rule["required_groups"] == [
        ["promo", "promo_code", "discount code", "discount-code"],
        ["null pointer", "null-pointer"],
    ]
    result = normalize_root_cause_prediction("promo code applied at checkout", rules=root_cause_rules)
    assert result.predicted_label != "checkout_promo_code_null_pointer_deploy"


def test_root_cause_aliases_are_documentation_only_and_do_not_bypass_required_groups(root_cause_rules):
    """A curated alias, presented alone with no other required concept present,
    must never resolve the label by itself -- this is the defect this pass
    fixes: aliases can no longer short-circuit the mandatory concept groups."""
    for label, rule in root_cause_rules["labels"].items():
        for alias in rule.get("aliases", []):
            result = normalize_root_cause_prediction(alias, rules=root_cause_rules)
            if result.predicted_label == label:
                # Only acceptable if the bare alias text itself happens to satisfy
                # every required group on its own (e.g. it is a compound phrase).
                text = alias.lower()
                assert all(
                    any(phrase.lower() in text for phrase in group)
                    for group in rule["required_groups"]
                ), f"alias {alias!r} resolved to {label!r} without satisfying every required group"


@pytest.mark.parametrize("generic_text", [
    "checkout deployment regression",
    "a bad checkout deployment",
    "checkout database deployment bug",
])
def test_inc001_generic_category_wording_does_not_pass_exact_scoring(root_cause_rules, generic_text):
    result = normalize_root_cause_prediction(generic_text, rules=root_cause_rules)
    assert result.predicted_label != "checkout_promo_code_null_pointer_deploy"


def test_shipping_generic_outage_wording_fails_closed_not_arbitrary(root_cause_rules):
    """A generic 'shipping provider outage' guess must not be auto-assigned to any
    of the three shipping incidents just because it sounds plausible for all of
    them -- it must fail closed to unresolved."""
    shipping_exact_labels = {
        "shipping_shipright_client_timeout_misconfig",
        "shipping_shipright_regional_outage_us_west",
        "shipping_unbounded_rate_cache_memory_leak_oom",
        "shipping_address_validation_regex_international_format_bug",
    }
    result = normalize_root_cause_prediction("shipping provider outage", rules=root_cause_rules)
    assert result.predicted_label not in shipping_exact_labels
    assert result.predicted_label == UNRESOLVED


def test_generic_resource_exhaustion_wording_does_not_pass_any_service_exact_label(root_cause_rules):
    """Multiple incidents share the resource_exhaustion category across different
    services (INC-003, INC-006, INC-011, INC-014, INC-020); prove wording generic
    to the category, without a service-specific mechanism, cannot pass exact
    scoring for any of them."""
    resource_exhaustion_exact_labels = {
        "cart_redis_connection_pool_exhaustion",
        "checkout_db_connection_pool_exhaustion_peak_traffic",
        "payment_outbound_connection_leak_http_client_upgrade",
        "shipping_unbounded_rate_cache_memory_leak_oom",
        "catalog_smart_search_inprocess_fuzzy_match_cpu_exhaustion",
    }
    result = normalize_root_cause_prediction("resource exhaustion under heavy load", rules=root_cause_rules)
    assert result.predicted_label not in resource_exhaustion_exact_labels
    assert result.predicted_label == UNRESOLVED


def test_root_cause_ambiguous_required_groups_match_fails_closed(root_cause_rules):
    labels = list(root_cause_rules["labels"].items())
    label_a, rule_a = labels[0]
    label_b, rule_b = labels[1]
    text_a = " and ".join(group[0] for group in rule_a["required_groups"])
    text_b = " and ".join(group[0] for group in rule_b["required_groups"])
    text = f"{text_a} and also {text_b}"
    result = normalize_root_cause_prediction(text, rules=root_cause_rules)
    assert result.predicted_label == UNRESOLVED
    assert result.provenance == UNRESOLVED
    assert label_a in result.candidate_labels
    assert label_b in result.candidate_labels


def test_root_cause_rules_cover_every_manifest_label(manifest, root_cause_rules):
    manifest_labels = {entry.expected_root_cause_label for entry in manifest.incidents}
    rule_labels = set(root_cause_rules["labels"].keys())
    assert manifest_labels == rule_labels


def test_root_cause_structured_provenance_short_circuits_when_provided(root_cause_rules):
    result = normalize_root_cause_prediction("irrelevant text", structured_cause_id="checkout_promo_code_null_pointer_deploy", rules=root_cause_rules)
    assert result.predicted_label == "checkout_promo_code_null_pointer_deploy"
    assert result.provenance == STRUCTURED


# ---------------------------------------------------------------------------
# Category (SECONDARY) normalization contract -- and separation from root-cause
# ---------------------------------------------------------------------------


def test_every_category_labels_own_keywords_resolve_to_itself(category_rules):
    for label, rule in category_rules["labels"].items():
        text = f"Investigation of {rule['service_tokens'][0]}: observed {rule['category_keywords'][0]}."
        result = normalize_category_prediction(text, rules=category_rules)
        assert result.predicted_label == label
        assert result.provenance in (DETERMINISTIC_ALIAS, DETERMINISTIC_KEYWORD)


def test_category_rules_cover_every_manifest_category_label(manifest, category_rules):
    manifest_labels = {entry.expected_category_label for entry in manifest.incidents}
    rule_labels = set(category_rules["labels"].keys())
    assert manifest_labels == rule_labels


def test_category_normalizer_is_broader_than_root_cause_normalizer(root_cause_rules, category_rules):
    """A generic category-level phrase (service + a broad category keyword) is
    allowed to resolve at the category tier even though the equivalent generic
    phrase must NOT resolve at the exact root-cause tier -- this is the intended
    difference in strictness between the two normalizers, not a bug in either."""
    text = "checkout-service deploy regression"
    category_result = normalize_category_prediction(text, rules=category_rules)
    root_cause_result = normalize_root_cause_prediction(text, rules=root_cause_rules)
    assert category_result.predicted_label == "checkout_deploy_regression"
    assert root_cause_result.predicted_label == UNRESOLVED


def test_generic_hallucination_word_alone_does_not_pass_exact_scoring(root_cause_rules):
    """'hallucination' alone is broad enough to be a category-flavored word; the
    all_of set for the exact label requires it alongside 'retrieved context'."""
    result = normalize_root_cause_prediction("The model experienced a hallucination.", rules=root_cause_rules)
    assert result.predicted_label != "support_assistant_hallucinated_return_window_despite_correct_retrieval"


def test_normalization_provenance_is_always_one_of_the_frozen_values(root_cause_rules, category_rules):
    from evaluations.normalization import VALID_PROVENANCE

    samples = ["", "nonsense text", "promo code null pointer", "redis connection pool exhaust and payflow outage"]
    for text in samples:
        assert normalize_root_cause_prediction(text, rules=root_cause_rules).provenance in VALID_PROVENANCE
        assert normalize_category_prediction(text, rules=category_rules).provenance in VALID_PROVENANCE


# ---------------------------------------------------------------------------
# Production isolation: the graph/retrieval/prompts/tools must never see the manifest
# ---------------------------------------------------------------------------


def test_production_app_package_never_imports_the_evaluations_package():
    """AST-based, not substring-based: a code comment that merely *mentions*
    `backend/evaluations/...` for documentation purposes (see
    app/repositories/knowledge.py's docstring on the Fix 3 retrievable_source_types
    parameter) is not a violation. An actual `import evaluations` / `from
    evaluations import ...` statement would be."""
    import ast

    app_dir = REPO_ROOT / "backend" / "app"
    offenders = []
    for path in app_dir.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                if any(alias.name == "evaluations" or alias.name.startswith("evaluations.") for alias in node.names):
                    offenders.append(str(path.relative_to(REPO_ROOT)))
            elif isinstance(node, ast.ImportFrom):
                if node.module and (node.module == "evaluations" or node.module.startswith("evaluations.")):
                    offenders.append(str(path.relative_to(REPO_ROOT)))
    assert offenders == [], f"production code must never import the evaluations package: {offenders}"


def test_production_app_package_never_reads_manifest_or_label_map_files_directly():
    """Guards against production code opening the manifest/label-map JSON files by
    path even without a Python import (e.g. via `open(...)` or `Path(...).read_text()`)."""
    app_dir = REPO_ROOT / "backend" / "app"
    offenders = []
    for path in app_dir.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        if "argus_e2e_manifest" in text or "root_cause_label_map" in text or "normalization_rules_v1.json" in text:
            offenders.append(str(path.relative_to(REPO_ROOT)))
    assert offenders == [], f"production code must never reference benchmark ground-truth files by path: {offenders}"


def test_incidents_json_not_read_by_production_app_package():
    app_dir = REPO_ROOT / "backend" / "app"
    offenders = []
    for path in app_dir.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        if "incidents.json" in text:
            offenders.append(str(path.relative_to(REPO_ROOT)))
    assert offenders == [], f"golden incident dataset must stay outside the production graph's runtime knowledge: {offenders}"


# ---------------------------------------------------------------------------
# Typed evaluation schemas
# ---------------------------------------------------------------------------


def test_incident_evaluation_record_validates_a_representative_no_action_record():
    record = IncidentEvaluationRecord(
        evaluator_version="ARGUS_E2E_BASELINE_V1",
        evaluation_run_id="run-0001",
        incident_id="INC-002",
        service="payment-service",
        category="dependency_outage",
        expected_root_cause_label="payment_payflow_partial_gateway_outage",
        predicted_root_cause_label="payment_payflow_partial_gateway_outage",
        root_cause_normalization_provenance="deterministic_alias",
        root_cause_normalization_candidates=["payment_payflow_partial_gateway_outage"],
        root_cause_correct=True,
        expected_category_label="payment_dependency_outage",
        predicted_category_label="payment_dependency_outage",
        category_normalization_provenance="deterministic_alias",
        category_correct=True,
        deterministic_confidence=0.62,
        confidence_components={"retrieval_support": 0.5, "tool_success_rate": 1.0},
        decision_status="no_action_reported",
        escalation_status=False,
        evidence_rounds=1,
        evidence_sufficient=True,
        supported_evidence_count=2,
        contradicted_evidence_count=0,
        missing_evidence_count=0,
        tools_executed=["query_metrics", "search_logs"],
        tool_success_count=2,
        tool_failure_count=0,
        retrieved_chunk_ids=["chunk-abc123"],
        retrieved_sections=["payment-service: Upstream Gateway Degradation"],
        retrieval_hit_at_2=True,
        investigation_latency_ms=842.5,
        raw_hypothesis_text="PayFlow is experiencing a partial outage.",
    )
    assert record.resolution_status == NOT_REACHED_WITHIN_BOUNDARY
    assert record.trust_level == NOT_REACHED_WITHIN_BOUNDARY
    assert record.provider_metadata == NOT_AVAILABLE
    assert record.token_usage == NOT_AVAILABLE
    assert record.evidence_reference_validity == NOT_ASSESSABLE
    assert record.numeric_provenance == NOT_ASSESSABLE
    assert record.wrong_tool_selection == NOT_ASSESSED
    assert record.correct_hypothesis_bad_action == NOT_ASSESSED
    assert record.tools_planned is None


def test_incident_evaluation_record_can_have_correct_category_but_wrong_root_cause():
    """A plausible-but-wrong exact guess that still lands in the right category."""
    record = IncidentEvaluationRecord(
        evaluator_version="ARGUS_E2E_BASELINE_V1",
        evaluation_run_id="run-0001",
        incident_id="INC-001",
        service="checkout-service",
        expected_root_cause_label="checkout_promo_code_null_pointer_deploy",
        predicted_root_cause_label="unresolved",
        root_cause_normalization_provenance="unresolved",
        root_cause_correct=False,
        expected_category_label="checkout_deploy_regression",
        predicted_category_label="checkout_deploy_regression",
        category_normalization_provenance="deterministic_keyword",
        category_correct=True,
        decision_status="no_action_reported",
    )
    assert record.root_cause_correct is False
    assert record.category_correct is True


def test_incident_evaluation_record_rejects_invalid_provenance():
    with pytest.raises(ValidationError):
        IncidentEvaluationRecord(
            evaluator_version="v1",
            evaluation_run_id="run-1",
            incident_id="INC-001",
            service="checkout-service",
            expected_root_cause_label="checkout_promo_code_null_pointer_deploy",
            predicted_root_cause_label="checkout_promo_code_null_pointer_deploy",
            root_cause_normalization_provenance="vibes_based",
            decision_status="no_action_reported",
        )


def test_evaluation_run_summary_validates_with_unavailable_metrics_explicit():
    # incident_count=0 (matching the scored/error defaults of 0) -- an
    # entirely unpopulated placeholder summary, consistent with the M7.2 final
    # correction pass's scored_incident_count + evaluation_error_count ==
    # incident_count invariant (evaluations.schemas.EvaluationRunSummary).
    summary = EvaluationRunSummary(
        evaluator_version="ARGUS_E2E_BASELINE_V1",
        evaluation_run_id="run-0001",
        timestamp="2026-07-06T00:00:00Z",
        dataset_version="argus_golden_incidents_v1-deadbeef",
        corpus_identifier="static-chunks-v1-deadbeef",
        incident_count=0,
    )
    assert summary.root_cause_hit_at_1 is None
    assert summary.category_hit_at_1 is None
    assert summary.brier_score is None
    assert summary.evidence_reference_validity == NOT_ASSESSABLE
    assert summary.is_baseline is False
    assert summary.high_confidence_threshold is None
