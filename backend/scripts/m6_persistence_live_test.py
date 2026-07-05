"""M6 live persistence validation: proves trusted semantic memory survives a process
restart, and that untrusted resolutions are excluded from the retrievable corpus.

Two invocation modes, run as separate OS processes (subprocess, not just separate
function calls in one interpreter) so "process recreated" is a real claim:

    python m6_persistence_live_test.py insert <doc_id>    # process A: inserts + exits
    python m6_persistence_live_test.py retrieve <doc_id>  # process B: fresh import, retrieves

With no arguments, orchestrates both as subprocesses plus the untrusted-exclusion
check and cleans up the test fixture afterward.

Run with:
    .venv\\Scripts\\python.exe backend/scripts/m6_persistence_live_test.py
"""

import subprocess
import sys
import time
import uuid
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
PYTHON = REPO_ROOT / ".venv" / "Scripts" / "python.exe"
SCRIPT = Path(__file__).resolve()
BACKEND_DIR = REPO_ROOT / "backend"

sys.path.insert(0, str(BACKEND_DIR))

TEST_SERVICE = "checkout-service"
TEST_TEXT = "Root cause: m6-persistence-live-test synthetic verified resolution for cross-process retrieval proof."


def _insert(doc_id: str):
    from app.agent.investigation.retrieval import add_trusted_postmortem_chunk

    inserted = add_trusted_postmortem_chunk({
        "doc_id": doc_id,
        "service": TEST_SERVICE,
        "section": f"{TEST_SERVICE}: Postmortem - m6 persistence test",
        "text": TEST_TEXT,
        "trust_level": "high",
    })
    print(f"RESULT insert_trusted={inserted}")


def _retrieve(doc_id: str):
    from app.agent.investigation.retrieval import retrieve_relevant_chunks_hybrid
    from app.repositories.knowledge import knowledge_repository

    direct = [d for d in knowledge_repository.candidate_documents(service=TEST_SERVICE) if d.doc_id == doc_id]
    print(f"RESULT direct_lookup_found={len(direct) == 1}")

    # Atlas Search/Vector Search index propagation is near-real-time, not instant --
    # a document inserted moments ago by a different process may take a few seconds
    # to become visible to $search/$vectorSearch. Poll briefly before failing.
    found_via_hybrid = False
    deadline = time.time() + 30
    while time.time() < deadline:
        results = retrieve_relevant_chunks_hybrid(TEST_TEXT, service=TEST_SERVICE, k=5)
        if any(r["doc_id"] == doc_id for r in results):
            found_via_hybrid = True
            break
        time.sleep(3)
    print(f"RESULT found_via_hybrid_retrieval={found_via_hybrid}")


def _check_untrusted_exclusion() -> bool:
    from app.agent.investigation import nodes
    from app.repositories.knowledge import knowledge_repository

    untrusted_incident_id = f"INC-M6-UNTRUSTED-{uuid.uuid4().hex[:8]}"
    result = nodes.update_knowledge_base_node({
        "incident_id": untrusted_incident_id,
        "service": TEST_SERVICE,
        "hypothesis": "unverified hypothesis, should never become retrievable",
        "postmortem": "should never be retrievable",
        "resolution_status": "unresolved",
        "trust_level": "untrusted",
    })
    kb_doc_id_empty = result["kb_doc_id"] == ""
    present = [d for d in knowledge_repository.candidate_documents(service=TEST_SERVICE) if d.doc_id == f"postmortem-{untrusted_incident_id}"]
    print(f"RESULT untrusted_kb_doc_id_empty={kb_doc_id_empty}")
    print(f"RESULT untrusted_doc_absent_from_repository={len(present) == 0}")
    return kb_doc_id_empty and len(present) == 0


def _cleanup(doc_id: str):
    from app.repositories.knowledge import MongoKnowledgeRepository, knowledge_repository

    if isinstance(knowledge_repository, MongoKnowledgeRepository):
        knowledge_repository.collection.delete_one({"doc_id": doc_id})
        print(f"Cleaned up test fixture {doc_id}")


def _run_subprocess(mode: str, doc_id: str) -> str:
    proc = subprocess.run(
        [str(PYTHON), str(SCRIPT), mode, doc_id],
        cwd=str(REPO_ROOT / "backend"),
        capture_output=True,
        text=True,
        timeout=120,
    )
    print(proc.stdout)
    if proc.returncode != 0:
        print(proc.stderr)
        raise RuntimeError(f"{mode} subprocess failed with exit code {proc.returncode}")
    return proc.stdout


def orchestrate():
    doc_id = f"postmortem-M6-PERSISTENCE-TEST-{uuid.uuid4().hex[:8]}"
    print(f"Test doc_id: {doc_id}")

    print("\n=== Process A: insert trusted memory, then exit ===")
    insert_output = _run_subprocess("insert", doc_id)

    print("=== Process B: fresh process, retrieve after 'restart' ===")
    retrieve_output = _run_subprocess("retrieve", doc_id)

    print("=== Untrusted-exclusion check (same process is fine; this is a logical, not a persistence, guarantee) ===")
    untrusted_excluded = _check_untrusted_exclusion()

    print("=== Cleanup ===")
    _cleanup(doc_id)

    trusted_persisted = "RESULT direct_lookup_found=True" in retrieve_output and "RESULT found_via_hybrid_retrieval=True" in retrieve_output
    print(f"\nTRUSTED_MEMORY_PERSISTED_ACROSS_RESTART={trusted_persisted}")
    print(f"UNTRUSTED_MEMORY_EXCLUDED={untrusted_excluded}")


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "insert":
        _insert(sys.argv[2])
    elif len(sys.argv) >= 3 and sys.argv[1] == "retrieve":
        _retrieve(sys.argv[2])
    else:
        orchestrate()
