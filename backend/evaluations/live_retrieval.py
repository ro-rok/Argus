"""Live (Atlas-backed) retrieval mode selection for the M7.3 headline baseline
(Fix 3).

The original M7.1 pass selected `InMemoryKnowledgeRepository` for the benchmark
unconditionally. That is correct for the M7.2 CI-safe offline regression mode, but
the eventual M7.3 live baseline must exercise the accepted production Atlas
retrieval boundary (real `$vectorSearch` + `$search`, the validated Python RRF
fusion) -- not the in-memory approximation -- while still excluding
`trusted_postmortem` documents so the benchmark corpus stays limited to the frozen
static `runbook`/`architecture` chunks (see ARGUS_E2E_EVALUATION_V1.md, "Benchmark
contamination isolation").

`MongoKnowledgeRepository`/`InMemoryKnowledgeRepository` now both accept an
optional `retrievable_source_types` constructor parameter (see
`app/repositories/knowledge.py`) -- an additive, backward-compatible change:
`build_knowledge_repository()`, the production singleton factory, never passes it,
so every existing production code path is unaffected.

This module builds repository instances but never connects to Mongo itself -- the
caller supplies an already-connected `database` handle. No live Atlas call happens
anywhere in this file or when it is imported.
"""

from typing import Literal

STATIC_ONLY_SOURCE_TYPES: tuple[str, ...] = ("runbook", "architecture")

RetrievalMode = Literal["offline_in_memory", "live_atlas_static"]


def build_offline_regression_repository():
    """M7.2 CI-safe mode: fresh, isolated, no external services.

    See ARGUS_E2E_EVALUATION_V1.md Fix 3, "Offline regression mode".
    """
    from app.repositories.knowledge import InMemoryKnowledgeRepository

    return InMemoryKnowledgeRepository(retrievable_source_types=STATIC_ONLY_SOURCE_TYPES)


def build_live_static_knowledge_repository(database):
    """M7.3 live-baseline mode: real Atlas Vector Search + Atlas Search, restricted
    to static `runbook`/`architecture` documents only -- no `trusted_postmortem`
    candidates, regardless of what already exists in the live `knowledge_chunks`
    collection from real development/M5/M6 runs.

    `database` must be an already-connected pymongo `Database` handle; this
    function performs no connection or query of its own.
    """
    from app.repositories.knowledge import MongoKnowledgeRepository

    return MongoKnowledgeRepository(database, retrievable_source_types=STATIC_ONLY_SOURCE_TYPES)


def fetch_all_knowledge_documents_for_snapshot(database) -> list[dict]:
    """M7 post-baseline integrity pass, Part 5: fetches every document in the
    live `knowledge_chunks` collection, including `metadata` and `embedding`,
    as plain dicts suitable for `evaluations.corpus.compute_full_corpus_snapshot()`.

    Deliberately fetches every field (unlike the M7.3-era
    `evaluations.live_runner.verify_live_corpus_matches_contract()`, which only
    projected `doc_id`/`trusted`) so a same-`doc_id` document whose text,
    section, service, source_type, metadata, or embedding silently differs can
    actually be detected. Performs exactly one `find()` call -- the only I/O in
    this function -- so a caller controls exactly when it runs (once before a
    benchmark, once after).
    """
    documents = list(database["knowledge_chunks"].find({}))
    for document in documents:
        document.pop("_id", None)
        document.pop("created_at", None)
    return documents


def record_retrieval_mode_metadata(mode: RetrievalMode) -> dict:
    """Metadata to persist on `EvaluationRunSummary` describing which retrieval
    mode a run used, so a headline (live) run is never silently confused with an
    offline regression run."""
    from app.repositories.knowledge import KNOWLEDGE_TEXT_INDEX, KNOWLEDGE_VECTOR_INDEX

    if mode == "offline_in_memory":
        return {
            "retrieval_mode": mode,
            "retrievable_source_types": list(STATIC_ONLY_SOURCE_TYPES),
            "vector_index": None,
            "text_index": None,
        }
    return {
        "retrieval_mode": mode,
        "retrievable_source_types": list(STATIC_ONLY_SOURCE_TYPES),
        "vector_index": KNOWLEDGE_VECTOR_INDEX,
        "text_index": KNOWLEDGE_TEXT_INDEX,
    }
