"""M7 post-baseline integrity pass, Part 4: `evaluations.report`'s Limitations
section must be derived from explicit typed execution metadata, not one
hardcoded paragraph that assumes every run is an offline fixture run -- the
exact defect discovered in the already-frozen `ARGUS_E2E_BASELINE_V1` report
(see `evaluations/errata/argus-e2e-baseline-v1-live-run-1/ERRATUM.md`).

No live provider/infrastructure call anywhere in this file. Does not touch,
regenerate, or compare against the already-persisted
`backend/evaluations/runs/argus-e2e-baseline-v1-live-run-1/report.md`.
"""

import pytest
from pydantic import ValidationError

from evaluations.artifacts import EvaluationExecutionMetadata, build_run_metadata
from evaluations.engine import evaluate_records
from evaluations.fixtures import ALL_FIXTURE_RECORDS
from evaluations.report import render_report
from evaluations.schemas import RESERVED_BASELINE_EVALUATOR_VERSION

_OFFLINE_ONLY_SENTENCES = (
    "This report reflects the offline M7.2 evaluation engine exercised",
    "No Groq, OpenAI, MongoDB Atlas, Redis, or ARQ call was made",
)


def _build(run_mode: str, evaluator_version: str, execution: EvaluationExecutionMetadata | None):
    result = evaluate_records(
        ALL_FIXTURE_RECORDS,
        evaluator_version=evaluator_version,
        evaluation_run_id="test-run-execution-metadata",
        dataset_version="fixture-v1",
        corpus_identifier="fixture-corpus",
        timestamp="2026-07-06T00:00:00Z",
        run_mode=run_mode,
    )
    metadata = build_run_metadata(
        evaluation_run_id="test-run-execution-metadata",
        timestamp="2026-07-06T00:00:00Z",
        evaluator_version=evaluator_version,
        dataset_version="fixture-v1",
        manifest_version="v1",
        corpus_identifier="fixture-corpus",
        execution=execution,
    )
    return render_report(result.summary, metadata, result.scored_records)


def test_legacy_none_execution_reproduces_original_offline_only_wording():
    """Regression lock: a caller that never sets `execution` (every M7.2-era
    caller, and whatever produced the already-frozen `ARGUS_E2E_BASELINE_V1`
    report) must get byte-identical Limitations wording to before this pass."""
    report = _build("offline_fixture", "ARGUS_E2E_OFFLINE_FIXTURE_V1", execution=None)
    for sentence in _OFFLINE_ONLY_SENTENCES:
        assert sentence in report


def test_offline_fixture_execution_metadata_still_says_not_a_live_run():
    execution = EvaluationExecutionMetadata(
        run_mode="offline_fixture", live_graph_executed=False, external_services_exercised=[],
        retrieval_mode="offline_in_memory", artifact_kind="offline_fixture",
    )
    report = _build("offline_fixture", "ARGUS_E2E_OFFLINE_FIXTURE_V1", execution=execution)
    limitations = report.split("## Limitations", 1)[1]
    assert "**not** a live Argus benchmark run" in limitations
    assert "does **not** establish" in limitations
    assert "**establishes** `ARGUS_E2E_BASELINE_V1`" not in limitations


def test_live_baseline_report_cannot_contain_any_offline_only_sentence():
    execution = EvaluationExecutionMetadata(
        run_mode="live_baseline", live_graph_executed=True,
        external_services_exercised=["groq", "openai_embeddings", "mongodb_atlas", "redis_checkpointer"],
        retrieval_mode="live_atlas_static", artifact_kind="live_baseline",
    )
    report = _build("live_baseline", RESERVED_BASELINE_EVALUATOR_VERSION, execution=execution)
    for sentence in _OFFLINE_ONLY_SENTENCES:
        assert sentence not in report
    limitations = report.split("## Limitations", 1)[1]
    assert "**establishes** `ARGUS_E2E_BASELINE_V1`" in limitations
    assert "groq" in limitations and "mongodb_atlas" in limitations
    assert "Retrieval isolation mode: live_atlas_static" in limitations


def test_live_nonbaseline_report_cannot_claim_a_baseline_was_established():
    execution = EvaluationExecutionMetadata(
        run_mode="live_nonbaseline", live_graph_executed=True,
        external_services_exercised=["groq", "openai_embeddings"],
        retrieval_mode="live_atlas_static", artifact_kind="live_nonbaseline",
    )
    report = _build("live_nonbaseline", "ARGUS_E2E_DEBUG_V1", execution=execution)
    for sentence in _OFFLINE_ONLY_SENTENCES:
        assert sentence not in report
    limitations = report.split("## Limitations", 1)[1]
    assert "does **not** establish a frozen baseline" in limitations
    assert "**establishes** `ARGUS_E2E_BASELINE_V1`" not in limitations


def test_report_is_still_deterministic_with_execution_metadata_present():
    execution = EvaluationExecutionMetadata(
        run_mode="live_baseline", live_graph_executed=True,
        external_services_exercised=["groq"], retrieval_mode="live_atlas_static", artifact_kind="live_baseline",
    )
    a = _build("live_baseline", RESERVED_BASELINE_EVALUATOR_VERSION, execution=execution)
    b = _build("live_baseline", RESERVED_BASELINE_EVALUATOR_VERSION, execution=execution)
    assert a == b


def test_evaluation_execution_metadata_forbids_unknown_fields():
    valid_kwargs = dict(
        run_mode="live_baseline", live_graph_executed=True, external_services_exercised=["groq"],
        retrieval_mode="live_atlas_static", artifact_kind="live_baseline",
    )
    EvaluationExecutionMetadata(**valid_kwargs)  # sanity: valid construction succeeds
    with pytest.raises(ValidationError):
        EvaluationExecutionMetadata(**valid_kwargs, unexpected_field="oops")


def test_run_metadata_execution_field_defaults_to_none():
    metadata = build_run_metadata(
        evaluation_run_id="x", timestamp="t", evaluator_version="v", dataset_version="d",
        manifest_version="m", corpus_identifier="c",
    )
    assert metadata.execution is None
