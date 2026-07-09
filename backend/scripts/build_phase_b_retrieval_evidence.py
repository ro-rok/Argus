"""M9.1: Phase B retrieval evidence report.

Not a new benchmark -- a small, exploratory evidence report proving the
Phase B corpus is actually retrievable through the existing, unmodified M6
hybrid retrieval path (`app.agent.investigation.retrieval.
retrieve_relevant_chunks_hybrid`, RRF fusion over Atlas-style vector +
lexical ranks). This script calls that function completely unmodified; it
does not reimplement or alter fusion/ranking logic.

Runs fully offline against MongoDB Atlas: this script forces
MONGODB_URI="" *before* importing anything from `app.*`, so
`app.repositories.knowledge.build_knowledge_repository()` resolves to
`InMemoryKnowledgeRepository` regardless of what a real shell environment
has configured -- identical to how `backend/tests/conftest.py` protects the
offline test suite. It does still call the real OpenAI embedding API
(`get_embedder()`), since retrieval quality cannot be evaluated without it;
if that call fails (no key configured, quota, network), each affected query
is recorded with a structured skipped status rather than crashing the
script.

Seeds (in-memory only, never written back to any persistent store):
  - the existing M6 static corpus (`data/synthetic/runbooks.json`)
  - every Phase B `retrieval_eligible: true` document

Writes:
  backend/evaluations/retrieval/phase_b_retrieval_evidence.json
  backend/evaluations/retrieval/phase_b_retrieval_evidence.md
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

os.environ.setdefault("MONGODB_URI", "")
os.environ["MONGODB_URI"] = ""
os.environ["REDIS_URL"] = ""

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from evaluations.phase_b.corpus import retrieval_eligible_documents, stable_phase_b_chunk_id  # noqa: E402

RETRIEVAL_EVIDENCE_CONTRACT_VERSION = "ARGUS_PHASE_B_RETRIEVAL_EVIDENCE_V1"
OUTPUT_DIR = Path(__file__).resolve().parents[1] / "evaluations" / "retrieval"
JSON_OUTPUT_PATH = OUTPUT_DIR / "phase_b_retrieval_evidence.json"
MD_OUTPUT_PATH = OUTPUT_DIR / "phase_b_retrieval_evidence.md"

EXAMPLE_QUERIES: list[dict] = [
    {
        "query": "checkout payment dependency failure",
        "notes": "Broad symptom+dependency phrase; expect checkout/payment runbooks and the dependency map to surface.",
        "assessment": "Expected/useful. phase-b-checkout-service-runbook ranks #0, phase-b-payment-service-runbook #2, phase-b-dependency-map #4 -- three of five top-k hits are Phase B, interleaved with the pre-existing M6 chunks covering the same topic.",
    },
    {
        "query": "payment-service unavailable",
        "notes": "Expect the payment-service runbook and observability guide (connection_error semantics).",
        "assessment": "Partially expected. phase-b-payment-service-runbook surfaces at #2 and phase-b-checkout-service-runbook at #4, but phase-b-observability-guide (which actually defines the connection_error/timeout vocabulary) does not appear in the top 5 -- M6's pre-existing 'Upstream Gateway Degradation' and 'Outbound Connection Pool Exhaustion' chunks outrank it. Failure case: a query phrased at the symptom level ('unavailable') does not reliably surface the doc that defines the underlying literal log vocabulary.",
    },
    {
        "query": "checkout 5xx spike",
        "notes": "Alert-shaped phrasing; expect checkout-service runbook and incident-response playbook.",
        "assessment": "Partially expected. phase-b-dependency-map ranks #0 (reasonable -- it directly discusses cross-service error propagation), but neither phase-b-checkout-service-runbook nor phase-b-incident-response-playbook appears in the top 5; the checkout-service runbook does not use the literal phrase '5xx' or 'spike'. Failure case: alert-shaped short queries favor whichever doc's vocabulary happens to overlap lexically, not necessarily the most operationally relevant one.",
    },
    {
        "query": "connection_error from checkout to payment",
        "notes": "Exact log-field vocabulary; expect the observability guide to rank highly (it is the only doc using this literal token).",
        "assessment": "Not as expected -- this is the report's clearest failure case. phase-b-observability-guide (the only Phase B document containing the literal token 'connection_error') does not appear in the top 5 despite the query using that exact token; phase-b-payment-service-runbook (#1) and phase-b-checkout-service-runbook (#3) surface instead, alongside pre-existing M6 chunks. This mirrors the real lexical-vocabulary-gap limitation documented from REAL-INC-003 (see docs/ARGUS_LIMITATIONS_AND_ENGINEERING_DECISIONS.md): embedding-based similarity does not guarantee an exact literal token match ranks the document that defines it.",
    },
    {
        "query": "circuit breaker behavior",
        "notes": "Expect the dependency map (only Phase B doc discussing circuit-breaker policy).",
        "assessment": "Partially expected. phase-b-dependency-map appears at #2, behind two pre-existing M6 chunks ('Payment Dependency Timeout Handling', the shared service-map chunk) that also discuss circuit-breaker behavior in comparable depth -- the M6 corpus already covers this topic, so Phase B is additive rather than uniquely responsible for the hit here.",
    },
    {
        "query": "recovery verification after payment dependency outage",
        "notes": "Expect the recovery-verification guide.",
        "assessment": "Expected/useful. phase-b-recovery-verification-guide ranks #0 with the maximum fused score (1.000), and phase-b-payment-service-runbook also appears at #2.",
    },
    {
        "query": "tool query contract literal substring search",
        "notes": "Expect the incident-response playbook's search_logs contract section.",
        "assessment": "Partially expected -- a second clear failure case. phase-b-incident-response-playbook (#2) and phase-b-observability-guide (#3) both surface, but two semantically unrelated M6 chunks ('Database Query Performance', 'Search Feature CPU Exhaustion') outrank them at #0/#1, apparently because 'query'/'search' overlap lexically with database/search-feature content despite unrelated meaning. Failure case: short technical-jargon queries can be pulled toward lexically-similar but semantically-unrelated chunks.",
    },
    {
        "query": "checkout payment failure investigation context",
        "notes": "Broad investigation-context phrase spanning architecture/dependency-map/playbook.",
        "assessment": "Expected/useful. phase-b-checkout-service-runbook (#2) and phase-b-dependency-map (#4) both surface in the top 5 alongside the pre-existing M6 chunks covering the same dependency relationship.",
    },
]


def _seed_in_memory_repository():
    from app.agent.investigation.retrieval import load_base_chunks, stable_chunk_id as m6_stable_chunk_id
    from app.repositories.knowledge import KnowledgeDocument, knowledge_repository

    for chunk in load_base_chunks():
        doc_id = m6_stable_chunk_id(chunk["doc_id"], chunk["section"])
        knowledge_repository.upsert_static_chunk(
            KnowledgeDocument(
                doc_id=doc_id,
                source_type="architecture" if chunk["service"] == "shared" else "runbook",
                source_doc_id=chunk["doc_id"],
                service=chunk["service"],
                section=chunk["section"],
                text=chunk["text"],
                trusted=True,
            )
        )

    eligible = retrieval_eligible_documents()
    for doc in eligible:
        knowledge_repository.upsert_static_chunk(
            KnowledgeDocument(
                doc_id=stable_phase_b_chunk_id(doc.metadata.doc_id),
                source_type=doc.metadata.knowledge_source_type,
                source_doc_id=doc.metadata.doc_id,
                service=doc.metadata.service_scope,
                section=f"{doc.metadata.service_scope}: {doc.metadata.doc_id}",
                text=doc.body,
                trusted=True,
                metadata={"phase_b": True, "document_type": doc.metadata.document_type},
            )
        )
    return knowledge_repository, len(eligible)


def _doc_provenance(knowledge_repository, doc_id: str) -> dict:
    for doc in knowledge_repository.candidate_documents(None):
        if doc.doc_id == doc_id:
            return {
                "source_type": doc.source_type,
                "service_scope": doc.service,
                "is_phase_b": bool(doc.metadata.get("phase_b")) if doc.metadata else False,
                "source_doc_id": doc.source_doc_id,
            }
    return {"source_type": None, "service_scope": None, "is_phase_b": None, "source_doc_id": None}


def run_queries() -> dict:
    from app.agent.investigation.retrieval import get_embedder, retrieve_relevant_chunks_hybrid

    knowledge_repository, eligible_count = _seed_in_memory_repository()
    total_candidates = len(knowledge_repository.candidate_documents(None))

    results = []
    for example in EXAMPLE_QUERIES:
        query = example["query"]
        try:
            hits = retrieve_relevant_chunks_hybrid(query, service=None, k=5)
            vector_ids = knowledge_repository.vector_rank(
                get_embedder().embed_query(query),
                None,
                total_candidates,
            )
            lexical_ids = knowledge_repository.lexical_rank(query, None, total_candidates)
            vector_rank_of = {doc_id: rank for rank, doc_id in enumerate(vector_ids)}
            lexical_rank_of = {doc_id: rank for rank, doc_id in enumerate(lexical_ids)}

            ranked = []
            for position, hit in enumerate(hits):
                provenance = _doc_provenance(knowledge_repository, hit["doc_id"])
                ranked.append(
                    {
                        "position": position,
                        "doc_id": hit["doc_id"],
                        "section": hit["section"],
                        "service": hit["service"],
                        "fused_score": hit["score"],
                        "vector_rank": vector_rank_of.get(hit["doc_id"]),
                        "lexical_rank": lexical_rank_of.get(hit["doc_id"]),
                        "source_type": provenance["source_type"],
                        "is_phase_b": provenance["is_phase_b"],
                    }
                )
            results.append(
                {
                    "query": query,
                    "status": "ok",
                    "notes": example["notes"],
                    "assessment": example["assessment"],
                    "top_k": ranked,
                }
            )
        except Exception as error:  # noqa: BLE001 -- deliberately broad: any provider failure must skip cleanly, not crash the report
            results.append(
                {
                    "query": query,
                    "status": "skipped",
                    "skip_reason": f"{type(error).__name__}: {error}",
                    "notes": example["notes"],
                    "assessment": example["assessment"],
                    "top_k": [],
                }
            )

    return {
        "contract_version": RETRIEVAL_EVIDENCE_CONTRACT_VERSION,
        "corpus_summary": {
            "total_candidate_documents": total_candidates,
            "phase_b_eligible_documents": eligible_count,
        },
        "queries": results,
    }


def render_markdown(report: dict) -> str:
    lines = [
        "# Phase B Retrieval Evidence Report",
        "",
        "Not a new benchmark -- an exploratory evidence report showing how the existing, unmodified M6 hybrid retrieval path (RRF fusion of Atlas-style vector + lexical ranks) surfaces the Phase B showcase corpus.",
        "",
        f"Corpus: {report['corpus_summary']['total_candidate_documents']} total candidate documents "
        f"({report['corpus_summary']['phase_b_eligible_documents']} Phase B retrieval-eligible).",
        "",
    ]
    for entry in report["queries"]:
        lines.append(f"## Query: `{entry['query']}`")
        lines.append("")
        lines.append(f"_{entry['notes']}_")
        lines.append("")
        lines.append(f"**Assessment:** {entry['assessment']}")
        lines.append("")
        if entry["status"] == "skipped":
            lines.append(f"**Skipped:** {entry['skip_reason']}")
            lines.append("")
            continue
        lines.append("| Rank | Doc ID | Section | Service | Fused Score | Vector Rank | Lexical Rank | Source Type | Phase B |")
        lines.append("|---|---|---|---|---|---|---|---|---|")
        for hit in entry["top_k"]:
            lines.append(
                f"| {hit['position']} | {hit['doc_id']} | {hit['section']} | {hit['service']} | "
                f"{hit['fused_score']:.3f} | {hit['vector_rank']} | {hit['lexical_rank']} | {hit['source_type']} | {hit['is_phase_b']} |"
            )
        lines.append("")
    return "\n".join(lines)


def main() -> None:
    report = run_queries()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    JSON_OUTPUT_PATH.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    MD_OUTPUT_PATH.write_text(render_markdown(report) + "\n", encoding="utf-8")
    print(f"Wrote {JSON_OUTPUT_PATH}")
    print(f"Wrote {MD_OUTPUT_PATH}")
    skipped = [q["query"] for q in report["queries"] if q["status"] == "skipped"]
    if skipped:
        print(f"Skipped queries (see skip_reason in JSON): {skipped}")


if __name__ == "__main__":
    main()
