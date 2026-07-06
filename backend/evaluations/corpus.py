"""Static-corpus identity for the M7 benchmark's contamination isolation strategy.

Chosen strategy (see ARGUS_E2E_EVALUATION_V1.md, "Benchmark contamination
isolation"): the M7 benchmark retrieval boundary uses a freshly constructed
`app.repositories.knowledge.InMemoryKnowledgeRepository`, seeded only from the
static `data/synthetic/runbooks.json` chunks -- never the live Atlas
`knowledge_chunks` collection, which may already hold trusted postmortems written
by real development/M5/M6 runs. A fresh in-memory repository structurally cannot
see those documents: it starts with zero trusted-postmortem entries and the M7
execution boundary (Phase 5) never reaches `update_knowledge_base`, so nothing is
ever written to it either.

This module is the "tiny offline abstraction" needed to define that contract now:
a deterministic identity (hash + count) for the frozen static corpus, so a future
evaluator run can assert it loaded exactly the corpus this spec was frozen against.
It does not construct or touch a live repository -- that wiring is M7.2/M7.3 work.
"""

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
RUNBOOKS_PATH = REPO_ROOT / "data" / "synthetic" / "runbooks.json"


@dataclass(frozen=True)
class StaticCorpusIdentity:
    corpus_id: str
    doc_count: int
    sha256: str
    source_path: str


def compute_static_corpus_identity(path: Path = RUNBOOKS_PATH) -> StaticCorpusIdentity:
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    docs = json.loads(raw)
    return StaticCorpusIdentity(
        corpus_id=f"static-runbooks-v1-{digest[:16]}",
        doc_count=len(docs),
        sha256=digest,
        source_path=str(path.relative_to(REPO_ROOT)).replace("\\", "/"),
    )
