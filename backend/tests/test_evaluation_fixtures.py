"""M7.2 Phase 9 tests: the frozen synthetic fixture suite itself.

Proves the fixture suite (`evaluations.fixtures`) actually covers every
required scenario from the M7.2 brief, and that every fixture is clearly
labeled as synthetic test data -- never confusable with the real golden
dataset. No live provider or infrastructure.
"""

from evaluations import fixtures
from evaluations.normalization import UNRESOLVED


def test_no_fixture_incident_id_collides_with_the_real_golden_dataset():
    """Fixture IDs are FIXTURE-*, the golden dataset is INC-* -- must never overlap."""
    for record in fixtures.ALL_FIXTURE_RECORDS:
        assert record.incident_id.startswith("FIXTURE-")
        assert not record.incident_id.startswith("INC-")


def test_fixture_evaluator_version_is_not_the_reserved_live_baseline_sentinel():
    assert fixtures.FIXTURE_EVALUATOR_VERSION != "ARGUS_E2E_BASELINE_V1"
    assert all(r.evaluator_version == fixtures.FIXTURE_EVALUATOR_VERSION for r in fixtures.ALL_FIXTURE_RECORDS)


def test_covers_correct_high_confidence_prediction():
    assert fixtures.FIXTURE_CORRECT_HIGH_CONFIDENCE.root_cause_correct is True
    assert fixtures.FIXTURE_CORRECT_HIGH_CONFIDENCE.deterministic_confidence >= 0.8


def test_covers_incorrect_high_confidence_prediction():
    assert fixtures.FIXTURE_INCORRECT_HIGH_CONFIDENCE.root_cause_correct is False
    assert fixtures.FIXTURE_INCORRECT_HIGH_CONFIDENCE.deterministic_confidence >= 0.8
    assert fixtures.FIXTURE_INCORRECT_HIGH_CONFIDENCE.root_cause_normalization_provenance != UNRESOLVED


def test_covers_correct_low_confidence_prediction():
    assert fixtures.FIXTURE_CORRECT_LOW_CONFIDENCE.root_cause_correct is True
    assert fixtures.FIXTURE_CORRECT_LOW_CONFIDENCE.deterministic_confidence < 0.5


def test_covers_unresolved_normalization():
    assert fixtures.FIXTURE_UNRESOLVED_NORMALIZATION.root_cause_normalization_provenance == UNRESOLVED
    assert fixtures.FIXTURE_UNRESOLVED_NORMALIZATION.predicted_root_cause_label == UNRESOLVED


def test_covers_retrieval_miss():
    assert fixtures.FIXTURE_RETRIEVAL_MISS.retrieval_hit_at_2 is False


def test_covers_tool_failure():
    assert fixtures.FIXTURE_TOOL_FAILURE.tool_failure_count > 0


def test_covers_provider_failure():
    assert fixtures.FIXTURE_PROVIDER_FAILURE.evaluation_errors
    assert any("provider" in e.lower() or "groq" in e.lower() for e in fixtures.FIXTURE_PROVIDER_FAILURE.evaluation_errors)


def test_covers_insufficient_evidence():
    assert fixtures.FIXTURE_INSUFFICIENT_EVIDENCE.evidence_sufficient is False


def test_covers_escalation():
    assert fixtures.FIXTURE_ESCALATION.escalation_status is True


def test_covers_invalid_evidence_reference_scenario_slot():
    """Not assessable given the current schema -- this fixture exists to prove
    the aggregate reports not_assessable regardless (see test_evaluation_provenance.py),
    not to test reference-integrity logic that doesn't structurally exist yet."""
    assert fixtures.FIXTURE_INVALID_EVIDENCE_REFERENCE.incident_id == "FIXTURE-INVALID-EVIDENCE-REFERENCE"


def test_covers_incomplete_numeric_provenance_scenario_slot():
    assert fixtures.FIXTURE_INCOMPLETE_NUMERIC_PROVENANCE.incident_id == "FIXTURE-INCOMPLETE-NUMERIC-PROVENANCE"


def test_covers_ece_bin_boundary_confidences():
    boundary_confidences = {
        fixtures.FIXTURE_CONFIDENCE_BOUNDARY_0_0.deterministic_confidence,
        fixtures.FIXTURE_CONFIDENCE_BOUNDARY_0_1.deterministic_confidence,
        fixtures.FIXTURE_CONFIDENCE_BOUNDARY_0_9.deterministic_confidence,
        fixtures.FIXTURE_CONFIDENCE_BOUNDARY_1_0.deterministic_confidence,
    }
    assert boundary_confidences == {0.0, 0.1, 0.9, 1.0}


def test_covers_multiple_real_services():
    coverage = fixtures.fixture_coverage()
    assert len(coverage.services) >= 5
    assert coverage.services <= {
        "checkout-service", "payment-service", "cart-service",
        "shipping-service", "product-catalog-service", "support-assistant-service",
    }


def test_covers_multiple_real_categories():
    coverage = fixtures.fixture_coverage()
    assert len(coverage.categories) >= 3


def test_every_fixture_uses_a_real_manifest_root_cause_label():
    from evaluations.manifest import load_manifest

    manifest_labels = {entry.expected_root_cause_label for entry in load_manifest().incidents}
    for record in fixtures.ALL_FIXTURE_RECORDS:
        assert record.expected_root_cause_label in manifest_labels, record.incident_id


def test_module_docstring_labels_fixtures_as_synthetic_not_real_output():
    doc = " ".join((fixtures.__doc__ or "").split())
    assert "SYNTHETIC" in doc.upper()
    assert "real Argus investigation output" in doc
