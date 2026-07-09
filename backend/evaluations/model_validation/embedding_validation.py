"""M9.3: embedding validation -- a showcase retrieval study, not a
replacement for the accepted M6/M7 retrieval benchmark. Compares the
current production embedding path (text-embedding-3-small) against itself
(explicitly labeled "current"), text-embedding-3-small (explicit), and
text-embedding-3-large over the Phase B + M6 corpus.

The query set below (with expected relevant document IDs) is frozen BEFORE
any embedding comparison is run -- expected IDs are derived deterministically
from each document's own declared identity (via the same stable-id
functions the production/M9.1 code already uses), never hand-typed hash
strings, and never adjusted after inspecting a comparison result.

Does not change production embedding defaults, Atlas ranking, or RRF fusion
logic -- `run_hybrid_reference_point()` calls the existing, unmodified
`app.agent.investigation.retrieval.retrieve_relevant_chunks_hybrid` purely
to report a reference point for "why hybrid retrieval is retained", never to
modify it.
"""

from __future__ import annotations

import hashlib
import time
from pathlib import Path

from pydantic import BaseModel, ConfigDict

REPO_ROOT = Path(__file__).resolve().parents[3]

CURRENT_PRODUCTION_EMBEDDING_MODEL = "text-embedding-3-small"

EMBEDDING_ROWS: list[dict] = [
    {"requested_role": "current_production", "model_id": "text-embedding-3-small"},
    {"requested_role": "text_embedding_3_small_explicit", "model_id": "text-embedding-3-small"},
    {"requested_role": "text_embedding_3_large", "model_id": "text-embedding-3-large"},
]

# Published OpenAI per-token pricing at time of writing, used only to
# produce an *estimated* cost figure in the report -- not a billed fact.
ESTIMATED_COST_PER_1M_TOKENS_USD = {
    "text-embedding-3-small": 0.02,
    "text-embedding-3-large": 0.13,
}


def _stable_phase_b_chunk_id(doc_id: str) -> str:
    digest = hashlib.sha256(f"phase_b::{doc_id}".encode("utf-8")).hexdigest()[:16]
    return f"phase-b-chunk-{digest}"


def _stable_m6_chunk_id(doc_id: str, section: str) -> str:
    digest = hashlib.sha256(f"{doc_id}::{section}".encode("utf-8")).hexdigest()[:16]
    return f"chunk-{digest}"


def _build_frozen_queries() -> list[dict]:
    """Frozen BEFORE any embedding comparison is run. Expected doc IDs are
    computed from each document's own known, declared identity (the exact
    same stable-id scheme M9.1's seeding script and the production
    retrieval code already use) -- never derived by running a query and
    seeing what comes back."""
    return [
        {
            "query": "checkout depends on payment service for charging",
            "expected_doc_ids": [
                _stable_phase_b_chunk_id("phase-b-testbed-service-architecture"),
                _stable_phase_b_chunk_id("phase-b-dependency-map"),
            ],
        },
        {
            "query": "payment service connection refused",
            "expected_doc_ids": [
                _stable_phase_b_chunk_id("phase-b-observability-guide"),
                _stable_phase_b_chunk_id("phase-b-payment-service-runbook"),
            ],
        },
        {
            "query": "circuit breaker configuration for checkout to payment calls",
            "expected_doc_ids": [
                _stable_phase_b_chunk_id("phase-b-dependency-map"),
                _stable_m6_chunk_id("rb-checkout", "checkout-service: Payment Dependency Timeout Handling"),
            ],
        },
        {
            "query": "DB connection pool exhausted symptoms",
            "expected_doc_ids": [_stable_m6_chunk_id("rb-checkout", "checkout-service: DB Connection Pool Exhaustion")],
        },
        {
            "query": "recovery verification steps after dependency outage",
            "expected_doc_ids": [_stable_phase_b_chunk_id("phase-b-recovery-verification-guide")],
        },
        {
            "query": "rollback a bad checkout deploy",
            "expected_doc_ids": [_stable_phase_b_chunk_id("phase-b-rollback-procedure-guide")],
        },
        {
            "query": "search_logs query syntax rules",
            "expected_doc_ids": [_stable_phase_b_chunk_id("phase-b-incident-response-playbook")],
        },
        {
            "query": "product catalog service cache fallback behavior",
            "expected_doc_ids": [_stable_phase_b_chunk_id("phase-b-product-catalog-service-runbook")],
        },
        {
            "query": "gateway routes requests to which services",
            "expected_doc_ids": [
                _stable_phase_b_chunk_id("phase-b-gateway-service-runbook"),
                _stable_phase_b_chunk_id("phase-b-testbed-service-architecture"),
            ],
        },
        {
            "query": "structured log status_code field meaning",
            "expected_doc_ids": [_stable_phase_b_chunk_id("phase-b-observability-guide")],
        },
    ]


FROZEN_EMBEDDING_QUERIES = _build_frozen_queries()


class EmbeddingQueryResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    query: str
    expected_doc_ids: list[str]
    ranked_doc_ids: list[str]
    hit_at_3: bool
    recall_at_3: float
    reciprocal_rank: float


class EmbeddingModelReport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    requested_role: str
    model_id: str
    availability_status: str
    skip_reason: str | None = None
    latency_ms: float | None = None
    estimated_cost_usd: float | None = None
    mean_hit_at_3: float | None = None
    mean_recall_at_3: float | None = None
    mrr: float | None = None
    query_results: list[EmbeddingQueryResult] = []


