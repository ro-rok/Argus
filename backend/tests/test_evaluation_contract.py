"""M7.1 offline contract tests: manifest, normalization, typed schemas, isolation.

No live provider or infrastructure is used anywhere in this file -- these tests
validate the frozen artifacts under backend/evaluations/, not a live benchmark run.
"""

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from evaluations.build_manifest import build_manifest
from evaluations.corpus import compute_static_corpus_identity
from evaluations.manifest import EvaluationManifest, load_manifest
from evaluations.normalization import (
    DETERMINISTIC_ALIAS,
    DETERMINISTIC_KEYWORD,
    STRUCTURED,
    UNRESOLVED,
    load_rules,
    normalize_prediction,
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
def rules() -> dict:
    return load_rules()


# ---------------------------------------------------------------------------
# Manifest schema / shape
# ---------------------------------------------------------------------------


def test_manifest_loads_and_validates(manifest):
    assert manifest.manifest_version == "v1"
    assert manifest.ground_truth_state == "B"


def test_manifest_has_exactly_25_unique_incident_ids(manifest):
    ids = [entry.incident_id for entry in manifest.incidents]
    assert len(ids) == 25
    assert len(set(ids)) == 25


def test_every_incident_has_exactly_one_canonical_label(manifest):
    by_id: dict[str, list[str]] = {}
    for entry in manifest.incidents:
        by_id.setdefault(entry.incident_id, []).append(entry.expected_root_cause_label)
    assert all(len(labels) == 1 for labels in by_id.values())


def test_expected_labels_use_the_defined_format(manifest):
    import re

    pattern = re.compile(r"[a-z0-9_]+")
    labels = [entry.expected_root_cause_label for entry in manifest.incidents]
    assert len(labels) == len(set(labels)), "canonical labels must be unique"
    for label in labels:
        assert pattern.fullmatch(label), f"label not machine-safe snake_case: {label!r}"
        assert label == label.lower()


def test_manifest_rejects_duplicate_labels():
    with pytest.raises(ValidationError):
        EvaluationManifest(
            manifest_version="v1",
            dataset_version="x",
            source_dataset="x",
            source_dataset_sha256="x",
            ground_truth_state="B",
            derivation_policy={"policy_id": "p", "description": "d", "source_fields": []},
            incident_count=2,
            incidents=[
                {
                    "incident_id": "A",
                    "service": "s",
                    "category": "c",
                    "expected_root_cause_label": "dup",
                    "relevant_runbook_section": "sec",
                    "label_source_fields": ["service"],
                },
                {
                    "incident_id": "B",
                    "service": "s",
                    "category": "c",
                    "expected_root_cause_label": "dup",
                    "relevant_runbook_section": "sec",
                    "label_source_fields": ["service"],
                },
            ],
        )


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
    assert len(pairs) == len(set(pairs)), "State-B label derivation depends on this uniqueness holding"


# ---------------------------------------------------------------------------
# Normalization contract
# ---------------------------------------------------------------------------


def test_every_labels_own_aliases_resolve_to_itself_unambiguously(rules):
    for label, rule in rules["labels"].items():
        for alias in rule["aliases"]:
            result = normalize_prediction(f"Root cause: {alias}.", rules=rules)
            assert result.predicted_label == label, f"alias {alias!r} for {label!r} resolved to {result.predicted_label!r}"
            assert result.provenance == DETERMINISTIC_ALIAS


def test_every_labels_own_keywords_resolve_to_itself_when_no_alias_present(rules):
    for label, rule in rules["labels"].items():
        text = f"Investigation of {rule['service_tokens'][0]}: observed {rule['category_keywords'][0]}."
        result = normalize_prediction(text, rules=rules)
        assert result.predicted_label == label, f"keyword combo for {label!r} resolved to {result.predicted_label!r} ({result.provenance})"
        assert result.provenance in (DETERMINISTIC_ALIAS, DETERMINISTIC_KEYWORD)


def test_ambiguous_alias_match_fails_closed_to_unresolved(rules):
    labels = list(rules["labels"].items())
    label_a, rule_a = labels[0]
    label_b, rule_b = labels[1]
    text = f"{rule_a['aliases'][0]} and also {rule_b['aliases'][0]}"
    result = normalize_prediction(text, rules=rules)
    assert result.predicted_label == UNRESOLVED
    assert result.provenance == UNRESOLVED
    assert label_a in result.candidate_labels
    assert label_b in result.candidate_labels


def test_no_match_resolves_unresolved_with_empty_candidates(rules):
    result = normalize_prediction("The weather today is pleasant and unrelated to any service.", rules=rules)
    assert result.predicted_label == UNRESOLVED
    assert result.provenance == UNRESOLVED
    assert result.candidate_labels == []


def test_structured_provenance_short_circuits_when_provided(rules):
    result = normalize_prediction("irrelevant text", structured_cause_id="checkout_deploy_regression", rules=rules)
    assert result.predicted_label == "checkout_deploy_regression"
    assert result.provenance == STRUCTURED


def test_normalization_provenance_is_always_one_of_the_frozen_values(rules):
    from evaluations.normalization import VALID_PROVENANCE

    samples = ["", "nonsense text", "promo code null pointer", "redis connection pool exhaust and payflow outage"]
    for text in samples:
        result = normalize_prediction(text, rules=rules)
        assert result.provenance in VALID_PROVENANCE


def test_rules_cover_every_manifest_label(manifest, rules):
    manifest_labels = {entry.expected_root_cause_label for entry in manifest.incidents}
    rule_labels = set(rules["labels"].keys())
    assert manifest_labels == rule_labels


# ---------------------------------------------------------------------------
# Production isolation: the graph/retrieval/prompts/tools must never see the manifest
# ---------------------------------------------------------------------------


def test_production_app_package_never_references_evaluations_module():
    app_dir = REPO_ROOT / "backend" / "app"
    offenders = []
    for path in app_dir.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        if "evaluations" in text or "argus_e2e_manifest" in text:
            offenders.append(str(path.relative_to(REPO_ROOT)))
    assert offenders == [], f"production code must never import/reference the benchmark manifest: {offenders}"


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
        expected_root_cause_label="payment_dependency_outage",
        predicted_root_cause_label="payment_dependency_outage",
        prediction_normalization_provenance="deterministic_alias",
        normalization_candidate_labels=["payment_dependency_outage"],
        root_cause_correct=True,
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


def test_incident_evaluation_record_validates_an_unresolved_record():
    record = IncidentEvaluationRecord(
        evaluator_version="ARGUS_E2E_BASELINE_V1",
        evaluation_run_id="run-0001",
        incident_id="INC-099",
        service="checkout-service",
        expected_root_cause_label="checkout_deploy_regression",
        predicted_root_cause_label="unresolved",
        prediction_normalization_provenance="unresolved",
        root_cause_correct=False,
        decision_status="not_reached",
        evaluation_errors=["hypothesis_generation_degraded"],
    )
    assert record.root_cause_correct is False
    assert record.deterministic_confidence is None


def test_incident_evaluation_record_rejects_invalid_provenance():
    with pytest.raises(ValidationError):
        IncidentEvaluationRecord(
            evaluator_version="v1",
            evaluation_run_id="run-1",
            incident_id="INC-001",
            service="checkout-service",
            expected_root_cause_label="checkout_deploy_regression",
            predicted_root_cause_label="checkout_deploy_regression",
            prediction_normalization_provenance="vibes_based",
            decision_status="no_action_reported",
        )


def test_evaluation_run_summary_validates_with_unavailable_metrics_explicit():
    summary = EvaluationRunSummary(
        evaluator_version="ARGUS_E2E_BASELINE_V1",
        evaluation_run_id="run-0001",
        timestamp="2026-07-06T00:00:00Z",
        dataset_version="argus_golden_incidents_v1-deadbeef",
        corpus_identifier="static-runbooks-v1-deadbeef",
        incident_count=25,
    )
    assert summary.root_cause_hit_at_1 is None
    assert summary.brier_score is None
    assert summary.evidence_reference_validity == NOT_ASSESSABLE
    assert summary.is_baseline is False


# ---------------------------------------------------------------------------
# Static corpus identity
# ---------------------------------------------------------------------------


def test_static_corpus_identity_is_deterministic_and_matches_runbook_count():
    identity_a = compute_static_corpus_identity()
    identity_b = compute_static_corpus_identity()
    assert identity_a == identity_b
    assert identity_a.doc_count == 7
    assert identity_a.corpus_id.startswith("static-runbooks-v1-")
