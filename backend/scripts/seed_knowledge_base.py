"""M6 knowledge-base bootstrap: seed static runbook/architecture chunks into the
persistent MongoDB Atlas `knowledge_chunks` collection and ensure the Atlas Vector
Search + Atlas Search (lexical) indexes exist and are queryable.

Idempotent: chunk doc_ids are stable (sha256 of doc_id+section), so re-running this
script upserts the same documents rather than duplicating them. Safe to run any
number of times against the same cluster.

Does NOT touch trusted postmortems (those are written by the graph's
update_knowledge_base node at investigation time, not by this script).

Run with:
    .venv\\Scripts\\python.exe backend/scripts/seed_knowledge_base.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.agent.investigation.retrieval import get_embedder, load_base_chunks, stable_chunk_id
from app.core.config import get_settings
from app.repositories.knowledge import KnowledgeDocument, MongoKnowledgeRepository, knowledge_repository


def main():
    settings = get_settings()
    if not settings.mongodb_uri:
        print("MONGODB_URI is not configured; nothing to seed (offline mode uses in-memory chunks).")
        return

    if not isinstance(knowledge_repository, MongoKnowledgeRepository):
        print("knowledge_repository is not Mongo-backed; aborting seed.")
        return

    repo = knowledge_repository
    chunks = load_base_chunks()
    print(f"Loaded {len(chunks)} static runbook/architecture chunks from data/synthetic/runbooks.json")

    texts = [chunk["text"] for chunk in chunks]
    print("Embedding chunks via text-embedding-3-small ...")
    embeddings = get_embedder().embed_documents(texts)

    seeded = 0
    for chunk, embedding in zip(chunks, embeddings):
        doc_id = stable_chunk_id(chunk["doc_id"], chunk["section"])
        source_type = "architecture" if chunk["service"] == "shared" else "runbook"
        doc = KnowledgeDocument(
            doc_id=doc_id,
            source_type=source_type,
            source_doc_id=chunk["doc_id"],
            service=chunk["service"],
            section=chunk["section"],
            text=chunk["text"],
            embedding=embedding,
            trusted=True,
        )
        repo.upsert_static_chunk(doc)
        seeded += 1

    print(f"Upserted {seeded} static chunks (idempotent by stable doc_id).")

    print("Ensuring Atlas Vector Search / Atlas Search indexes exist ...")
    repo.ensure_indexes()
    queryable = repo.wait_until_queryable(timeout=90)
    print(f"Indexes queryable: {queryable}")

    total_docs = repo.collection.count_documents({})
    print(f"knowledge_chunks collection now has {total_docs} total documents.")


if __name__ == "__main__":
    main()
