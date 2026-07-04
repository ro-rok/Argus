import json
import re
from functools import lru_cache

from app.core.config import get_settings


def chunk_by_section(doc: dict) -> list[dict]:
    parts = re.split(r"(?m)^## ", doc["content"])
    chunks = []
    for part in parts:
        if not part.strip():
            continue
        section_name, _, body = part.partition("\n")
        chunks.append({
            "doc_id": doc["doc_id"],
            "service": doc["service"],
            "section": f"{doc['service']}: {section_name.strip()}",
            "text": f"{section_name.strip()}\n{body.strip()}",
        })
    return chunks


@lru_cache
def load_chunks() -> tuple[dict, ...]:
    path = get_settings().data_dir / "runbooks.json"
    with path.open(encoding="utf-8") as handle:
        runbooks = json.load(handle)
    return tuple(chunk for runbook in runbooks for chunk in chunk_by_section(runbook))


def _terms(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9_]+", text.lower()))


def retrieve_relevant_chunks_hybrid(query: str, service: str | None = None, k: int = 3) -> list[dict]:
    candidates = [c for c in load_chunks() if service is None or c["service"] in (service, "shared")]
    query_terms = _terms(query)
    scored = []
    for chunk in candidates:
        section_terms = _terms(chunk["section"])
        text_terms = _terms(chunk["text"])
        score = (len(query_terms & text_terms) / max(1, len(query_terms))) + (0.2 * len(query_terms & section_terms))
        scored.append((score, chunk))
    scored.sort(key=lambda item: item[0], reverse=True)
    best = scored[:k]
    max_score = max((score for score, _ in best), default=1.0) or 1.0
    return [dict(chunk, score=score / max_score) for score, chunk in best]
