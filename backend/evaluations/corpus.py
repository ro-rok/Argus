"""Static-corpus identity for the M7 benchmark's contamination isolation strategy.

Corrected in the M7.1 correction pass (Fix 5): the original M7.1 pass hashed only
`data/synthetic/runbooks.json`, the source document file. That is blind to a
chunking-code change (chunk boundaries, stable chunk IDs, section titles, service
metadata, source-type assignment) that alters the actual retrievable corpus without
touching the source JSON at all -- exactly the kind of drift a frozen corpus
identity is supposed to catch. The identity is now computed from the actual
per-chunk records the accepted static-chunking pipeline produces, not just their
JSON source.

`chunk_by_section` and `stable_chunk_id` are pure, side-effect-free functions
(string splitting and hashing -- no embedding calls, no network, no I/O beyond
reading `runbooks.json`) intentionally imported here from
`app.agent.investigation.retrieval`. This is a one-directional read: `evaluations`
may read pure production utilities to describe production output faithfully;
production code must never import anything from `evaluations` (enforced by
`backend/tests/test_evaluation_contract.py`).
"""

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
RUNBOOKS_PATH = REPO_ROOT / "data" / "synthetic" / "runbooks.json"

CHUNKING_POLICY_ID = "section_header_split_v1"  # matches app.agent.investigation.retrieval.chunk_by_section

# The six canonical fields identity is hashed over -- deliberately excludes
# `embedding` (provider/model-specific, not needed to identify the textual
# retrieval corpus, and would make the hash depend on which embedding provider
# happened to run) and `created_at` (non-deterministic wall-clock timestamp).
_HASHED_FIELDS = ("doc_id", "source_doc_id", "service", "section", "source_type", "trusted", "text")


@dataclass(frozen=True)
class ChunkCorpusIdentity:
    corpus_id: str
    chunk_corpus_sha256: str
    source_document_count: int
    static_chunk_count: int
    source_json_sha256: str
    chunking_policy_id: str
    embedding_model_identifier: str | None = None
    expected_vector_dimensions: int | None = None


def _canonical_chunk_record(chunk: dict) -> dict:
    return {field_name: chunk[field_name] for field_name in _HASHED_FIELDS}


def compute_chunk_corpus_identity(
    chunks: list[dict],
    *,
    source_document_count: int,
    source_json_sha256: str,
    chunking_policy_id: str = CHUNKING_POLICY_ID,
    embedding_model_identifier: str | None = None,
    expected_vector_dimensions: int | None = None,
) -> ChunkCorpusIdentity:
    """Pure function: identity of an already-built list of static chunk records.

    Each chunk dict must contain at least the six `_HASHED_FIELDS`. Chunks are
    sorted by `doc_id` before hashing so that a source-document reordering that
    produces the same *set* of chunks does not change the identity, while any
    change to a chunk's text/section/id/source_type/trust does.
    """
    canonical = sorted((_canonical_chunk_record(chunk) for chunk in chunks), key=lambda c: c["doc_id"])
    serialized = json.dumps(canonical, sort_keys=True, ensure_ascii=False).encode("utf-8")
    digest = hashlib.sha256(serialized).hexdigest()
    return ChunkCorpusIdentity(
        corpus_id=f"static-chunks-v1-{digest[:16]}",
        chunk_corpus_sha256=digest,
        source_document_count=source_document_count,
        static_chunk_count=len(chunks),
        source_json_sha256=source_json_sha256,
        chunking_policy_id=chunking_policy_id,
        embedding_model_identifier=embedding_model_identifier,
        expected_vector_dimensions=expected_vector_dimensions,
    )


def _build_static_chunk_records(runbooks_path: Path) -> tuple[list[dict], int, str]:
    """Reproduce exactly what `InMemoryKnowledgeRepository._ensure_static_loaded()`
    builds from `runbooks.json`, without touching the live singleton or any
    embedding provider."""
    import sys

    backend_dir = REPO_ROOT / "backend"
    if str(backend_dir) not in sys.path:
        sys.path.insert(0, str(backend_dir))
    from app.agent.investigation.retrieval import chunk_by_section, stable_chunk_id

    raw = runbooks_path.read_bytes()
    source_json_sha256 = hashlib.sha256(raw).hexdigest()
    runbook_docs = json.loads(raw)

    records = []
    for runbook_doc in runbook_docs:
        for chunk in chunk_by_section(runbook_doc):
            records.append({
                "doc_id": stable_chunk_id(chunk["doc_id"], chunk["section"]),
                "source_doc_id": chunk["doc_id"],
                "service": chunk["service"],
                "section": chunk["section"],
                "source_type": "architecture" if chunk["service"] == "shared" else "runbook",
                "trusted": True,
                "text": chunk["text"],
            })
    return records, len(runbook_docs), source_json_sha256


def compute_static_corpus_identity(runbooks_path: Path = RUNBOOKS_PATH) -> ChunkCorpusIdentity:
    """Identity of the real frozen static corpus, built through the actual
    accepted chunking pipeline (`chunk_by_section` + `stable_chunk_id`)."""
    import sys

    backend_dir = REPO_ROOT / "backend"
    if str(backend_dir) not in sys.path:
        sys.path.insert(0, str(backend_dir))
    from app.core.config import get_settings
    from app.repositories.knowledge import EMBEDDING_DIMENSIONS

    records, source_document_count, source_json_sha256 = _build_static_chunk_records(runbooks_path)
    settings = get_settings()
    return compute_chunk_corpus_identity(
        records,
        source_document_count=source_document_count,
        source_json_sha256=source_json_sha256,
        embedding_model_identifier=settings.embedding_model,
        expected_vector_dimensions=EMBEDDING_DIMENSIONS,
    )
