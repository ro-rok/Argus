import json
import re
from functools import lru_cache

import numpy as np
from langchain_openai import OpenAIEmbeddings

from app.core.config import get_settings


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


POSTMORTEM_CHUNKS: list[dict] = []


def load_chunks() -> tuple[dict, ...]:
    return load_base_chunks() + tuple(POSTMORTEM_CHUNKS)


def _terms(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9_]+", text.lower()))


def keyword_score(query: str, text: str) -> float:
    query_terms = _terms(query)
    text_terms = _terms(text)
    return len(query_terms & text_terms) / len(query_terms) if query_terms else 0.0


@lru_cache
def get_embedder():
    settings = get_settings()
    return OpenAIEmbeddings(model=settings.embedding_model, api_key=settings.openai_api_key)


@lru_cache
def get_chunk_vectors() -> np.ndarray:
    chunks = load_chunks()
    return np.array(get_embedder().embed_documents([chunk["text"] for chunk in chunks]))


def add_trusted_postmortem_chunk(chunk: dict) -> None:
    POSTMORTEM_CHUNKS.append(chunk)
    get_chunk_vectors.cache_clear()


def retrieve_relevant_chunks_hybrid(query: str, service: str | None = None, k: int = 3) -> list[dict]:
    chunks = load_chunks()
    candidates = [c for c in chunks if service is None or c["service"] in (service, "shared")]
    candidate_idx = [i for i, chunk in enumerate(chunks) if chunk in candidates]
    if not candidates:
        return []

    query_vec = np.array(get_embedder().embed_query(query))
    sub_vectors = get_chunk_vectors()[candidate_idx]
    cos_sims = sub_vectors @ query_vec / (
        np.linalg.norm(sub_vectors, axis=1) * np.linalg.norm(query_vec) + 1e-8
    )
    kw_scores = np.array([keyword_score(query, chunk["text"]) for chunk in candidates])

    vec_rank = np.argsort(np.argsort(-cos_sims))
    kw_rank = np.argsort(np.argsort(-kw_scores))
    fused_rank = vec_rank + kw_rank

    top_k = np.argsort(fused_rank)[:k]
    max_rank = float(fused_rank.max()) if len(fused_rank) else 1.0
    results = []
    for i in top_k:
        chunk = dict(candidates[i])
        chunk["score"] = 1.0 - (float(fused_rank[i]) / max(max_rank, 1.0))
        results.append(chunk)
    return results
