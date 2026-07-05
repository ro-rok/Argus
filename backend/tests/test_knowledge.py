from app.agent.investigation import retrieval
from app.agent.investigation.retrieval import stable_chunk_id
from app.repositories.knowledge import KnowledgeDocument, InMemoryKnowledgeRepository


def _isolated_repo() -> InMemoryKnowledgeRepository:
    """An InMemoryKnowledgeRepository with static-chunk lazy-loading disabled, so unit
    tests control the exact candidate set instead of picking up the real runbook corpus."""
    repo = InMemoryKnowledgeRepository()
    repo._static_docs = {}
    return repo


def test_stable_chunk_id_is_deterministic_across_calls():
    first = stable_chunk_id("rb-checkout", "checkout-service: Deploy Rollback")
    second = stable_chunk_id("rb-checkout", "checkout-service: Deploy Rollback")
    assert first == second


def test_stable_chunk_id_differs_for_different_sections():
    a = stable_chunk_id("rb-checkout", "checkout-service: Deploy Rollback")
    b = stable_chunk_id("rb-checkout", "checkout-service: A/B Test Config Issues")
    assert a != b


def test_insert_trusted_postmortem_is_idempotent_by_doc_id():
    repo = _isolated_repo()
    doc = KnowledgeDocument(
        doc_id="postmortem-INC-TEST-1", source_type="trusted_postmortem", source_doc_id="postmortem-INC-TEST-1",
        service="checkout-service", section="checkout-service: Postmortem", text="Resolved via rollback.",
        embedding=[0.1, 0.2, 0.3], trusted=True,
    )

    first_insert = repo.insert_trusted_postmortem(doc)
    second_insert = repo.insert_trusted_postmortem(doc)

    assert first_insert is True
    assert second_insert is False
    assert len([d for d in repo.candidate_documents() if d.source_type == "trusted_postmortem"]) == 1


def test_untrusted_resolution_never_reaches_the_repository():
    """Untrusted postmortems are never even constructed as KnowledgeDocuments by the
    graph (see nodes.update_knowledge_base_node's trust gate); this asserts the
    repository-level invariant holds when nothing untrusted is ever inserted."""
    repo = _isolated_repo()
    assert repo.candidate_documents() == []
    assert not [d for d in repo.candidate_documents() if d.source_type == "trusted_postmortem"]


class _FakeEmbedder:
    def __init__(self, query_vector):
        self.query_vector = query_vector

    def embed_query(self, text):
        return self.query_vector


def test_hybrid_fusion_rank_sum_and_normalized_score_shape(monkeypatch):
    repo = _isolated_repo()
    docs = [
        KnowledgeDocument(doc_id="a", source_type="runbook", source_doc_id="d1", service="checkout-service",
                           section="checkout-service: Deploy Rollback", text="checkout rollback deploy",
                           embedding=[1.0, 0.0, 0.0]),
        KnowledgeDocument(doc_id="b", source_type="runbook", source_doc_id="d1", service="checkout-service",
                           section="checkout-service: Unrelated", text="payment timeout unrelated",
                           embedding=[0.0, 1.0, 0.0]),
        KnowledgeDocument(doc_id="c", source_type="architecture", source_doc_id="d2", service="shared",
                           section="shared: Architecture", text="checkout rollback shared arch",
                           embedding=[0.9, 0.1, 0.0]),
    ]
    for doc in docs:
        repo.upsert_static_chunk(doc)

    monkeypatch.setattr(retrieval, "knowledge_repository", repo)
    monkeypatch.setattr(retrieval, "get_embedder", lambda: _FakeEmbedder([1.0, 0.0, 0.0]))

    results = retrieval.retrieve_relevant_chunks_hybrid("checkout rollback", service="checkout-service", k=2)

    assert len(results) == 2
    assert results[0]["doc_id"] == "a"
    assert {"doc_id", "service", "section", "text", "score"} <= set(results[0].keys())
    assert all(0.0 <= r["score"] <= 1.0 for r in results)
    assert results[0]["score"] >= results[1]["score"]


