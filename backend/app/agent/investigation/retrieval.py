import hashlib
import json
import re
from functools import lru_cache

from langchain_openai import OpenAIEmbeddings

from app.core.config import get_settings
from app.repositories.knowledge import KnowledgeDocument, knowledge_repository


def chunk_by_section(doc: dict) -> list[dict]:
    parts = re.split(r"(?m)^## ", doc["content"])
    chunks = []
    for part in parts:
        if not part.strip():
            continue
        section_name, _, body = part.partition("\n")
        chunks.append({
            "doc_id": doc["doc_id"],
            "service": doc["service"],
            "section": f"{doc['service']}: {section_name.strip()}",
            "text": f"{section_name.strip()}\n{body.strip()}",
        })
    return chunks


@lru_cache
def load_base_chunks() -> tuple[dict, ...]:
    path = get_settings().data_dir / "runbooks.json"
    with path.open(encoding="utf-8") as handle:
        runbooks = json.load(handle)
    return tuple(chunk for runbook in runbooks for chunk in chunk_by_section(runbook))


def stable_chunk_id(doc_id: str, section: str) -> str:
    digest = hashlib.sha256(f"{doc_id}::{section}".encode("utf-8")).hexdigest()[:16]
    return f"chunk-{digest}"


@lru_cache
def get_embedder():
    settings = get_settings()
    return OpenAIEmbeddings(model=settings.embedding_model, api_key=settings.openai_api_key)


def retrieve_relevant_chunks_hybrid(query: str, service: str | None = None, k: int = 3) -> list[dict]:
    candidates = knowledge_repository.candidate_documents(service)
    if not candidates:
        return []

    candidate_count = len(candidates)
    query_embedding = get_embedder().embed_query(query)
    vector_ids = knowledge_repository.vector_rank(query_embedding, service, limit=candidate_count)
    lexical_ids = knowledge_repository.lexical_rank(query, service, limit=candidate_count)

    vector_rank_of = {doc_id: rank for rank, doc_id in enumerate(vector_ids)}
    lexical_rank_of = {doc_id: rank for rank, doc_id in enumerate(lexical_ids)}
    worst_rank = candidate_count

    scored = []
    for doc in candidates:
        vec_rank = vector_rank_of.get(doc.doc_id, worst_rank)
        kw_rank = lexical_rank_of.get(doc.doc_id, worst_rank)
        scored.append((doc, vec_rank + kw_rank))

    scored.sort(key=lambda item: item[1])
    max_rank = float(max((fused for _, fused in scored), default=1.0))

    results = []
    for doc, fused_rank in scored[:k]:
        results.append({
            "doc_id": doc.doc_id,
            "service": doc.service,
            "section": doc.section,
            "text": doc.text,
            "score": 1.0 - (float(fused_rank) / max(max_rank, 1.0)),
        })
    return results


def add_trusted_postmortem_chunk(chunk: dict) -> bool:
    # Embedding is deferred to the repository: InMemoryKnowledgeRepository embeds lazily on
    # first retrieval (matching static-chunk behavior, keeping offline tests OpenAI-free);
    # MongoKnowledgeRepository embeds eagerly at insert time since Atlas Vector Search needs
    # the embedding present in the persisted document.
    doc = KnowledgeDocument(
        doc_id=chunk["doc_id"],
        source_type="trusted_postmortem",
        source_doc_id=chunk["doc_id"],
        service=chunk["service"],
        section=chunk["section"],
        text=chunk["text"],
        trusted=True,
        metadata={"trust_level": chunk.get("trust_level", "high")},
    )
    return knowledge_repository.insert_trusted_postmortem(doc)
