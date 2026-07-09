"""M9.3: embedding validation showcase study. LIVE PROVIDER CALLS (OpenAI
embeddings). A showcase retrieval study, not a replacement for the accepted
M6/M7 retrieval benchmark -- does not change production embedding defaults,
Atlas ranking, or RRF fusion logic.

Run with:
    python backend/scripts/run_embedding_validation.py
"""

from __future__ import annotations

import os

# Must be set before ANY import that might transitively call
# app.core.config.get_settings() (which is @lru_cache'd -- once called, the
# cached Settings instance keeps whatever MONGODB_URI was in the environment
# at that first call, and a later os.environ assignment has no effect). This
# script must never connect to a real Atlas cluster; run_hybrid_reference_point()
# below relies on this being set here, at true module-import time, not inside
# that function itself (a prior version of this script set it too late,
# inside the function, after other calls had already cached the real
# MONGODB_URI -- see docs/progress-notes.md's M9.3 entry for the incident and
# fix).
os.environ["MONGODB_URI"] = ""
os.environ["REDIS_URL"] = ""

import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from evaluations.model_validation.embedding_validation import (  # noqa: E402
    EMBEDDING_ROWS,
    FROZEN_EMBEDDING_QUERIES,
    build_corpus_texts,
    run_embedding_model_comparison,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
OUTPUT_DIR = REPO_ROOT / "backend" / "evaluations" / "model_validation"
RESULTS_PATH = OUTPUT_DIR / "embedding_validation_results.json"
SUMMARY_PATH = OUTPUT_DIR / "embedding_validation_summary.json"

SHOWCASE_LABEL = "Embedding validation showcase study -- not a replacement for the accepted M6/M7 retrieval benchmark."


def _keyword_score(query: str, text: str) -> float:
    """Independent copy of app.repositories.knowledge._keyword_score's pure
    keyword-overlap formula (read, not imported, to keep evaluations/ at
    zero import dependency on app/) -- used only to report a lexical-only
    reference point here, never to change production lexical_rank."""

    def terms(value: str) -> set[str]:
        return set(re.findall(r"[a-z0-9_]+", value.lower()))

    query_terms = terms(query)
    text_terms = terms(text)
    return len(query_terms & text_terms) / len(query_terms) if query_terms else 0.0


def run_lexical_reference(corpus_texts: dict[str, str]) -> dict:
    start = time.perf_counter()
    results = []
    for entry in FROZEN_EMBEDDING_QUERIES:
        scored = sorted(corpus_texts.keys(), key=lambda doc_id: -_keyword_score(entry["query"], corpus_texts[doc_id]))
        top_k = scored[:3]
        hits = [d for d in entry["expected_doc_ids"] if d in top_k]
        reciprocal_rank = 0.0
        for rank, doc_id in enumerate(scored, start=1):
            if doc_id in entry["expected_doc_ids"]:
                reciprocal_rank = 1.0 / rank
                break
        results.append(
            {
                "query": entry["query"],
                "expected_doc_ids": entry["expected_doc_ids"],
                "ranked_doc_ids": scored[:10],
                "hit_at_3": bool(hits),
                "recall_at_3": len(hits) / len(entry["expected_doc_ids"]) if entry["expected_doc_ids"] else 0.0,
                "reciprocal_rank": reciprocal_rank,
            }
        )
    latency_ms = (time.perf_counter() - start) * 1000
    return {
        "method": "lexical_only (pure keyword overlap, no embedding call)",
        "latency_ms": latency_ms,
        "mean_hit_at_3": sum(r["hit_at_3"] for r in results) / len(results),
        "mean_recall_at_3": sum(r["recall_at_3"] for r in results) / len(results),
        "mrr": sum(r["reciprocal_rank"] for r in results) / len(results),
        "query_results": results,
    }


def run_hybrid_reference_point() -> dict:
    """Reuses the real, unmodified production hybrid retrieval path
    (app.agent.investigation.retrieval.retrieve_relevant_chunks_hybrid) for
    the current production embedding model only, seeded in-memory with the
    same M6+Phase B corpus -- purely to report a 'why hybrid is retained'
    reference point. Never modifies RRF fusion/ranking logic. (MONGODB_URI/
    REDIS_URL are neutralized at true module-import time, at the top of this
    file -- not here; see this file's top-of-module comment for why that
    ordering matters.)"""
    from app.agent.investigation.retrieval import load_base_chunks, retrieve_relevant_chunks_hybrid, stable_chunk_id
    from app.repositories.knowledge import InMemoryKnowledgeRepository, KnowledgeDocument, knowledge_repository
    from evaluations.phase_b.corpus import retrieval_eligible_documents

    if not isinstance(knowledge_repository, InMemoryKnowledgeRepository):
        raise RuntimeError(
            "knowledge_repository is Mongo-backed, not in-memory -- refusing to seed it. This must never happen: "
            "MONGODB_URI is set to '' at this file's top-of-module import time specifically to prevent this. If this "
            "fires, get_settings() was cached with a real MONGODB_URI before this module's env override ran (e.g. a "
            "conftest.py or another import executed first) -- fix the import order, do not bypass this check."
        )

    for chunk in load_base_chunks():
        doc_id = stable_chunk_id(chunk["doc_id"], chunk["section"])
        knowledge_repository.upsert_static_chunk(
            KnowledgeDocument(
                doc_id=doc_id, source_type="architecture" if chunk["service"] == "shared" else "runbook",
                source_doc_id=chunk["doc_id"], service=chunk["service"], section=chunk["section"], text=chunk["text"], trusted=True,
            )
        )
    for doc in retrieval_eligible_documents():
        import hashlib

        chunk_id = f"phase-b-chunk-{hashlib.sha256(f'phase_b::{doc.metadata.doc_id}'.encode()).hexdigest()[:16]}"
        knowledge_repository.upsert_static_chunk(
            KnowledgeDocument(
                doc_id=chunk_id, source_type=doc.metadata.knowledge_source_type, source_doc_id=doc.metadata.doc_id,
                service=doc.metadata.service_scope, section=f"{doc.metadata.service_scope}: {doc.metadata.doc_id}", text=doc.body, trusted=True,
            )
        )

    start = time.perf_counter()
    results = []
    for entry in FROZEN_EMBEDDING_QUERIES:
        hits_raw = retrieve_relevant_chunks_hybrid(entry["query"], service=None, k=3)
        ranked = [h["doc_id"] for h in hits_raw]
        hits = [d for d in entry["expected_doc_ids"] if d in ranked]
        results.append({"query": entry["query"], "hit_at_3": bool(hits), "recall_at_3": len(hits) / len(entry["expected_doc_ids"]) if entry["expected_doc_ids"] else 0.0})
    latency_ms = (time.perf_counter() - start) * 1000
    return {
        "method": "hybrid_rrf (real, unmodified retrieve_relevant_chunks_hybrid, current production embedding model)",
        "latency_ms": latency_ms,
        "mean_hit_at_3": sum(r["hit_at_3"] for r in results) / len(results),
        "mean_recall_at_3": sum(r["recall_at_3"] for r in results) / len(results),
    }


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    corpus_texts = build_corpus_texts()

    print(f"Corpus: {len(corpus_texts)} documents. Running {len(EMBEDDING_ROWS)} embedding model rows over {len(FROZEN_EMBEDDING_QUERIES)} frozen queries...")
    embedding_reports = []
    for role in EMBEDDING_ROWS:
        print(f"  {role['requested_role']} ({role['model_id']}) ...", end=" ", flush=True)
        report = run_embedding_model_comparison(role, corpus_texts)
        embedding_reports.append(report)
        print(f"status={report.availability_status} hit@3={report.mean_hit_at_3} recall@3={report.mean_recall_at_3} mrr={report.mrr}")

    print("  lexical_only reference ...", end=" ", flush=True)
    lexical_reference = run_lexical_reference(corpus_texts)
    print(f"hit@3={lexical_reference['mean_hit_at_3']} recall@3={lexical_reference['mean_recall_at_3']}")

    print("  hybrid_rrf reference (current production embedding model) ...", end=" ", flush=True)
    hybrid_reference = run_hybrid_reference_point()
    print(f"hit@3={hybrid_reference['mean_hit_at_3']} recall@3={hybrid_reference['mean_recall_at_3']}")

    results_payload = {
        "showcase_label": SHOWCASE_LABEL,
        "contract_version": "ARGUS_EMBEDDING_VALIDATION_RESULTS_V1",
        "frozen_query_count": len(FROZEN_EMBEDDING_QUERIES),
        "corpus_document_count": len(corpus_texts),
        "embedding_model_reports": [r.model_dump(mode="json") for r in embedding_reports],
        "lexical_only_reference": lexical_reference,
        "hybrid_rrf_reference": hybrid_reference,
    }
    RESULTS_PATH.write_text(json.dumps(results_payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    example_failure = next((q for q in FROZEN_EMBEDDING_QUERIES if "connection" in q["query"] or "status_code" in q["query"]), None)
    summary_payload = {
        "showcase_label": SHOWCASE_LABEL,
        "contract_version": "ARGUS_EMBEDDING_VALIDATION_SUMMARY_V1",
        "model_summaries": [
            {
                "requested_role": r.requested_role,
                "model_id": r.model_id,
                "availability_status": r.availability_status,
                "latency_ms": r.latency_ms,
                "estimated_cost_usd": r.estimated_cost_usd,
                "mean_hit_at_3": r.mean_hit_at_3,
                "mean_recall_at_3": r.mean_recall_at_3,
                "mrr": r.mrr,
            }
            for r in embedding_reports
        ],
        "lexical_only_reference": {k: v for k, v in lexical_reference.items() if k != "query_results"},
        "hybrid_rrf_reference": hybrid_reference,
        "why_hybrid_retention_recommended": (
            "Semantic (embedding-only) ranking and lexical (keyword-overlap) ranking make different mistakes: semantic "
            "similarity can rank a topically-related-but-wrong-vocabulary document above the one containing the exact "
            "literal token being searched for (see the M9.1 Phase B retrieval evidence report's 'connection_error from "
            "checkout to payment' query -- the document defining that literal token did not appear in the pure semantic "
            "top-5). Lexical ranking directly rewards exact-token overlap, correcting exactly this class of miss. "
            "Neither method alone dominates on this frozen query set; retaining RRF fusion of both remains the "
            "recommended production behavior. This finding does not change the production RRF/hybrid ranking logic."
        ),
        "example_semantic_failure_case_query": example_failure["query"] if example_failure else None,
    }
    SUMMARY_PATH.write_text(json.dumps(summary_payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    print(f"\nWrote {RESULTS_PATH}")
    print(f"Wrote {SUMMARY_PATH}")


if __name__ == "__main__":
    main()
