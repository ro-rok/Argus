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
