"""Which retriever the graph uses.

`retrieval.py` (OpenAI embeddings fused with keyword rank) is kept unchanged.
This module decides whether to use it. The default is `lexical`, a BM25 ranking
that needs no network and no paid API, so a hosted deployment can never start
billing embeddings just because a key is present.
"""

from __future__ import annotations

import math
import os
import re
from collections import Counter
from dataclasses import asdict

from app.agent.investigation import retrieval
from app.agent.investigation.run_context import current_run_context
from app.repositories import knowledge

LEXICAL_MODE = "lexical"
HYBRID_OPENAI_MODE = "hybrid_openai"

_STOPWORDS = frozenset(
    "a an and are as at be by for from if in into is it its of on or over that the this to was were will with".split()
)


def retrieval_mode() -> str:
    mode = os.getenv("ARGUS_RETRIEVAL_MODE", LEXICAL_MODE).strip().lower()
    return mode if mode in (LEXICAL_MODE, HYBRID_OPENAI_MODE) else LEXICAL_MODE


def _terms(text: str) -> list[str]:
    return [term for term in re.findall(r"[a-z0-9]+", text.lower()) if term not in _STOPWORDS]


def bm25_rank(query: str, documents: list, k1: float = 1.5, b: float = 0.75) -> list[tuple[object, float, float]]:
    """Returns `(document, bm25, coverage)` for every document sharing at least
    one query term, best first. `coverage` is the share of distinct query terms
    the document contains: an absolute relevance signal, unlike a rank."""
    query_terms = sorted(set(_terms(query)))
    if not query_terms or not documents:
        return []
    tokenised = [Counter(_terms(f"{doc.section}\\n{doc.text}")) for doc in documents]
    lengths = [sum(counts.values()) for counts in tokenised]
    average = sum(lengths) / len(lengths) or 1.0
    frequency = {term: sum(1 for counts in tokenised if term in counts) for term in query_terms}

    ranked = []
    for doc, counts, length in zip(documents, tokenised, lengths):
        matched = [term for term in query_terms if term in counts]
        if not matched:
            continue
        score = 0.0
        for term in matched:
            idf = math.log(1 + (len(documents) - frequency[term] + 0.5) / (frequency[term] + 0.5))
            tf = counts[term]
            score += idf * tf * (k1 + 1) / (tf + k1 * (1 - b + b * length / average))
        ranked.append((doc, score, len(matched) / len(query_terms)))
    ranked.sort(key=lambda item: (-item[1], item[0].doc_id))
    return ranked


def retrieve_context_chunks(query: str, service: str | None = None, k: int = 3) -> list[dict]:
    context = current_run_context()
    static_only = context is not None and context.static_knowledge_only
    # A replayed experiment must never retrieve a postmortem written by an
    # earlier run of the same scenario: that is the answer. Replays are
    # therefore always lexical over static documents.
    if retrieval_mode() == HYBRID_OPENAI_MODE and not static_only:
        return retrieval.retrieve_relevant_chunks_hybrid(query, service=service, k=k)

    candidates = knowledge.knowledge_repository.candidate_documents(service)
    if static_only:
        candidates = [doc for doc in candidates if doc.source_type != "trusted_postmortem"]
    return [
        {"doc_id": doc.doc_id, "service": doc.service, "section": doc.section, "text": doc.text, "score": round(coverage, 6)}
        for doc, _score, coverage in bm25_rank(query, candidates)[:k]
    ]


def add_trusted_postmortem(chunk: dict) -> bool:
    repository = knowledge.knowledge_repository
    if retrieval_mode() == HYBRID_OPENAI_MODE or not hasattr(repository, "collection"):
        return retrieval.add_trusted_postmortem_chunk(chunk)

    # The Mongo repository embeds on insert. In lexical mode, store the document
    # without an embedding instead of calling a paid API.
    from pymongo.errors import DuplicateKeyError

    document = knowledge.KnowledgeDocument(
        doc_id=chunk["doc_id"],
        source_type="trusted_postmortem",
        source_doc_id=chunk["doc_id"],
        service=chunk["service"],
        section=chunk["section"],
        text=chunk["text"],
        trusted=True,
        metadata={"trust_level": chunk.get("trust_level", "high")},
    )
    try:
        repository.collection.insert_one(asdict(document))
        return True
    except DuplicateKeyError:
        return False
