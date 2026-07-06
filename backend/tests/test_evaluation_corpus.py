"""Fix 5: chunk-level corpus identity tests.

Proves corpus identity is built from the actual static chunk records the
accepted chunking pipeline produces (doc_id, source_doc_id, service, section,
source_type, trusted, text), not merely a hash of the source JSON file -- so a
chunking-code change that alters the retrievable corpus without touching
runbooks.json is detectable. No live provider or infrastructure.
"""

import copy

from evaluations.corpus import compute_chunk_corpus_identity, compute_static_corpus_identity

BASE_CHUNKS = [
    {
        "doc_id": "chunk-aaaa",
        "source_doc_id": "rb-checkout",
        "service": "checkout-service",
        "section": "checkout-service: Deploy Rollback",
        "source_type": "runbook",
        "trusted": True,
        "text": "If a deploy correlates with a sudden error-rate spike, roll back.",
    },
    {
        "doc_id": "chunk-bbbb",
        "source_doc_id": "rb-payment",
        "service": "payment-service",
        "section": "payment-service: Upstream Gateway Degradation",
        "source_type": "runbook",
        "trusted": True,
        "text": "Check PayFlow's status page first.",
    },
]


def _identity(chunks):
    return compute_chunk_corpus_identity(chunks, source_document_count=2, source_json_sha256="deadbeef")


def test_identity_is_deterministic():
    a = _identity(copy.deepcopy(BASE_CHUNKS))
    b = _identity(copy.deepcopy(BASE_CHUNKS))
    assert a == b


def test_reordering_input_documents_does_not_change_identity():
    reordered = list(reversed(copy.deepcopy(BASE_CHUNKS)))
    assert _identity(BASE_CHUNKS) == _identity(reordered)


def test_changing_one_chunk_text_changes_identity():
    mutated = copy.deepcopy(BASE_CHUNKS)
    mutated[0]["text"] = "Completely different recovery guidance."
    assert _identity(BASE_CHUNKS).chunk_corpus_sha256 != _identity(mutated).chunk_corpus_sha256


def test_changing_one_section_changes_identity():
    mutated = copy.deepcopy(BASE_CHUNKS)
    mutated[0]["section"] = "checkout-service: Something Else"
    assert _identity(BASE_CHUNKS).chunk_corpus_sha256 != _identity(mutated).chunk_corpus_sha256


def test_changing_one_stable_chunk_id_changes_identity():
    mutated = copy.deepcopy(BASE_CHUNKS)
    mutated[0]["doc_id"] = "chunk-zzzz-different"
    assert _identity(BASE_CHUNKS).chunk_corpus_sha256 != _identity(mutated).chunk_corpus_sha256


def test_changing_source_type_changes_identity():
    mutated = copy.deepcopy(BASE_CHUNKS)
    mutated[0]["source_type"] = "architecture"
    assert _identity(BASE_CHUNKS).chunk_corpus_sha256 != _identity(mutated).chunk_corpus_sha256


def test_changing_trusted_flag_changes_identity():
    mutated = copy.deepcopy(BASE_CHUNKS)
    mutated[0]["trusted"] = False
    assert _identity(BASE_CHUNKS).chunk_corpus_sha256 != _identity(mutated).chunk_corpus_sha256


def test_chunk_count_change_changes_identity():
    fewer = copy.deepcopy(BASE_CHUNKS)[:1]
    assert _identity(BASE_CHUNKS).chunk_corpus_sha256 != _identity(fewer).chunk_corpus_sha256
    assert _identity(BASE_CHUNKS).static_chunk_count == 2
    assert _identity(fewer).static_chunk_count == 1


def test_corpus_id_derived_from_chunk_hash_not_only_source_file_hash():
    identity = _identity(BASE_CHUNKS)
    assert identity.corpus_id == f"static-chunks-v1-{identity.chunk_corpus_sha256[:16]}"
    assert identity.source_json_sha256 == "deadbeef"
    assert identity.corpus_id != f"static-chunks-v1-{identity.source_json_sha256[:16]}"


def test_embeddings_are_not_part_of_the_primary_hash():
    with_embedding = copy.deepcopy(BASE_CHUNKS)
    with_embedding[0]["embedding"] = [0.1, 0.2, 0.3]
    assert _identity(BASE_CHUNKS).chunk_corpus_sha256 == _identity(with_embedding).chunk_corpus_sha256


def test_real_static_corpus_identity_matches_accepted_baseline_counts():
    """Regression guard against the real frozen corpus, built through the actual
    accepted chunking pipeline (chunk_by_section + stable_chunk_id) -- not a
    synthetic fixture. Matches the accepted M6 baseline (7 runbook/architecture
    documents, 26 static chunks)."""
    identity = compute_static_corpus_identity()
    assert identity.source_document_count == 7
    assert identity.static_chunk_count == 26
    assert identity.chunking_policy_id == "section_header_split_v1"
    assert identity.embedding_model_identifier == "text-embedding-3-small"
    assert identity.expected_vector_dimensions == 1536
    assert identity.corpus_id.startswith("static-chunks-v1-")


def test_real_static_corpus_identity_is_deterministic_across_calls():
    assert compute_static_corpus_identity() == compute_static_corpus_identity()
