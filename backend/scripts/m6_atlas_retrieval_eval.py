"""M6 live retrieval validation: run the 25-incident golden-set Hit@2 evaluation
against the real MongoDB Atlas-backed hybrid retrieval path (Atlas Vector Search +
Atlas Search lexical, fused in Python via the preserved rank-sum RRF algorithm).

Requires MONGODB_URI and OPENAI_API_KEY to be configured, and the knowledge base to
already be seeded (backend/scripts/seed_knowledge_base.py).

Run with:
    .venv\\Scripts\\python.exe backend/scripts/m6_atlas_retrieval_eval.py
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.agent.investigation.retrieval import retrieve_relevant_chunks_hybrid
from app.core.config import get_settings
from app.repositories.knowledge import MongoKnowledgeRepository, knowledge_repository


def main():
    settings = get_settings()
    if not settings.mongodb_uri:
        print("MONGODB_URI is not configured; cannot run the live Atlas retrieval eval.")
        return
    if not isinstance(knowledge_repository, MongoKnowledgeRepository):
        print("knowledge_repository is not Mongo-backed; aborting.")
        return

    incidents = json.loads((Path(__file__).resolve().parents[2] / "data" / "synthetic" / "incidents.json").read_text(encoding="utf-8"))

    correct = 0
    misses = []
    for incident in incidents:
        query = incident["alert_text"] + "\n" + "\n".join(incident["symptoms"])
        hits = retrieve_relevant_chunks_hybrid(query, service=incident["service"], k=2)
        hit_sections = [hit["section"] for hit in hits]
        if incident["relevant_runbook_section"] in hit_sections:
            correct += 1
        else:
            misses.append(incident["incident_id"])

    total = len(incidents)
    print(f"Atlas-backed hybrid retrieval Hit@2 = {correct}/{total}")
    print(f"Misses: {misses}")
    print(f"Baseline to compare against (pre-M6, process-local): 23/25, misses=['INC-001', 'INC-021']")


if __name__ == "__main__":
    main()
