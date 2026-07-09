"""M9.1: Phase B corpus discovery + deterministic manifest construction.

Reads every `*.md` file under `backend/knowledge/phase_b/` (excluding the
generated `manifest/` subdirectory), validates its frontmatter against
`PhaseBDocumentMetadata`, and exposes:

  - `discover_phase_b_documents()` -- every document, in stable sorted order.
  - `retrieval_eligible_documents()` -- the subset a seeding script is
    allowed to insert into the production knowledge repository.
  - `build_corpus_manifest()` -- a deterministic, content-addressed summary
    of the whole corpus (no wall-clock timestamps; identity comes entirely
    from each document's own declared metadata + body hash).
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from evaluations.phase_b.metadata_schema import (
    PHASE_B_METADATA_CONTRACT_VERSION,
    PhaseBDocument,
    parse_phase_b_markdown,
)

PHASE_B_ROOT = Path(__file__).resolve().parents[2] / "knowledge" / "phase_b"
CORPUS_MANIFEST_CONTRACT_VERSION = "ARGUS_PHASE_B_CORPUS_MANIFEST_V1"


def _iter_markdown_paths(root: Path) -> list[Path]:
    paths = [p for p in root.rglob("*.md") if "manifest" not in p.relative_to(root).parts]
    return sorted(paths, key=lambda p: p.relative_to(root).as_posix())


def discover_phase_b_documents(root: Path = PHASE_B_ROOT) -> list[PhaseBDocument]:
    documents: list[PhaseBDocument] = []
    seen_doc_ids: dict[str, str] = {}
    for path in _iter_markdown_paths(root):
        raw_text = path.read_text(encoding="utf-8")
        metadata, body = parse_phase_b_markdown(raw_text)
        rel_path = path.relative_to(root).as_posix()
        if metadata.doc_id in seen_doc_ids:
            raise ValueError(
                f"Duplicate Phase B doc_id {metadata.doc_id!r} in {rel_path!r} "
                f"(already used by {seen_doc_ids[metadata.doc_id]!r})"
            )
        seen_doc_ids[metadata.doc_id] = rel_path
        body_sha256 = hashlib.sha256(body.encode("utf-8")).hexdigest()
        documents.append(
            PhaseBDocument(metadata=metadata, relative_path=rel_path, body=body, body_sha256=body_sha256)
        )
    return documents


def retrieval_eligible_documents(documents: list[PhaseBDocument] | None = None) -> list[PhaseBDocument]:
    documents = documents if documents is not None else discover_phase_b_documents()
    return [doc for doc in documents if doc.metadata.retrieval_eligible]


def retrieval_excluded_documents(documents: list[PhaseBDocument] | None = None) -> list[PhaseBDocument]:
    documents = documents if documents is not None else discover_phase_b_documents()
    return [doc for doc in documents if not doc.metadata.retrieval_eligible]


def stable_phase_b_chunk_id(doc_id: str) -> str:
    """Mirrors `app.agent.investigation.retrieval.stable_chunk_id`'s
    sha256-derived scheme so Phase B chunk IDs are stable across reruns and
    collide-free against the existing M6 static-chunk id space (different
    input string shape: `phase_b::{doc_id}` vs `{doc_id}::{section}`)."""
    digest = hashlib.sha256(f"phase_b::{doc_id}".encode("utf-8")).hexdigest()[:16]
    return f"phase-b-chunk-{digest}"


def build_corpus_manifest(documents: list[PhaseBDocument] | None = None) -> dict:
    documents = documents if documents is not None else discover_phase_b_documents()
    entries = []
    for doc in sorted(documents, key=lambda d: d.metadata.doc_id):
        entries.append(
            {
                "doc_id": doc.metadata.doc_id,
                "chunk_id": stable_phase_b_chunk_id(doc.metadata.doc_id),
                "relative_path": doc.relative_path,
                "document_type": doc.metadata.document_type,
                "knowledge_source_type": doc.metadata.knowledge_source_type,
                "service_scope": doc.metadata.service_scope,
                "knowledge_category": doc.metadata.knowledge_category,
                "trust_status": doc.metadata.trust_status,
                "version": doc.metadata.version,
                "created_at": doc.metadata.created_at,
                "source_provenance": doc.metadata.source_provenance,
                "knowledge_time_scope": doc.metadata.knowledge_time_scope,
                "retrieval_eligible": doc.metadata.retrieval_eligible,
                "retrieval_exclusion_reason": doc.metadata.retrieval_exclusion_reason,
                "derived_from_incident_id": doc.metadata.derived_from_incident_id,
                "body_sha256": doc.body_sha256,
                "body_length_chars": len(doc.body),
            }
        )

    corpus_identity_input = json.dumps(
        [{"doc_id": e["doc_id"], "body_sha256": e["body_sha256"]} for e in entries],
        sort_keys=True,
    )
    corpus_content_hash = hashlib.sha256(corpus_identity_input.encode("utf-8")).hexdigest()

    eligible = [e for e in entries if e["retrieval_eligible"]]
    excluded = [e for e in entries if not e["retrieval_eligible"]]

    return {
        "contract_version": CORPUS_MANIFEST_CONTRACT_VERSION,
        "phase_b_metadata_contract_version": PHASE_B_METADATA_CONTRACT_VERSION,
        "corpus_content_hash": corpus_content_hash,
        "document_count": len(entries),
        "retrieval_eligible_count": len(eligible),
        "retrieval_excluded_count": len(excluded),
        "documents": entries,
    }
