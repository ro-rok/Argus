"""M8.5 offline tests: evidence-ID validation for a completed real-incident
record must reject foreign-incident and malformed IDs, mirroring the
production fail-closed `evidence_identity.validate_evidence_id()` contract
it re-uses (never re-derives)."""

from chaos.real_incident.evidence_validation import validate_all_evidence_ids


def test_all_valid_v2_ids_pass():
    evidence = [
        {"tool": "query_metrics", "evidence_id": "incident:REAL-INC-001:tool:query_metrics:obs-0"},
        {"tool": "search_logs", "evidence_id": "incident:REAL-INC-001:tool:search_logs:obs-1"},
    ]
    retrieved_chunks = [{"evidence_id": "retrieval:checkout-service-runbook-section-1"}]
    summary = validate_all_evidence_ids(incident_id="REAL-INC-001", evidence=evidence, retrieved_chunks=retrieved_chunks)
    assert summary.total_evidence_ids == 3
    assert summary.invalid_count == 0
    assert summary.all_valid is True


def test_foreign_incident_id_is_rejected():
    evidence = [{"tool": "query_metrics", "evidence_id": "incident:SOME-OTHER-INCIDENT:tool:query_metrics:obs-0"}]
    summary = validate_all_evidence_ids(incident_id="REAL-INC-001", evidence=evidence, retrieved_chunks=[])
    assert summary.invalid_count == 1
    assert summary.all_valid is False
    assert summary.invalid_examples[0].status == "foreign_incident"


def test_malformed_evidence_id_is_rejected():
    evidence = [{"tool": "query_metrics", "evidence_id": "not-a-real-evidence-id"}]
    summary = validate_all_evidence_ids(incident_id="REAL-INC-001", evidence=evidence, retrieved_chunks=[])
    assert summary.invalid_count == 1
    assert summary.all_valid is False
    assert summary.invalid_examples[0].status == "unknown_prefix"


def test_empty_evidence_id_is_rejected_not_silently_skipped():
    evidence = [{"tool": "query_metrics", "evidence_id": ""}]
    summary = validate_all_evidence_ids(incident_id="REAL-INC-001", evidence=evidence, retrieved_chunks=[])
    assert summary.total_evidence_ids == 1
    assert summary.invalid_count == 1
    assert summary.invalid_examples[0].status == "empty_identifier"


def test_missing_evidence_id_key_counts_as_invalid():
    evidence = [{"tool": "query_metrics"}]  # no evidence_id key at all
    summary = validate_all_evidence_ids(incident_id="REAL-INC-001", evidence=evidence, retrieved_chunks=[])
    assert summary.invalid_count == 1


def test_v1_format_id_is_rejected_under_the_v2_only_summary():
    # Historical V1 tool IDs (no incident namespace) must never validate
    # under the V2-only contract this module enforces for real M8.5 runs.
    evidence = [{"tool": "query_metrics", "evidence_id": "tool:query_metrics:obs-0"}]
    summary = validate_all_evidence_ids(incident_id="REAL-INC-001", evidence=evidence, retrieved_chunks=[])
    assert summary.invalid_count == 1
    assert summary.invalid_examples[0].status == "unsupported_schema"


def test_no_evidence_is_vacuously_all_valid():
    summary = validate_all_evidence_ids(incident_id="REAL-INC-001", evidence=[], retrieved_chunks=[])
    assert summary.total_evidence_ids == 0
    assert summary.all_valid is True
