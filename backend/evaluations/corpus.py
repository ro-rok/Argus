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
import os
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


# ---------------------------------------------------------------------------
# M7 post-baseline integrity pass, Part 5: full-content corpus snapshotting.
#
# `ARGUS_E2E_BASELINE_V1` was verified only against `doc_id` set membership
# plus the `trusted` flag (`evaluations.live_runner.verify_live_corpus_matches_contract`,
# unchanged, kept for backward compatibility, its docstring now honestly
# labeled "partial"). That check cannot detect a same-`doc_id` document whose
# `text`/`section`/`service`/`source_type` silently differs from the frozen
# corpus, and it was never run again after the benchmark completed. Everything
# below is new, additive tooling for *future* runs only -- it does not
# re-derive, weaken, or replace `ChunkCorpusIdentity`/`compute_static_corpus_identity`
# (still the frozen corpus_id every artifact records), and it makes no live
# Atlas/Mongo call itself -- callers supply already-fetched document dicts.
# ---------------------------------------------------------------------------

_FULL_SNAPSHOT_CONTENT_FIELDS = ("doc_id", "source_doc_id", "service", "section", "source_type", "trusted", "text")


class CorpusSnapshotMismatchError(Exception):
    """Raised by `assert_snapshots_match()` when a pre-run and post-run
    `FullCorpusSnapshot` disagree on content, embeddings, or document counts.
    Callers must treat this as a hard block on baseline finalization."""


def _canonical_full_content_record(doc: dict) -> dict:
    record = {field_name: doc[field_name] for field_name in _FULL_SNAPSHOT_CONTENT_FIELDS}
    record["metadata"] = doc.get("metadata") or {}
    return record


