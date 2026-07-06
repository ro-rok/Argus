"""M7 final integrity closure, Fix 2: canonical corpus snapshot enforcement
across every resumed invocation of one evaluation run -- not just a single
invocation's own pre/post comparison. All document dicts are in-memory
fixtures; no live Mongo/Atlas call anywhere in this file.
"""

import json

import pytest

from evaluations.corpus import CorpusSnapshotMismatchError, compute_full_corpus_snapshot, require_canonical_corpus_snapshot

EXPECTED_DIMENSIONS = 1536


def _doc(**overrides) -> dict:
    base = dict(
        doc_id="chunk-1", source_doc_id="rb-checkout", service="checkout-service",
        section="checkout-service: Deploy Rollback", source_type="runbook", trusted=True,
        text="Roll back the offending deploy and confirm error rate recovers.",
        metadata={}, embedding=[0.01] * EXPECTED_DIMENSIONS,
    )
    base.update(overrides)
    return base


def _snapshot(docs):
    return compute_full_corpus_snapshot(docs, expected_embedding_dimensions=EXPECTED_DIMENSIONS)


def test_first_invocation_establishes_canonical_snapshot(tmp_path):
    progress_dir = tmp_path / ".run.progress"
    snap = _snapshot([_doc()])
    result = require_canonical_corpus_snapshot(progress_dir, snap)
    assert result.static_content_sha256 == snap.static_content_sha256
    assert (progress_dir / "canonical_corpus_snapshot.json").exists()


def test_resume_with_identical_corpus_passes(tmp_path):
    progress_dir = tmp_path / ".run.progress"
    require_canonical_corpus_snapshot(progress_dir, _snapshot([_doc()]))
    # A second invocation re-fetching the identical live corpus must pass.
    result = require_canonical_corpus_snapshot(progress_dir, _snapshot([_doc()]))
    assert result.static_content_sha256 == _snapshot([_doc()]).static_content_sha256


def test_resume_after_text_mutation_fails(tmp_path):
    progress_dir = tmp_path / ".run.progress"
    require_canonical_corpus_snapshot(progress_dir, _snapshot([_doc()]))
    with pytest.raises(CorpusSnapshotMismatchError, match="static content hash changed"):
        require_canonical_corpus_snapshot(progress_dir, _snapshot([_doc(text="mutated mid-run")]))


def test_resume_after_embedding_mutation_fails(tmp_path):
    progress_dir = tmp_path / ".run.progress"
    require_canonical_corpus_snapshot(progress_dir, _snapshot([_doc(embedding=[0.01] * EXPECTED_DIMENSIONS)]))
    with pytest.raises(CorpusSnapshotMismatchError, match="embedding hash changed"):
        require_canonical_corpus_snapshot(progress_dir, _snapshot([_doc(embedding=[0.99] * EXPECTED_DIMENSIONS)]))


def test_resume_after_document_count_change_fails(tmp_path):
    progress_dir = tmp_path / ".run.progress"
    require_canonical_corpus_snapshot(progress_dir, _snapshot([_doc()]))
    with pytest.raises(CorpusSnapshotMismatchError, match="total document count changed"):
        require_canonical_corpus_snapshot(progress_dir, _snapshot([_doc(), _doc(doc_id="chunk-2")]))


def test_resume_after_trusted_postmortem_count_change_fails(tmp_path):
    progress_dir = tmp_path / ".run.progress"
    require_canonical_corpus_snapshot(progress_dir, _snapshot([_doc()]))
    with pytest.raises(CorpusSnapshotMismatchError, match="trusted_postmortem count changed"):
        require_canonical_corpus_snapshot(
            progress_dir, _snapshot([_doc(), _doc(doc_id="chunk-pm", source_type="trusted_postmortem")])
        )


def test_finalization_check_fails_if_final_corpus_differs_from_canonical(tmp_path):
    """Simulates the run_live_benchmark.py final-check call: capture a final
    snapshot at the very end and compare it to the already-established
    canonical, exactly like a mid-run pre/post check but scoped to the whole
    run's lifetime instead of one invocation."""
    from evaluations.corpus import assert_snapshots_match

    progress_dir = tmp_path / ".run.progress"
    canonical = require_canonical_corpus_snapshot(progress_dir, _snapshot([_doc()]))
    final_snapshot = _snapshot([_doc(text="drifted after the run finished")])
    with pytest.raises(CorpusSnapshotMismatchError):
        assert_snapshots_match(canonical, final_snapshot)


def test_canonical_snapshot_file_is_never_overwritten_by_a_mismatched_attempt(tmp_path):
    progress_dir = tmp_path / ".run.progress"
    require_canonical_corpus_snapshot(progress_dir, _snapshot([_doc()]))
    path = progress_dir / "canonical_corpus_snapshot.json"
    before = json.loads(path.read_text(encoding="utf-8"))

    with pytest.raises(CorpusSnapshotMismatchError):
        require_canonical_corpus_snapshot(progress_dir, _snapshot([_doc(text="an entirely different corpus")]))

    after = json.loads(path.read_text(encoding="utf-8"))
    assert before == after
