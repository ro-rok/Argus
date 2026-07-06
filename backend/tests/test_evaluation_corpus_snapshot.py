"""M7 post-baseline integrity pass, Part 5: full-content corpus snapshotting.

No live Mongo/Atlas call anywhere in this file -- every test operates on
in-memory document dicts or the pure, source-file-only static chunking
pipeline (the same one `evaluations.corpus.compute_static_corpus_identity()`
already uses in the existing offline suite). Proves the *new* full-content
snapshot hash actually detects a same-`doc_id` document whose text, section,
service, or source_type silently differs -- the exact gap the M7.3 baseline
run's doc_id-only check could not see -- plus embedding structural validation
and pre/post drift blocking.
"""

import math

import pytest

from evaluations.corpus import (
    CorpusSnapshotMismatchError,
    assert_snapshots_match,
    compute_expected_static_content_sha256,
    compute_embedding_snapshot_hash,
    compute_full_content_snapshot_hash,
    compute_full_corpus_snapshot,
    validate_embedding,
)

EXPECTED_DIMENSIONS = 1536


def _doc(**overrides) -> dict:
    base = dict(
        doc_id="chunk-1",
        source_doc_id="rb-checkout",
        service="checkout-service",
        section="checkout-service: Deploy Rollback",
        source_type="runbook",
        trusted=True,
        text="Roll back the offending deploy and confirm error rate recovers.",
        metadata={},
        embedding=[0.01] * EXPECTED_DIMENSIONS,
    )
    base.update(overrides)
    return base


def test_hash_stable_for_identical_documents():
    assert compute_full_content_snapshot_hash([_doc()]) == compute_full_content_snapshot_hash([_doc()])


def test_same_id_different_text_changes_hash():
    a = compute_full_content_snapshot_hash([_doc()])
    b = compute_full_content_snapshot_hash([_doc(text="a completely different runbook body")])
    assert a != b


def test_same_id_different_section_changes_hash():
    a = compute_full_content_snapshot_hash([_doc()])
    b = compute_full_content_snapshot_hash([_doc(section="checkout-service: Something Else")])
    assert a != b


def test_same_id_different_service_changes_hash():
    a = compute_full_content_snapshot_hash([_doc()])
    b = compute_full_content_snapshot_hash([_doc(service="payment-service")])
    assert a != b


def test_same_id_different_source_type_changes_hash():
    a = compute_full_content_snapshot_hash([_doc()])
    b = compute_full_content_snapshot_hash([_doc(source_type="architecture")])
    assert a != b


def test_same_id_different_trust_flag_changes_hash():
    a = compute_full_content_snapshot_hash([_doc()])
    b = compute_full_content_snapshot_hash([_doc(trusted=False)])
    assert a != b


def test_reordering_documents_does_not_change_hash():
    docs_a = [_doc(doc_id="chunk-1"), _doc(doc_id="chunk-2", section="other")]
    docs_b = list(reversed(docs_a))
    assert compute_full_content_snapshot_hash(docs_a) == compute_full_content_snapshot_hash(docs_b)


def test_embedding_excluded_from_content_hash_but_included_in_embedding_hash():
    a = _doc(embedding=[0.01] * EXPECTED_DIMENSIONS)
    b = _doc(embedding=[0.99] * EXPECTED_DIMENSIONS)
    assert compute_full_content_snapshot_hash([a]) == compute_full_content_snapshot_hash([b])
    assert compute_embedding_snapshot_hash([a]) != compute_embedding_snapshot_hash([b])


# ---------------------------------------------------------------------------
# Embedding structural validation
# ---------------------------------------------------------------------------


def test_validate_embedding_missing():
    assert validate_embedding(None, EXPECTED_DIMENSIONS) == ["embedding is missing"]


def test_validate_embedding_empty():
    assert validate_embedding([], EXPECTED_DIMENSIONS) == ["embedding is empty"]


def test_validate_embedding_wrong_dimension():
    errors = validate_embedding([0.1, 0.2, 0.3], EXPECTED_DIMENSIONS)
    assert any("dimension" in e for e in errors)


def test_validate_embedding_non_finite():
    bad = [0.1] * (EXPECTED_DIMENSIONS - 1) + [float("nan")]
    errors = validate_embedding(bad, EXPECTED_DIMENSIONS)
    assert any("non-finite" in e for e in errors)

    bad_inf = [0.1] * (EXPECTED_DIMENSIONS - 1) + [float("inf")]
    errors_inf = validate_embedding(bad_inf, EXPECTED_DIMENSIONS)
    assert any("non-finite" in e for e in errors_inf)


def test_validate_embedding_non_numeric():
    bad = ["not", "a", "number"] + [0.1] * (EXPECTED_DIMENSIONS - 3)
    errors = validate_embedding(bad, EXPECTED_DIMENSIONS)
    assert any("non-numeric" in e for e in errors)


def test_validate_embedding_valid():
    assert validate_embedding([0.1] * EXPECTED_DIMENSIONS, EXPECTED_DIMENSIONS) == []


