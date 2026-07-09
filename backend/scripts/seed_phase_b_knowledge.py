"""M9.1: Phase B knowledge-corpus seeding.

Deterministic, idempotent seeding script for the Phase B showcase knowledge
corpus (`backend/knowledge/phase_b/`), additive to and never replacing the
existing M6 static corpus seeded by `seed_knowledge_base.py`.

Default behavior (no flags): local-manifest-only. Discovers every Phase B
document, validates its frontmatter, and writes a deterministic corpus
manifest to `backend/knowledge/phase_b/manifest/phase_b_corpus_manifest.json`.
No network/database calls are made in this mode, regardless of whether
MONGODB_URI happens to be set in the environment -- this script never
imports `app.repositories.knowledge`'s auto-connecting singleton unless
`--seed-atlas` is explicitly passed.

`--seed-atlas`: additionally upserts every `retrieval_eligible: true`
document into the real `knowledge_chunks` collection via
`MongoKnowledgeRepository.upsert_static_chunk` (idempotent by stable chunk
id; never deletes existing documents, so unrelated trusted memory -- e.g.
runtime-written trusted postmortems -- is left untouched). Requires
MONGODB_URI to be configured; aborts cleanly otherwise.

`retrieval_eligible: false` documents (the three REAL-INC-00N-derived
postmortems) are never inserted into the knowledge repository in either
mode -- see `evaluations/phase_b/metadata_schema.py`'s contamination-
boundary validators, enforced structurally, not just by this script's own
filtering.

Run with:
    python backend/scripts/seed_phase_b_knowledge.py [--seed-atlas]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from evaluations.phase_b.corpus import (  # noqa: E402
    PHASE_B_ROOT,
    build_corpus_manifest,
    discover_phase_b_documents,
    retrieval_eligible_documents,
    retrieval_excluded_documents,
    stable_phase_b_chunk_id,
)

MANIFEST_OUTPUT_PATH = PHASE_B_ROOT / "manifest" / "phase_b_corpus_manifest.json"


def write_manifest() -> dict:
    documents = discover_phase_b_documents()
    manifest = build_corpus_manifest(documents)
    MANIFEST_OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST_OUTPUT_PATH.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return manifest


def seed_atlas(documents) -> int:
    """Upserts every retrieval-eligible Phase B document into the real
    knowledge_chunks collection. Only called when --seed-atlas is passed."""
    from app.agent.investigation.retrieval import get_embedder  # noqa: PLC0415
    from app.core.config import get_settings  # noqa: PLC0415
    from app.repositories.knowledge import (  # noqa: PLC0415
        KnowledgeDocument,
        MongoKnowledgeRepository,
        build_knowledge_repository,
    )

    settings = get_settings()
    if not settings.mongodb_uri:
        print("--seed-atlas requested but MONGODB_URI is not configured; skipping live insertion.")
        return 0

    repository = build_knowledge_repository()
    if not isinstance(repository, MongoKnowledgeRepository):
        print("--seed-atlas requested but knowledge_repository is not Mongo-backed; skipping live insertion.")
        return 0

    eligible = retrieval_eligible_documents(documents)
    texts = [doc.body for doc in eligible]
    print(f"Embedding {len(texts)} retrieval-eligible Phase B documents via {settings.embedding_model} ...")
    embeddings = get_embedder().embed_documents(texts) if texts else []

    seeded = 0
    for doc, embedding in zip(eligible, embeddings):
        knowledge_doc = KnowledgeDocument(
            doc_id=stable_phase_b_chunk_id(doc.metadata.doc_id),
            source_type=doc.metadata.knowledge_source_type,
            source_doc_id=doc.metadata.doc_id,
            service=doc.metadata.service_scope,
            section=f"{doc.metadata.service_scope}: {doc.metadata.doc_id}",
            text=doc.body,
            embedding=embedding,
            trusted=True,
            metadata={
                "phase_b_document_type": doc.metadata.document_type,
                "phase_b_version": doc.metadata.version,
                "phase_b_knowledge_time_scope": doc.metadata.knowledge_time_scope,
            },
        )
        repository.upsert_static_chunk(knowledge_doc)
        seeded += 1

    repository.ensure_indexes()
    print(f"Upserted {seeded} Phase B chunks into knowledge_chunks (idempotent by stable chunk id).")
    return seeded


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--seed-atlas",
        action="store_true",
        help="Also upsert retrieval-eligible Phase B documents into the live knowledge_chunks collection.",
    )
    args = parser.parse_args()

    documents = discover_phase_b_documents()
    eligible = retrieval_eligible_documents(documents)
    excluded = retrieval_excluded_documents(documents)

    manifest = write_manifest()
    print(f"Discovered {len(documents)} Phase B documents ({len(eligible)} retrieval-eligible, {len(excluded)} excluded).")
    print(f"Wrote {MANIFEST_OUTPUT_PATH} (corpus_content_hash={manifest['corpus_content_hash'][:16]}...).")
    for doc in excluded:
        print(f"  excluded: {doc.metadata.doc_id} -- {doc.metadata.retrieval_exclusion_reason}")

    if args.seed_atlas:
        seed_atlas(documents)
    else:
        print("Local-manifest-only mode (pass --seed-atlas to also insert into the live knowledge_chunks collection).")


if __name__ == "__main__":
    main()