def compute_full_content_snapshot_hash(documents: list[dict]) -> str:
    """sha256 over every full-content field (including `metadata`, unlike the
    frozen `ChunkCorpusIdentity` hash) of the given documents, sorted by
    `doc_id`. A same-`doc_id` document whose `text`, `section`, `service`,
    `source_type`, `trusted`, or `metadata` differs changes this hash -- unlike
    the doc_id-only membership check the M7.3 baseline run used."""
    canonical = sorted((_canonical_full_content_record(d) for d in documents), key=lambda d: d["doc_id"])
    serialized = json.dumps(canonical, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(serialized).hexdigest()


def compute_embedding_snapshot_hash(documents: list[dict]) -> str:
    """sha256 over (doc_id, embedding) pairs, sorted by doc_id. Deliberately
    separate from `compute_full_content_snapshot_hash()` -- embeddings are
    provider/model-specific serialization detail, excluded from the frozen
    `corpus_id` by design (see `compute_chunk_corpus_identity`'s docstring),
    but still worth snapshotting on its own to detect embedding drift between
    a run's start and end."""
    pairs = sorted(
        ({"doc_id": d["doc_id"], "embedding": list(d.get("embedding") or [])} for d in documents),
        key=lambda d: d["doc_id"],
    )
    serialized = json.dumps(pairs, sort_keys=True).encode("utf-8")
    return hashlib.sha256(serialized).hexdigest()


def validate_embedding(embedding, expected_dimensions: int) -> list[str]:
    """Structural validation only (existence, numeric-list shape, expected
    dimension, every value finite) -- never a semantic/quality judgment about
    the embedding's content. Returns a list of human-readable problems; empty
    means valid."""
    import math

    if embedding is None:
        return ["embedding is missing"]
    if isinstance(embedding, (str, bytes)) or not isinstance(embedding, (list, tuple)):
        return ["embedding is not a numeric list"]
    if len(embedding) == 0:
        return ["embedding is empty"]

    problems: list[str] = []
    if len(embedding) != expected_dimensions:
        problems.append(f"embedding dimension {len(embedding)} != expected {expected_dimensions}")
    for value in embedding:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            problems.append("embedding contains a non-numeric value")
            break
    else:
        if not all(math.isfinite(value) for value in embedding):
            problems.append("embedding contains a non-finite value (NaN/inf)")
    return problems


@dataclass(frozen=True)
class FullCorpusSnapshot:
    static_content_sha256: str
    embedding_sha256: str
    total_document_count: int
    trusted_postmortem_count: int
    static_document_count: int
    embedding_validation_errors: dict[str, list[str]]

    def as_dict(self) -> dict:
        return {
            "static_content_sha256": self.static_content_sha256,
            "embedding_sha256": self.embedding_sha256,
            "total_document_count": self.total_document_count,
            "trusted_postmortem_count": self.trusted_postmortem_count,
            "static_document_count": self.static_document_count,
            "embedding_validation_errors": self.embedding_validation_errors,
        }


def compute_full_corpus_snapshot(documents: list[dict], *, expected_embedding_dimensions: int, validate_embeddings: bool = True) -> FullCorpusSnapshot:
    """Builds a `FullCorpusSnapshot` from a list of already-fetched knowledge
    documents (e.g. a Mongo `find()` result converted to plain dicts, or a
    fixture list in tests) -- performs no I/O of its own. Static documents are
    those with `source_type` in `{"runbook", "architecture"}`; everything else
    (e.g. `trusted_postmortem`) is counted but excluded from the content/
    embedding hashes, since the frozen corpus contract only ever concerns the
    static chunks."""
    static_docs = [d for d in documents if d.get("source_type") in ("runbook", "architecture")]
    trusted_postmortem_count = sum(1 for d in documents if d.get("source_type") == "trusted_postmortem")

    validation_errors: dict[str, list[str]] = {}
    if validate_embeddings:
        for doc in static_docs:
            errors = validate_embedding(doc.get("embedding"), expected_embedding_dimensions)
            if errors:
                validation_errors[doc["doc_id"]] = errors

    return FullCorpusSnapshot(
        static_content_sha256=compute_full_content_snapshot_hash(static_docs),
        embedding_sha256=compute_embedding_snapshot_hash(static_docs),
        total_document_count=len(documents),
        trusted_postmortem_count=trusted_postmortem_count,
        static_document_count=len(static_docs),
        embedding_validation_errors=validation_errors,
    )


def compute_expected_static_content_sha256(runbooks_path: Path = RUNBOOKS_PATH) -> str:
    """The full-content snapshot hash the live static corpus is expected to
    match -- computed purely from the frozen source (`runbooks.json`) through
    the real chunking pipeline, zero embeddings, zero live I/O. Static chunks
    always have empty `metadata` by construction
    (`InMemoryKnowledgeRepository._ensure_static_loaded`/
    `MongoKnowledgeRepository.upsert_static_chunk` never set one), so this is
    directly comparable to a live snapshot's `static_content_sha256`."""
    records, _, _ = _build_static_chunk_records(runbooks_path)
    docs = [{**record, "metadata": {}} for record in records]
    return compute_full_content_snapshot_hash(docs)


def _canonical_snapshot_path(progress_dir: Path) -> Path:
    return progress_dir / "canonical_corpus_snapshot.json"


def require_canonical_corpus_snapshot(progress_dir: Path, current_snapshot: FullCorpusSnapshot) -> FullCorpusSnapshot:
    """M7 final integrity closure, Fix 2: capture-once / require-match-forever
    across every resumed invocation of one evaluation run -- not just a
    single invocation's own pre/post comparison (which cannot detect
    invocation 1 using corpus A and invocation 2 using corpus B, as long as
    each invocation's own start/end matched itself).

    If `progress_dir/canonical_corpus_snapshot.json` does not exist yet, this
    is the run's first invocation: `current_snapshot` is persisted, exactly
    once, and returned as-is. If it already exists, `current_snapshot` must
    equal it exactly (via `assert_snapshots_match()`) or
    `CorpusSnapshotMismatchError` is raised -- the persisted canonical
    snapshot is never overwritten, on any path.
    """
    path = _canonical_snapshot_path(progress_dir)
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(json.dumps(current_snapshot.as_dict(), indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
        os.replace(tmp, path)
        return current_snapshot

    canonical_payload = json.loads(path.read_text(encoding="utf-8"))
    canonical = FullCorpusSnapshot(**canonical_payload)
    assert_snapshots_match(canonical, current_snapshot)
    return canonical


def assert_snapshots_match(pre: FullCorpusSnapshot, post: FullCorpusSnapshot) -> None:
    """Raises `CorpusSnapshotMismatchError` (listing every mismatch found, not
    just the first) if a pre-run and post-run snapshot disagree on static
    content, embeddings, or document counts. Callers must treat this as a hard
    block on baseline finalization -- never a warning."""
    problems: list[str] = []
    if pre.static_content_sha256 != post.static_content_sha256:
        problems.append(f"static content hash changed: {pre.static_content_sha256} -> {post.static_content_sha256}")
    if pre.embedding_sha256 != post.embedding_sha256:
        problems.append(f"embedding hash changed: {pre.embedding_sha256} -> {post.embedding_sha256}")
    if pre.total_document_count != post.total_document_count:
        problems.append(f"total document count changed: {pre.total_document_count} -> {post.total_document_count}")
    if pre.trusted_postmortem_count != post.trusted_postmortem_count:
        problems.append(f"trusted_postmortem count changed: {pre.trusted_postmortem_count} -> {post.trusted_postmortem_count}")
    if problems:
        raise CorpusSnapshotMismatchError("; ".join(problems))
