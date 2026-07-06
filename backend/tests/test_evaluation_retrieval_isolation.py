"""Fix 3: Atlas-backed live-isolation repository configuration tests.

Proves the new `retrievable_source_types` constructor parameter on
`InMemoryKnowledgeRepository`/`MongoKnowledgeRepository` is additive and
backward-compatible: the production default (used by the module-level singleton)
is unchanged, while the evaluation-only static mode excludes trusted_postmortem
and any untrusted/unsupported-source-type document. No live Mongo/Atlas connection
is made anywhere in this file.
"""

import sys
from pathlib import Path

import pytest

backend_dir = Path(__file__).resolve().parents[1]
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

from app.repositories.knowledge import (
    RETRIEVABLE_SOURCE_TYPES,
    InMemoryKnowledgeRepository,
    KnowledgeDocument,
    MongoKnowledgeRepository,
)
from evaluations.live_retrieval import STATIC_ONLY_SOURCE_TYPES, build_offline_regression_repository


def _trusted_postmortem_doc() -> KnowledgeDocument:
    return KnowledgeDocument(
        doc_id="postmortem-INC-TEST-001",
        source_type="trusted_postmortem",
        source_doc_id="postmortem-INC-TEST-001",
        service="checkout-service",
        section="checkout-service: Postmortem - test",
        text="A trusted postmortem written by a real investigation.",
        trusted=True,
    )


def _untrusted_runbook_doc() -> KnowledgeDocument:
    return KnowledgeDocument(
        doc_id="chunk-untrusted-001",
        source_type="runbook",
        source_doc_id="rb-checkout",
        service="checkout-service",
        section="checkout-service: Untrusted Section",
        text="This document is marked untrusted.",
        trusted=False,
    )


def _unsupported_source_type_doc() -> KnowledgeDocument:
    return KnowledgeDocument(
        doc_id="chunk-scratch-001",
        source_type="scratch_notes",
        source_doc_id="scratch-1",
        service="checkout-service",
        section="checkout-service: Scratch",
        text="Not a supported source type.",
        trusted=True,
    )


# ---------------------------------------------------------------------------
# Production default (backward compatibility)
# ---------------------------------------------------------------------------


def test_production_default_allows_runbook_architecture_and_trusted_postmortem():
    assert RETRIEVABLE_SOURCE_TYPES == ("runbook", "architecture", "trusted_postmortem")
    repo = InMemoryKnowledgeRepository()
    assert repo.retrievable_source_types == RETRIEVABLE_SOURCE_TYPES

    repo.insert_trusted_postmortem(_trusted_postmortem_doc())
    candidates = repo.candidate_documents(service="checkout-service")
    source_types_seen = {doc.source_type for doc in candidates}
    assert "trusted_postmortem" in source_types_seen
    assert "runbook" in source_types_seen


def test_mongo_repository_constructor_defaults_to_production_source_types():
    """Constructs with a fake database handle -- no live Mongo connection is made;
    `__init__` only does `database["knowledge_chunks"]`, a dict-like lookup."""
    fake_database = {"knowledge_chunks": object()}
    repo = MongoKnowledgeRepository(fake_database)
    assert repo.retrievable_source_types == RETRIEVABLE_SOURCE_TYPES
    query = repo._eligibility_query(service=None)
    assert set(query["source_type"]["$in"]) == set(RETRIEVABLE_SOURCE_TYPES)


# ---------------------------------------------------------------------------
# Evaluation-only static mode (Fix 3)
# ---------------------------------------------------------------------------


def test_evaluation_static_mode_allows_runbook_and_architecture():
    repo = build_offline_regression_repository()
    assert repo.retrievable_source_types == STATIC_ONLY_SOURCE_TYPES == ("runbook", "architecture")
    candidates = repo.candidate_documents(service="checkout-service")
    assert candidates, "static runbook chunks for checkout-service must still be visible"
    assert all(doc.source_type in ("runbook", "architecture") for doc in candidates)


def test_evaluation_static_mode_excludes_trusted_postmortem():
    repo = build_offline_regression_repository()
    repo.insert_trusted_postmortem(_trusted_postmortem_doc())
    candidates = repo.candidate_documents(service="checkout-service")
    assert all(doc.source_type != "trusted_postmortem" for doc in candidates)
    assert "postmortem-INC-TEST-001" not in {doc.doc_id for doc in candidates}


def test_evaluation_static_mode_excludes_untrusted_documents_even_with_allowed_source_type():
    repo = build_offline_regression_repository()
    repo.upsert_static_chunk(_untrusted_runbook_doc())
    candidates = repo.candidate_documents(service="checkout-service")
    assert "chunk-untrusted-001" not in {doc.doc_id for doc in candidates}


def test_evaluation_static_mode_excludes_unsupported_source_types():
    repo = build_offline_regression_repository()
    repo.upsert_static_chunk(_unsupported_source_type_doc())
    candidates = repo.candidate_documents(service="checkout-service")
    assert "chunk-scratch-001" not in {doc.doc_id for doc in candidates}


def test_mongo_static_mode_eligibility_query_excludes_trusted_postmortem():
    fake_database = {"knowledge_chunks": object()}
    repo = MongoKnowledgeRepository(fake_database, retrievable_source_types=STATIC_ONLY_SOURCE_TYPES)
    query = repo._eligibility_query(service="checkout-service")
    assert set(query["source_type"]["$in"]) == {"runbook", "architecture"}
    assert "trusted_postmortem" not in query["source_type"]["$in"]


# ---------------------------------------------------------------------------
# No cross-test / cross-mode global mutation
# ---------------------------------------------------------------------------


def test_repository_construction_does_not_mutate_the_module_level_constant():
    """Constructing an evaluation-mode repository must never mutate the shared
    RETRIEVABLE_SOURCE_TYPES constant that the production default depends on."""
    build_offline_regression_repository()
    build_offline_regression_repository()
    assert RETRIEVABLE_SOURCE_TYPES == ("runbook", "architecture", "trusted_postmortem")


def test_production_singleton_default_unaffected_after_eval_mode_repositories_constructed(monkeypatch):
    """Simulates the production factory's exact call shape (no arguments) after
    eval-mode repositories have been built elsewhere in the same process, proving
    there is no shared mutable state between instances."""
    build_offline_regression_repository()
    production_default = InMemoryKnowledgeRepository()
    assert production_default.retrievable_source_types == ("runbook", "architecture", "trusted_postmortem")


@pytest.fixture(autouse=True)
def _isolated_repo_instances():
    """Every test in this file constructs its own repository instances rather
    than touching `app.repositories.knowledge.knowledge_repository` (the process
    singleton), so no explicit teardown of shared state is required here."""
    yield