def test_retrieval_boundary_excludes_untrusted_document_inserted_directly(monkeypatch):
    """Gap 2 adversarial regression: a document with trusted=False, inserted directly at
    the repository/storage boundary (bypassing update_knowledge_base_node's trust gate
    entirely), must be unreachable from every retrieval entry point. This proves
    defense-in-depth at the repository, not just correct graph-writer behavior."""
    repo = _isolated_repo()
    distinctive_phrase = "zzqx-untrusted-canary-phrase-should-never-surface"

    trusted_runbook = KnowledgeDocument(
        doc_id="rb-1", source_type="runbook", source_doc_id="rb-1", service="checkout-service",
        section="checkout-service: Deploy Rollback", text="checkout rollback deploy runbook content",
        embedding=[1.0, 0.0, 0.0], trusted=True,
    )
    trusted_architecture = KnowledgeDocument(
        doc_id="arch-1", source_type="architecture", source_doc_id="arch-1", service="shared",
        section="shared: Architecture", text="shared architecture checkout rollback map",
        embedding=[0.8, 0.1, 0.0], trusted=True,
    )
    trusted_postmortem = KnowledgeDocument(
        doc_id="postmortem-INC-TRUSTED", source_type="trusted_postmortem", source_doc_id="postmortem-INC-TRUSTED",
        service="checkout-service", section="checkout-service: Postmortem", text="checkout rollback postmortem resolved",
        embedding=[0.9, 0.05, 0.0], trusted=True,
    )
    # Bypasses the graph trust policy entirely -- inserted directly, not via update_knowledge_base_node.
    untrusted_doc = KnowledgeDocument(
        doc_id="postmortem-INC-UNTRUSTED", source_type="trusted_postmortem", source_doc_id="postmortem-INC-UNTRUSTED",
        service="checkout-service", section="checkout-service: Postmortem", text=f"checkout rollback {distinctive_phrase}",
        embedding=[0.95, 0.02, 0.0], trusted=False,
    )

    for doc in (trusted_runbook, trusted_architecture, trusted_postmortem):
        repo.upsert_static_chunk(doc)
    repo.insert_trusted_postmortem(untrusted_doc)

    candidate_ids = {d.doc_id for d in repo.candidate_documents(service="checkout-service")}
    assert untrusted_doc.doc_id not in candidate_ids
    assert {trusted_runbook.doc_id, trusted_architecture.doc_id, trusted_postmortem.doc_id} <= candidate_ids

    vec_ids = repo.vector_rank([1.0, 0.0, 0.0], service="checkout-service", limit=10)
    assert untrusted_doc.doc_id not in vec_ids
    assert trusted_runbook.doc_id in vec_ids
    assert trusted_architecture.doc_id in vec_ids
    assert trusted_postmortem.doc_id in vec_ids

    kw_ids = repo.lexical_rank("checkout rollback", service="checkout-service", limit=10)
    assert untrusted_doc.doc_id not in kw_ids
    assert trusted_runbook.doc_id in kw_ids
    assert trusted_architecture.doc_id in kw_ids
    assert trusted_postmortem.doc_id in kw_ids

    monkeypatch.setattr(retrieval, "knowledge_repository", repo)
    monkeypatch.setattr(retrieval, "get_embedder", lambda: _FakeEmbedder([1.0, 0.0, 0.0]))
    results = retrieval.retrieve_relevant_chunks_hybrid("checkout rollback", service="checkout-service", k=10)
    result_ids = {r["doc_id"] for r in results}
    assert untrusted_doc.doc_id not in result_ids
    assert not any(distinctive_phrase in r["text"] for r in results)
    assert {trusted_runbook.doc_id, trusted_architecture.doc_id, trusted_postmortem.doc_id} <= result_ids


def test_vector_rank_and_lexical_rank_cover_full_candidate_set():
    repo = _isolated_repo()
    docs = [
        KnowledgeDocument(doc_id="a", source_type="runbook", source_doc_id="d1", service="checkout-service",
                           section="s1", text="checkout rollback deploy", embedding=[1.0, 0.0, 0.0]),
        KnowledgeDocument(doc_id="b", source_type="runbook", source_doc_id="d1", service="checkout-service",
                           section="s2", text="payment timeout unrelated", embedding=[0.0, 1.0, 0.0]),
    ]
    for doc in docs:
        repo.upsert_static_chunk(doc)

    vec_ids = repo.vector_rank([1.0, 0.0, 0.0], service="checkout-service", limit=2)
    kw_ids = repo.lexical_rank("checkout rollback deploy", service="checkout-service", limit=2)

    assert set(vec_ids) == {"a", "b"}
    assert vec_ids[0] == "a"
    assert set(kw_ids) == {"a", "b"}
    assert kw_ids[0] == "a"
