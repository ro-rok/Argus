import logging
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Protocol

from app.core.config import get_settings

logger = logging.getLogger(__name__)

KNOWLEDGE_VECTOR_INDEX = "knowledge_vector_index_v2"
KNOWLEDGE_TEXT_INDEX = "knowledge_text_index"
EMBEDDING_DIMENSIONS = 1536  # text-embedding-3-small

# The only source types the production retrieval path is allowed to surface. This is
# the repository-level enforcement of the M6 trust invariant: retrieval must not rely
# solely on the graph writer never inserting untrusted documents -- a document with
# trusted=False or an unsupported source_type must be unreachable from every retrieval
# entry point (candidate_documents, vector_rank, lexical_rank), not just absent in
# practice.
RETRIEVABLE_SOURCE_TYPES = ("runbook", "architecture", "trusted_postmortem")


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class KnowledgeDocument:
    doc_id: str
    source_type: str  # "runbook" | "architecture" | "trusted_postmortem"
    source_doc_id: str
    service: str
    section: str
    text: str
    embedding: list[float] = field(default_factory=list)
    trusted: bool = True
    created_at: str = field(default_factory=utc_now)
    metadata: dict = field(default_factory=dict)


class KnowledgeRepository(Protocol):
    def upsert_static_chunk(self, doc: KnowledgeDocument) -> None: ...
    def insert_trusted_postmortem(self, doc: KnowledgeDocument) -> bool: ...
    def candidate_documents(self, service: str | None) -> list[KnowledgeDocument]: ...
    def vector_rank(self, query_embedding: list[float], service: str | None, limit: int) -> list[str]: ...
    def lexical_rank(self, query_text: str, service: str | None, limit: int) -> list[str]: ...
    def ensure_indexes(self) -> None: ...


def _keyword_score(query: str, text: str) -> float:
    import re

    def terms(value: str) -> set[str]:
        return set(re.findall(r"[a-z0-9_]+", value.lower()))

    query_terms = terms(query)
    text_terms = terms(text)
    return len(query_terms & text_terms) / len(query_terms) if query_terms else 0.0


class InMemoryKnowledgeRepository:
    """Process-local repository used for offline tests / no-MONGODB_URI local runs.

    Static chunks are loaded lazily (no embedding call) and embedded lazily on first
    actual retrieval, mirroring the pre-M6 lru_cache behavior so tests that never
    exercise retrieval still don't require a live OpenAI call.
    """

    def __init__(self, retrievable_source_types: tuple[str, ...] = RETRIEVABLE_SOURCE_TYPES):
        # Additive, backward-compatible: every existing caller constructs this with
        # no arguments and gets the exact prior production behavior (all three
        # source types). The parameter exists so the M7 benchmark's evaluation-only
        # retrieval mode (see backend/evaluations/live_retrieval.py) can restrict
        # candidates to {"runbook", "architecture"} -- excluding trusted_postmortem
        # -- via configuration, without weakening or duplicating the production
        # trust/source-type filter itself.
        self.retrievable_source_types = tuple(retrievable_source_types)
        self._static_docs: dict[str, KnowledgeDocument] | None = None
        self._trusted_docs: dict[str, KnowledgeDocument] = {}

    def _ensure_static_loaded(self):
        if self._static_docs is not None:
            return
        from app.agent.investigation.retrieval import load_base_chunks, stable_chunk_id

        self._static_docs = {}
        for chunk in load_base_chunks():
            doc_id = stable_chunk_id(chunk["doc_id"], chunk["section"])
            self._static_docs[doc_id] = KnowledgeDocument(
                doc_id=doc_id,
                source_type="architecture" if chunk["service"] == "shared" else "runbook",
                source_doc_id=chunk["doc_id"],
                service=chunk["service"],
                section=chunk["section"],
                text=chunk["text"],
                trusted=True,
            )

    def upsert_static_chunk(self, doc: KnowledgeDocument) -> None:
        self._ensure_static_loaded()
        self._static_docs[doc.doc_id] = doc

    def insert_trusted_postmortem(self, doc: KnowledgeDocument) -> bool:
        if doc.doc_id in self._trusted_docs:
            return False
        self._trusted_docs[doc.doc_id] = doc
        return True

    def _is_retrieval_eligible(self, doc: KnowledgeDocument) -> bool:
        return doc.trusted and doc.source_type in self.retrievable_source_types

    def candidate_documents(self, service: str | None = None) -> list[KnowledgeDocument]:
        self._ensure_static_loaded()
        docs = list(self._static_docs.values()) + list(self._trusted_docs.values())
        return [
            d for d in docs
            if self._is_retrieval_eligible(d) and (service is None or d.service in (service, "shared"))
        ]

    def _ensure_embedded(self, candidates: list[KnowledgeDocument]):
        from app.agent.investigation.retrieval import get_embedder

        missing = [d for d in candidates if not d.embedding]
        if not missing:
            return
        vectors = get_embedder().embed_documents([d.text for d in missing])
        for doc, vector in zip(missing, vectors):
            doc.embedding = vector

    def vector_rank(self, query_embedding: list[float], service: str | None, limit: int) -> list[str]:
        import numpy as np

        candidates = self.candidate_documents(service)
        if not candidates:
            return []
        self._ensure_embedded(candidates)
        vectors = np.array([d.embedding for d in candidates])
        query_vec = np.array(query_embedding)
        sims = vectors @ query_vec / (np.linalg.norm(vectors, axis=1) * np.linalg.norm(query_vec) + 1e-8)
        order = np.argsort(-sims)
        return [candidates[i].doc_id for i in order[:limit]]

    def lexical_rank(self, query_text: str, service: str | None, limit: int) -> list[str]:
        candidates = self.candidate_documents(service)
        if not candidates:
            return []
        scored = sorted(candidates, key=lambda d: -_keyword_score(query_text, d.text))
        return [d.doc_id for d in scored[:limit]]

    def ensure_indexes(self) -> None:
        return None

    def clear_trusted(self):
        self._trusted_docs.clear()