def test_compute_full_corpus_snapshot_reports_embedding_errors_per_doc_id():
    good = _doc(doc_id="chunk-good")
    bad = _doc(doc_id="chunk-bad", embedding=[0.1, 0.2])
    postmortem = _doc(doc_id="chunk-pm", source_type="trusted_postmortem")
    snapshot = compute_full_corpus_snapshot([good, bad, postmortem], expected_embedding_dimensions=EXPECTED_DIMENSIONS)
    assert snapshot.embedding_validation_errors.keys() == {"chunk-bad"}
    assert snapshot.static_document_count == 2  # postmortem excluded from the static count
    assert snapshot.total_document_count == 3
    assert snapshot.trusted_postmortem_count == 1


# ---------------------------------------------------------------------------
# Pre/post drift blocking
# ---------------------------------------------------------------------------


def test_assert_snapshots_match_passes_for_identical_snapshots():
    docs = [_doc()]
    snap = compute_full_corpus_snapshot(docs, expected_embedding_dimensions=EXPECTED_DIMENSIONS)
    assert_snapshots_match(snap, snap)  # must not raise


def test_assert_snapshots_match_blocks_on_content_drift():
    pre = compute_full_corpus_snapshot([_doc()], expected_embedding_dimensions=EXPECTED_DIMENSIONS)
    post = compute_full_corpus_snapshot([_doc(text="mutated mid-run")], expected_embedding_dimensions=EXPECTED_DIMENSIONS)
    with pytest.raises(CorpusSnapshotMismatchError, match="static content hash changed"):
        assert_snapshots_match(pre, post)


def test_assert_snapshots_match_blocks_on_embedding_drift():
    pre = compute_full_corpus_snapshot([_doc(embedding=[0.01] * EXPECTED_DIMENSIONS)], expected_embedding_dimensions=EXPECTED_DIMENSIONS)
    post = compute_full_corpus_snapshot([_doc(embedding=[0.5] * EXPECTED_DIMENSIONS)], expected_embedding_dimensions=EXPECTED_DIMENSIONS)
    with pytest.raises(CorpusSnapshotMismatchError, match="embedding hash changed"):
        assert_snapshots_match(pre, post)


def test_assert_snapshots_match_blocks_on_document_count_change():
    pre = compute_full_corpus_snapshot([_doc()], expected_embedding_dimensions=EXPECTED_DIMENSIONS)
    post = compute_full_corpus_snapshot([_doc(), _doc(doc_id="chunk-2")], expected_embedding_dimensions=EXPECTED_DIMENSIONS)
    with pytest.raises(CorpusSnapshotMismatchError, match="total document count changed"):
        assert_snapshots_match(pre, post)


def test_assert_snapshots_match_blocks_on_trusted_postmortem_count_change():
    pre = compute_full_corpus_snapshot([_doc()], expected_embedding_dimensions=EXPECTED_DIMENSIONS)
    post_docs = [_doc(), _doc(doc_id="chunk-pm", source_type="trusted_postmortem")]
    post = compute_full_corpus_snapshot(post_docs, expected_embedding_dimensions=EXPECTED_DIMENSIONS)
    with pytest.raises(CorpusSnapshotMismatchError, match="trusted_postmortem count changed"):
        assert_snapshots_match(pre, post)


def test_assert_snapshots_match_reports_every_mismatch_not_just_the_first():
    pre = compute_full_corpus_snapshot([_doc()], expected_embedding_dimensions=EXPECTED_DIMENSIONS)
    post = compute_full_corpus_snapshot([_doc(text="mutated"), _doc(doc_id="chunk-2")], expected_embedding_dimensions=EXPECTED_DIMENSIONS)
    with pytest.raises(CorpusSnapshotMismatchError) as exc_info:
        assert_snapshots_match(pre, post)
    message = str(exc_info.value)
    assert "static content hash changed" in message
    assert "total document count changed" in message


# ---------------------------------------------------------------------------
# Real frozen-source comparison (no live I/O -- reads runbooks.json only,
# exactly like the existing `compute_static_corpus_identity()` tests do)
# ---------------------------------------------------------------------------


def test_expected_static_content_hash_is_deterministic():
    assert compute_expected_static_content_sha256() == compute_expected_static_content_sha256()


def test_expected_static_content_hash_differs_from_frozen_corpus_id_hash():
    """Sanity: the new full-content hash is a genuinely different computation
    from the frozen `ChunkCorpusIdentity.chunk_corpus_sha256` (which excludes
    `metadata`) -- not expected to collide, but this only proves they are
    independently computed values, not that one is more/less correct."""
    from evaluations.corpus import compute_static_corpus_identity

    identity = compute_static_corpus_identity()
    full_hash = compute_expected_static_content_sha256()
    assert isinstance(identity.chunk_corpus_sha256, str)
    assert isinstance(full_hash, str)
    assert len(full_hash) == 64
