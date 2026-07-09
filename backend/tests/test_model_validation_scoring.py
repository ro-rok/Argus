"""M9.3 offline tests: scoring adapter, provider row structure, and the
frozen embedding query set. No live provider calls."""

from evaluations.model_validation.build_inputs import build_all_frozen_inputs
from evaluations.model_validation.diagnosis_schema import ModelDiagnosisOutput
from evaluations.model_validation.embedding_validation import FROZEN_EMBEDDING_QUERIES, build_corpus_texts
from evaluations.model_validation.providers import ModelRow, call_llama_secondary
from evaluations.model_validation.scoring import score_diagnosis


def _fake_diagnosis(evidence_ids: list[str]) -> ModelDiagnosisOutput:
    return ModelDiagnosisOutput(
        symptom_component="checkout-service",
        root_cause_component="payment-service",
        failure_mechanism="payment-service connection failure",
        dependency_or_resource="checkout-service depends on payment-service",
        causal_consequence="checkout error rate spike",
        evidence_ids_used=evidence_ids,
        explanation="test explanation",
        confidence=0.7,
    )


def test_suite_a_uses_existing_v3_scorer():
    inputs = build_all_frozen_inputs()
    inc_002 = next(i for i in inputs if i.source_incident_id == "REAL-INC-002")
    diagnosis = _fake_diagnosis(inc_002.allowed_evidence_ids[:1])
    score = score_diagnosis(diagnosis, inc_002)
    assert "score_causal_dimensions_v3" in score.scored_with
    assert score.dimension_scores is not None
    assert set(score.dimension_scores.keys()) == {
        "symptom_component_correct",
        "root_cause_component_correct",
        "failure_mechanism_correct",
        "dependency_or_resource_correct",
        "causal_consequence_correct",
    }


def test_suite_b_uses_structural_only_scoring():
    inputs = build_all_frozen_inputs()
    golden = next(i for i in inputs if i.suite == "suite_b_golden_shadow")
    diagnosis = _fake_diagnosis(golden.allowed_evidence_ids[:1] if golden.allowed_evidence_ids else [])
    score = score_diagnosis(diagnosis, golden)
    assert score.scored_with == "structural_compliance_only (no deterministic golden-incident correctness scorer reused in M9)"
    assert score.dimension_scores is None
    assert score.all_dimensions_correct is None


def test_evidence_reference_validation_catches_fabricated_ids():
    inputs = build_all_frozen_inputs()
    inc_002 = next(i for i in inputs if i.source_incident_id == "REAL-INC-002")
    diagnosis = _fake_diagnosis(["incident:REAL-INC-002:tool:search_logs:obs-99-does-not-exist"])
    score = score_diagnosis(diagnosis, inc_002)
    assert score.structural.evidence_reference_valid is False
    assert "obs-99-does-not-exist" in score.structural.invalid_evidence_ids[0]


def test_null_diagnosis_scores_as_invalid():
    inputs = build_all_frozen_inputs()
    score = score_diagnosis(None, inputs[0])
    assert score.structural.schema_valid is False


def test_llama_secondary_always_cleanly_skipped():
    result = call_llama_secondary("irrelevant prompt")
    assert result.status == "skipped"
    assert result.row.requested_role == "llama_secondary"
    assert result.row.availability_status == "skipped"
    assert "not_distinct_from_production_path" in result.row.skip_reason


def test_model_row_required_fields():
    row = ModelRow(provider="groq", model_id="llama-3.3-70b-versatile", model_family="llama", requested_role="production", availability_status="available")
    for field_name in ("provider", "model_id", "model_family", "requested_role", "availability_status"):
        assert getattr(row, field_name)


def test_frozen_embedding_query_set_size_and_shape():
    assert 8 <= len(FROZEN_EMBEDDING_QUERIES) <= 12
    for entry in FROZEN_EMBEDDING_QUERIES:
        assert entry["query"].strip()
        assert entry["expected_doc_ids"]


def test_frozen_embedding_queries_are_deterministic():
    from evaluations.model_validation.embedding_validation import _build_frozen_queries

    first = _build_frozen_queries()
    second = _build_frozen_queries()
    assert first == second


def test_expected_doc_ids_resolve_in_corpus():
    corpus = build_corpus_texts()
    for entry in FROZEN_EMBEDDING_QUERIES:
        for doc_id in entry["expected_doc_ids"]:
            assert doc_id in corpus, f"expected_doc_id {doc_id!r} for query {entry['query']!r} not found in corpus"


def test_corpus_excludes_retrieval_ineligible_phase_b_docs():
    corpus = build_corpus_texts()
    from evaluations.phase_b.corpus import retrieval_excluded_documents
    from evaluations.model_validation.embedding_validation import _stable_phase_b_chunk_id

    for doc in retrieval_excluded_documents():
        assert _stable_phase_b_chunk_id(doc.metadata.doc_id) not in corpus