def _rank_by_cosine(query_vector, doc_vectors: dict[str, list[float]]) -> list[str]:
    import numpy as np

    ids = list(doc_vectors.keys())
    matrix = np.array([doc_vectors[i] for i in ids])
    query_vec = np.array(query_vector)
    sims = matrix @ query_vec / (np.linalg.norm(matrix, axis=1) * np.linalg.norm(query_vec) + 1e-8)
    order = np.argsort(-sims)
    return [ids[i] for i in order]


def _score_ranking(ranked_ids: list[str], expected_ids: list[str], k: int = 3) -> EmbeddingQueryResult | None:
    top_k = ranked_ids[:k]
    hits = [doc_id for doc_id in expected_ids if doc_id in top_k]
    hit_at_3 = bool(hits)
    recall_at_3 = len(hits) / len(expected_ids) if expected_ids else 0.0
    reciprocal_rank = 0.0
    for rank, doc_id in enumerate(ranked_ids, start=1):
        if doc_id in expected_ids:
            reciprocal_rank = 1.0 / rank
            break
    return EmbeddingQueryResult(
        query="",
        expected_doc_ids=expected_ids,
        ranked_doc_ids=ranked_ids[:10],
        hit_at_3=hit_at_3,
        recall_at_3=recall_at_3,
        reciprocal_rank=reciprocal_rank,
    )


def build_corpus_texts() -> dict[str, str]:
    """Loads doc_id -> text for the combined M6 + Phase B (retrieval-eligible
    only) corpus, with zero embedding/retrieval calls."""
    import json
    import re

    corpus: dict[str, str] = {}

    runbooks = json.loads((REPO_ROOT / "data" / "synthetic" / "runbooks.json").read_text(encoding="utf-8"))
    for doc in runbooks:
        parts = re.split(r"(?m)^## ", doc["content"])
        for part in parts:
            if not part.strip():
                continue
            section_name, _, body = part.partition("\n")
            section = f"{doc['service']}: {section_name.strip()}"
            text = f"{section_name.strip()}\n{body.strip()}"
            corpus[_stable_m6_chunk_id(doc["doc_id"], section)] = text

    import sys

    sys.path.insert(0, str(REPO_ROOT / "backend"))
    from evaluations.phase_b.corpus import retrieval_eligible_documents

    for doc in retrieval_eligible_documents():
        corpus[_stable_phase_b_chunk_id(doc.metadata.doc_id)] = doc.body

    return corpus


def run_embedding_model_comparison(role: dict, corpus_texts: dict[str, str]) -> EmbeddingModelReport:
    """LIVE CALL: embeds the full corpus + every frozen query with a fresh
    OpenAIEmbeddings(model=role['model_id']) instance. Never touches
    app.agent.investigation.retrieval.get_embedder()'s cached production
    instance or the production embedding_model setting."""
    from app.core.config import get_settings

    settings = get_settings()
    if not settings.openai_api_key:
        return EmbeddingModelReport(
            requested_role=role["requested_role"],
            model_id=role["model_id"],
            availability_status="skipped",
            skip_reason="no_configured_provider_path: OPENAI_API_KEY is not configured",
        )

    try:
        from langchain_openai import OpenAIEmbeddings

        embedder = OpenAIEmbeddings(model=role["model_id"], api_key=settings.openai_api_key)
        start = time.perf_counter()
        doc_ids = list(corpus_texts.keys())
        doc_vectors_list = embedder.embed_documents([corpus_texts[i] for i in doc_ids])
        doc_vectors = dict(zip(doc_ids, doc_vectors_list))

        results = []
        for entry in FROZEN_EMBEDDING_QUERIES:
            query_vector = embedder.embed_query(entry["query"])
            ranked = _rank_by_cosine(query_vector, doc_vectors)
            scored = _score_ranking(ranked, entry["expected_doc_ids"])
            scored.query = entry["query"]
            results.append(scored)
        latency_ms = (time.perf_counter() - start) * 1000

        total_tokens_estimate = sum(len(text) for text in corpus_texts.values()) // 4  # rough chars-to-tokens estimate
        cost_per_1m = ESTIMATED_COST_PER_1M_TOKENS_USD.get(role["model_id"])
        estimated_cost = (total_tokens_estimate / 1_000_000) * cost_per_1m if cost_per_1m else None

        return EmbeddingModelReport(
            requested_role=role["requested_role"],
            model_id=role["model_id"],
            availability_status="available",
            latency_ms=latency_ms,
            estimated_cost_usd=estimated_cost,
            mean_hit_at_3=sum(r.hit_at_3 for r in results) / len(results),
            mean_recall_at_3=sum(r.recall_at_3 for r in results) / len(results),
            mrr=sum(r.reciprocal_rank for r in results) / len(results),
            query_results=results,
        )
    except Exception as error:  # noqa: BLE001
        return EmbeddingModelReport(
            requested_role=role["requested_role"],
            model_id=role["model_id"],
            availability_status="error",
            skip_reason=f"{type(error).__name__}: {bound_error(error)}",
        )


def bound_error(error: Exception) -> str:
    text = str(error)
    return text[:400] + ("...[truncated]" if len(text) > 400 else "")
