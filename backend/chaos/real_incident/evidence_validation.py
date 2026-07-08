"""M8.5 Phase 4: V2 tool/retrieval evidence-ID validation for a completed
real-incident record.

One-directional read of `app.agent.investigation.evidence_identity` (never
imported back -- see `backend/chaos/real_incident/__init__.py`). This module
never constructs or reinterprets an evidence ID; it only re-validates IDs
the production `gather_evidence_node`/`retrieve_context_node` already
assigned, using the exact same fail-closed `validate_evidence_id()` the
production grounding path uses -- a foreign-incident or malformed ID cannot
be made to "pass" by anything in this module.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from app.agent.investigation.evidence_identity import EVIDENCE_ID_SCHEMA_V2, validate_evidence_id

MAX_INVALID_EXAMPLES = 10


@dataclass(frozen=True)
class InvalidEvidenceId:
    evidence_id: str
    status: str


@dataclass(frozen=True)
class EvidenceIdValidationSummary:
    total_evidence_ids: int
    valid_count: int
    invalid_count: int
    invalid_examples: tuple[InvalidEvidenceId, ...] = field(default_factory=tuple)

    @property
    def all_valid(self) -> bool:
        return self.invalid_count == 0

    def to_dict(self) -> dict:
        return {
            "total_evidence_ids": self.total_evidence_ids,
            "valid_count": self.valid_count,
            "invalid_count": self.invalid_count,
            "invalid_examples": [{"evidence_id": e.evidence_id, "status": e.status} for e in self.invalid_examples],
            "all_valid": self.all_valid,
        }


def validate_all_evidence_ids(*, incident_id: str, evidence: list[dict], retrieved_chunks: list[dict]) -> EvidenceIdValidationSummary:
    """Validates every evidence ID present on a completed incident's own
    `evidence`/`retrieved_chunks` state lists against the V2 schema, scoped
    to `incident_id`. An evidence entry with no `evidence_id` at all
    (should never happen for a post-M7.4 production run, but this module
    must not silently skip it) is treated as `empty_identifier`, i.e.
    invalid."""
    ids: list[str] = []
    for entry in evidence or []:
        ids.append(entry.get("evidence_id") or "")
    for chunk in retrieved_chunks or []:
        ids.append(chunk.get("evidence_id") or "")

    invalid: list[InvalidEvidenceId] = []
    for evidence_id in ids:
        result = validate_evidence_id(evidence_id, current_incident_id=incident_id, schema_version=EVIDENCE_ID_SCHEMA_V2)
        if not result.valid:
            invalid.append(InvalidEvidenceId(evidence_id=evidence_id, status=result.status))

    return EvidenceIdValidationSummary(
        total_evidence_ids=len(ids),
        valid_count=len(ids) - len(invalid),
        invalid_count=len(invalid),
        invalid_examples=tuple(invalid[:MAX_INVALID_EXAMPLES]),
    )