class MongoKnowledgeRepository:
    def __init__(self, database, retrievable_source_types: tuple[str, ...] = RETRIEVABLE_SOURCE_TYPES):
        # See InMemoryKnowledgeRepository.__init__ for why this parameter exists.
        # `build_knowledge_repository()` (the production singleton factory) never
        # passes it, so the live production repository's behavior is unchanged.
        self.collection = database["knowledge_chunks"]
        self.retrievable_source_types = tuple(retrievable_source_types)

    def ensure_indexes(self) -> None:
        self.collection.create_index([("doc_id", 1)], unique=True)
        self.collection.create_index([("service", 1)])
        self.collection.create_index([("source_type", 1)])

        existing = {idx.get("name") for idx in self.collection.list_search_indexes()}
        from pymongo.errors import OperationFailure
        from pymongo.operations import SearchIndexModel

        if KNOWLEDGE_VECTOR_INDEX not in existing:
            try:
                self.collection.create_search_index(SearchIndexModel(
                    definition={
                        "fields": [
                            {"type": "vector", "path": "embedding", "numDimensions": EMBEDDING_DIMENSIONS, "similarity": "cosine"},
                            {"type": "filter", "path": "service"},
                            {"type": "filter", "path": "trusted"},
                            {"type": "filter", "path": "source_type"},
                        ]
                    },
                    name=KNOWLEDGE_VECTOR_INDEX,
                    type="vectorSearch",
                ))
            except OperationFailure as error:
                logger.warning("Vector search index creation skipped/failed: %s", error)

        if KNOWLEDGE_TEXT_INDEX not in existing:
            try:
                self.collection.create_search_index(SearchIndexModel(
                    definition={"mappings": {"dynamic": True}},
                    name=KNOWLEDGE_TEXT_INDEX,
                ))
            except OperationFailure as error:
                logger.warning("Text search index creation skipped/failed: %s", error)

    def wait_until_queryable(self, timeout: float = 90.0) -> bool:
        import time

        deadline = time.time() + timeout
        while time.time() < deadline:
            indexes = list(self.collection.list_search_indexes())
            relevant = [idx for idx in indexes if idx.get("name") in (KNOWLEDGE_VECTOR_INDEX, KNOWLEDGE_TEXT_INDEX)]
            if len(relevant) == 2 and all(idx.get("queryable") for idx in relevant):
                return True
            time.sleep(3)
        return False

    def upsert_static_chunk(self, doc: KnowledgeDocument) -> None:
        document = asdict(doc)
        self.collection.update_one({"doc_id": doc.doc_id}, {"$set": document}, upsert=True)

    def insert_trusted_postmortem(self, doc: KnowledgeDocument) -> bool:
        from pymongo.errors import DuplicateKeyError

        if not doc.embedding:
            from app.agent.investigation.retrieval import get_embedder

            doc.embedding = get_embedder().embed_documents([doc.text])[0]

        document = asdict(doc)
        try:
            self.collection.insert_one(document)
            return True
        except DuplicateKeyError:
            return False

    def _eligibility_query(self, service: str | None) -> dict:
        query: dict = {"trusted": True, "source_type": {"$in": list(self.retrievable_source_types)}}
        if service is not None:
            query["service"] = {"$in": [service, "shared"]}
        return query

    def candidate_documents(self, service: str | None = None) -> list[KnowledgeDocument]:
        return [_doc_from_mongo(d) for d in self.collection.find(self._eligibility_query(service))]

    def vector_rank(self, query_embedding: list[float], service: str | None, limit: int) -> list[str]:
        filter_clauses = [{"trusted": {"$eq": True}}, {"source_type": {"$in": list(self.retrievable_source_types)}}]
        if service is not None:
            filter_clauses.append({"service": {"$in": [service, "shared"]}})
        stage = {
            "index": KNOWLEDGE_VECTOR_INDEX,
            "path": "embedding",
            "queryVector": query_embedding,
            "numCandidates": max(limit * 10, 200),
            "limit": limit,
            "filter": {"$and": filter_clauses},
        }
        pipeline = [{"$vectorSearch": stage}, {"$project": {"doc_id": 1}}]
        return [d["doc_id"] for d in self.collection.aggregate(pipeline)]

    def lexical_rank(self, query_text: str, service: str | None, limit: int) -> list[str]:
        search_stage: dict = {"index": KNOWLEDGE_TEXT_INDEX, "text": {"query": query_text, "path": "text"}}
        pipeline: list[dict] = [{"$search": search_stage}, {"$match": self._eligibility_query(service)}]
        pipeline.append({"$limit": limit})
        pipeline.append({"$project": {"doc_id": 1}})
        return [d["doc_id"] for d in self.collection.aggregate(pipeline)]


def _doc_from_mongo(document: dict) -> KnowledgeDocument:
    data = dict(document)
    data.pop("_id", None)
    allowed = KnowledgeDocument.__dataclass_fields__.keys()
    return KnowledgeDocument(**{key: value for key, value in data.items() if key in allowed})


def build_knowledge_repository():
    settings = get_settings()
    if not settings.mongodb_uri:
        return InMemoryKnowledgeRepository()
    from pymongo import MongoClient

    client = MongoClient(settings.mongodb_uri)
    database = client[settings.mongodb_database]
    repository = MongoKnowledgeRepository(database)
    repository.ensure_indexes()
    return repository


knowledge_repository = build_knowledge_repository()
