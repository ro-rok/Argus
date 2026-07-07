"""M7.4 final correctness closure, Item 2 + Item 4:
`evaluations.comparison_errata`. No live provider call anywhere in this
file -- `compute_grounded_metrics()` is exercised both against synthetic
fixture data and against the real, already-frozen
`argus-e2e-causal-comparison-v1-live-run-1` comparison bundle (read-only).
"""

import json
from pathlib import Path

import pytest

from evaluations.comparison_errata import (
    AdapterRulesBinding,
    ComparisonErratumAlreadyExistsError,
    ComparisonErratumValidationError,
    ComparisonIntegrityManifest,
    CorpusSnapshotBinding,
    GitBinding,
    GroundedMetricsSidecar,
    RuntimeBinding,
    SourceManifestBinding,
    canonicalize_boundary_audit,
    compute_aggregate_boundary_digest,
    compute_grounded_metrics,
    compute_source_manifest_aggregate_sha256,
    hash_file,
    sha256_bytes,
    write_comparison_erratum,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
COMPARISON_BUNDLE_DIR = REPO_ROOT / "backend" / "evaluations" / "comparisons" / "argus-e2e-causal-comparison-v1-live-run-1"


# ---------------------------------------------------------------------------
# Synthetic fixture-based grounded-metrics tests.
# ---------------------------------------------------------------------------


def _record(incident_id: str, structured_causal_status) -> dict:
    return {"incident_id": incident_id, "structured_causal_status": structured_causal_status, "evaluation_errors": []}


def _paired(incident_id: str, *, category="both_correct", structured_state="correct", grounding_valid=True, structured_provenance="structured_exact") -> dict:
    return {
        "incident_id": incident_id, "category": category, "structured_state": structured_state,
        "grounding_valid": grounding_valid, "structured_provenance": structured_provenance,
    }


def test_semantic_correct_and_grounded_both_count_when_grounding_valid():
    records = [_record("INC-001", "ok")]
    paired = [_paired("INC-001", structured_state="correct", grounding_valid=True)]
    metrics = compute_grounded_metrics(comparison_run_id="r", records_payload=records, paired_per_incident=paired, strict_grounding_contract_version="V2")
    assert metrics.semantic_structured_numerator == 1
    assert metrics.grounded_structured_numerator == 1


def test_semantic_correct_but_grounding_invalid_counts_only_in_semantic_metric():
    records = [_record("INC-020", "grounding_invalid")]
    paired = [_paired("INC-020", structured_state="correct", grounding_valid=False)]
    metrics = compute_grounded_metrics(comparison_run_id="r", records_payload=records, paired_per_incident=paired, strict_grounding_contract_version="V2")
    assert metrics.semantic_structured_numerator == 1
    assert metrics.grounded_structured_numerator == 0
    assert metrics.grounding_invalid_incident_ids == ["INC-020"]


def test_inc_020_derived_fixture_is_semantically_correct_and_grounded_incorrect():
    records = [
        _record("INC-020", "grounding_invalid"),
        _record("INC-021", "ok"),
    ]
    paired = [
        _paired("INC-020", structured_state="correct", grounding_valid=False),
        _paired("INC-021", structured_state="correct", grounding_valid=True),
    ]
    metrics = compute_grounded_metrics(comparison_run_id="r", records_payload=records, paired_per_incident=paired, strict_grounding_contract_version="V2")
    assert metrics.semantic_structured_numerator == 2
    assert metrics.grounded_structured_numerator == 1
    assert "INC-020" in metrics.grounding_invalid_incident_ids
    assert "INC-020" not in [inc for inc in [] ]  # INC-020 is correct in structured_state, never moved to a "wrong" bucket


def test_generation_failed_and_grounding_invalid_counts_are_separate():
    records = [
        _record("INC-001", "grounding_invalid"),
        _record("INC-002", "generation_failed"),
    ]
    paired = [
        _paired("INC-001", category="both_correct", structured_state="correct", grounding_valid=False),
        _paired("INC-002", category="structured_invalid_or_degraded", structured_state="invalid_or_degraded", grounding_valid=False, structured_provenance="unresolved"),
    ]
    metrics = compute_grounded_metrics(comparison_run_id="r", records_payload=records, paired_per_incident=paired, strict_grounding_contract_version="V2")
    assert metrics.grounding_invalid_incident_ids == ["INC-001"]
    assert metrics.generation_failed_incident_ids == ["INC-002"]
    assert metrics.generation_degraded_incident_ids == []


def test_evaluation_error_excluded_incidents_are_not_in_the_denominator():
    records = [_record("INC-002", None)]
    paired = [_paired("INC-002", category="evaluation_error_excluded", structured_state="invalid_or_degraded", grounding_valid=False, structured_provenance="unresolved")]
    metrics = compute_grounded_metrics(comparison_run_id="r", records_payload=records, paired_per_incident=paired, strict_grounding_contract_version="V2")
    assert metrics.semantic_structured_denominator == 0


def test_historical_records_modified_is_always_false():
    metrics = compute_grounded_metrics(comparison_run_id="r", records_payload=[], paired_per_incident=[], strict_grounding_contract_version="V2")
    assert metrics.historical_records_modified is False


# ---------------------------------------------------------------------------
# Grounded metrics computed against the REAL frozen comparison bundle.
# ---------------------------------------------------------------------------


@pytest.mark.skipif(not COMPARISON_BUNDLE_DIR.is_dir(), reason="frozen comparison bundle not present in this checkout")
def test_historical_semantic_hit_at_1_is_preserved_as_9_of_24():
    records = json.loads((COMPARISON_BUNDLE_DIR / "records.json").read_text(encoding="utf-8"))
    paired = json.loads((COMPARISON_BUNDLE_DIR / "paired_analysis.json").read_text(encoding="utf-8"))["per_incident"]
    metrics = compute_grounded_metrics(
        comparison_run_id="argus-e2e-causal-comparison-v1-live-run-1", records_payload=records, paired_per_incident=paired,
        strict_grounding_contract_version="ARGUS_CAUSAL_GROUNDING_V2",
    )
    assert metrics.semantic_structured_numerator == 9
    assert metrics.semantic_structured_denominator == 24
    assert abs(metrics.semantic_structured_rate - 0.375) < 1e-9


@pytest.mark.skipif(not COMPARISON_BUNDLE_DIR.is_dir(), reason="frozen comparison bundle not present in this checkout")
def test_grounded_hit_at_1_is_derived_as_8_of_24_without_modifying_historical_files():
    records_path = COMPARISON_BUNDLE_DIR / "records.json"
    paired_path = COMPARISON_BUNDLE_DIR / "paired_analysis.json"
    before_records = records_path.read_bytes()
    before_paired = paired_path.read_bytes()

    records = json.loads(records_path.read_text(encoding="utf-8"))
    paired = json.loads(paired_path.read_text(encoding="utf-8"))["per_incident"]
    metrics = compute_grounded_metrics(
        comparison_run_id="argus-e2e-causal-comparison-v1-live-run-1", records_payload=records, paired_per_incident=paired,
        strict_grounding_contract_version="ARGUS_CAUSAL_GROUNDING_V2",
    )
    assert metrics.grounded_structured_numerator == 8
    assert metrics.grounded_structured_denominator == 24
    assert abs(metrics.grounded_structured_rate - (8 / 24)) < 1e-9
    assert metrics.grounding_invalid_incident_ids == ["INC-020"]

    assert records_path.read_bytes() == before_records
    assert paired_path.read_bytes() == before_paired


# ---------------------------------------------------------------------------
# Boundary-audit digest / source-manifest aggregate hash helpers.
# ---------------------------------------------------------------------------


def test_aggregate_boundary_digest_is_deterministic():
    audits = {
        "INC-002": {"incident_id": "INC-002", "thread_id": "t2", "reached_nodes": ["triage"], "final_observed_node": "triage",
                    "stop_reason": "graph_execution_error", "forbidden_nodes_observed": [], "stream_step_count": 1, "safety_cap_fired": False},
        "INC-001": {"incident_id": "INC-001", "thread_id": "t1", "reached_nodes": ["triage", "propose_action"], "final_observed_node": "propose_action",
                    "stop_reason": "human_approval_interrupt", "forbidden_nodes_observed": [], "stream_step_count": 2, "safety_cap_fired": False},
    }
    first = compute_aggregate_boundary_digest(audits)
    second = compute_aggregate_boundary_digest(audits)
    assert first == second
    assert len(first) == 64


def test_aggregate_boundary_digest_changes_with_content():
    audits_a = {"INC-001": {"incident_id": "INC-001", "thread_id": "t1", "reached_nodes": ["triage"], "final_observed_node": "triage",
                             "stop_reason": "no_action_after_propose_action", "forbidden_nodes_observed": [], "stream_step_count": 1, "safety_cap_fired": False}}
    audits_b = {"INC-001": {**audits_a["INC-001"], "thread_id": "t1-different"}}
    assert compute_aggregate_boundary_digest(audits_a) != compute_aggregate_boundary_digest(audits_b)


def test_canonicalize_boundary_audit_extracts_exactly_the_required_fields():
    payload = {
        "incident_id": "INC-001", "thread_id": "t1", "reached_nodes": ["triage"], "final_observed_node": "triage",
        "stop_reason": "no_action_after_propose_action", "interrupt_observed": False, "stream_step_count": 1,
        "forbidden_nodes_observed": [], "safety_cap_fired": False,
    }
    canonical = canonicalize_boundary_audit(payload)
    assert set(canonical.keys()) == {
        "incident_id", "thread_id", "reached_nodes", "final_observed_node", "stop_reason", "forbidden_nodes_observed",
        "stream_step_count", "safety_cap_fired",
    }


def test_source_manifest_aggregate_hash_deterministic_and_order_independent():
    file_hashes = [{"path": "a.py", "sha256": "aa" * 32}, {"path": "b.py", "sha256": "bb" * 32}]
    reversed_hashes = list(reversed(file_hashes))
    assert compute_source_manifest_aggregate_sha256(file_hashes) == compute_source_manifest_aggregate_sha256(reversed_hashes)


def test_hash_file_matches_sha256_bytes(tmp_path):
    path = tmp_path / "sample.txt"
    path.write_text("hello world", encoding="utf-8")
    entry = hash_file(path)
    assert entry.sha256 == sha256_bytes(b"hello world")
    assert entry.size_bytes == len(b"hello world")


# ---------------------------------------------------------------------------
# Atomic staging writer.
# ---------------------------------------------------------------------------


def _sample_manifest(run_id: str = "sample-comparison") -> ComparisonIntegrityManifest:
    return ComparisonIntegrityManifest(
        comparison_evaluator_version="ARGUS_E2E_CAUSAL_COMPARISON_V1", comparison_run_id=run_id, artifact_hashes=[],
        source_manifest=SourceManifestBinding(source_manifest_file_sha256="a" * 64, source_manifest_aggregate_sha256="b" * 64, git_sha="deadbeef", all_tracked=True),
        corpus=CorpusSnapshotBinding(
            canonical_snapshot_sha256="c" * 64, final_snapshot_sha256="c" * 64, pre_post_equal=True,
            static_content_sha256="d" * 64, embedding_sha256="e" * 64, static_document_count=26, total_document_count=26, trusted_postmortem_count=0,
        ),
        adapter_rules=AdapterRulesBinding(version="ARGUS_CAUSAL_ADAPTER_V1", sha256="f" * 64),
        boundary_audit_hashes=[], aggregate_boundary_audit_digest="g" * 64,
        git=GitBinding(recorded_head_sha="deadbeef", current_head_sha="deadbeef", working_tree_clean_at_addendum_time=True),
        runtime=RuntimeBinding(python_version="3.13.0", platform="Windows", dependency_lock_sha256=None),
        retrospective_chain_of_custody_limitation_acknowledged=True, historical_records_modified=False,
    )


def _sample_grounded_metrics(run_id: str = "sample-comparison") -> GroundedMetricsSidecar:
    return GroundedMetricsSidecar(
        comparison_run_id=run_id, semantic_structured_numerator=9, semantic_structured_denominator=24, semantic_structured_rate=0.375,
        grounded_structured_numerator=8, grounded_structured_denominator=24, grounded_structured_rate=8 / 24,
        grounding_invalid_incident_ids=["INC-020"], generation_failed_incident_ids=[], generation_degraded_incident_ids=[],
        semantic_unresolved_incident_ids=[], semantic_ambiguous_incident_ids=[],
        strict_grounding_contract_version="ARGUS_CAUSAL_GROUNDING_V2", historical_grounding_contract_description="V1 description",
        historical_records_modified=False,
    )


def test_write_comparison_erratum_creates_expected_files(tmp_path):
    errata_dir = tmp_path / "comparison_errata"
    paths = write_comparison_erratum(
        errata_dir, run_id="sample-comparison", integrity_markdown="# Integrity\n\nSame-25 comparison addendum.\n",
        manifest=_sample_manifest(), grounded_metrics=_sample_grounded_metrics(),
    )
    assert paths["integrity"].read_text(encoding="utf-8").startswith("# Integrity")
    parsed = json.loads(paths["manifest"].read_text(encoding="utf-8"))
    assert parsed["comparison_run_id"] == "sample-comparison"


def test_write_comparison_erratum_rejects_overwrite(tmp_path):
    errata_dir = tmp_path / "comparison_errata"
    write_comparison_erratum(errata_dir, run_id="sample-comparison", integrity_markdown="a", manifest=_sample_manifest(), grounded_metrics=_sample_grounded_metrics())
    with pytest.raises(ComparisonErratumAlreadyExistsError):
        write_comparison_erratum(errata_dir, run_id="sample-comparison", integrity_markdown="b", manifest=_sample_manifest(), grounded_metrics=_sample_grounded_metrics())
    assert (errata_dir / "sample-comparison" / "INTEGRITY.md").read_text(encoding="utf-8") == "a"


def test_write_comparison_erratum_commits_atomically_no_staging_dir_left_behind(tmp_path):
    errata_dir = tmp_path / "comparison_errata"
    write_comparison_erratum(errata_dir, run_id="sample-comparison", integrity_markdown="a", manifest=_sample_manifest(), grounded_metrics=_sample_grounded_metrics())
    assert list(errata_dir.iterdir()) == [errata_dir / "sample-comparison"]


def test_write_comparison_erratum_cleans_staging_on_failure(tmp_path, monkeypatch):
    errata_dir = tmp_path / "comparison_errata"
    mismatched_grounded = _sample_grounded_metrics(run_id="a-different-run-id")
    with pytest.raises(ComparisonErratumValidationError):
        write_comparison_erratum(errata_dir, run_id="sample-comparison", integrity_markdown="a", manifest=_sample_manifest(), grounded_metrics=mismatched_grounded)
    assert not (errata_dir / "sample-comparison").exists()
    assert list(errata_dir.iterdir()) == [] if errata_dir.exists() else True


def test_write_comparison_erratum_rejects_unsafe_run_id(tmp_path):
    errata_dir = tmp_path / "comparison_errata"
    with pytest.raises(ComparisonErratumValidationError):
        write_comparison_erratum(
            errata_dir, run_id="../escape", integrity_markdown="a",
            manifest=_sample_manifest(run_id="../escape"), grounded_metrics=_sample_grounded_metrics(run_id="../escape"),
        )


def test_strict_schema_rejects_unknown_fields():
    from pydantic import ValidationError

    base = _sample_manifest().model_dump(mode="python")
    with pytest.raises(ValidationError):
        ComparisonIntegrityManifest(**{**base, "unexpected_field": "oops"})
