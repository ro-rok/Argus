"""M9.1: PHASE_B_KNOWLEDGE_DOCUMENT_V1 -- the metadata contract every Phase B
showcase knowledge-corpus document must declare in its YAML frontmatter.

Phase B is an additive documentation corpus (`backend/knowledge/phase_b/`)
representing ARGUS's production/demo operational knowledge base, distinct
from and never replacing the existing M6 synthetic corpus
(`data/synthetic/runbooks.json`). This module only defines and validates the
per-document metadata contract; `corpus.py` discovers/parses documents and
`backend/scripts/seed_phase_b_knowledge.py` builds the deterministic corpus
manifest and (optionally) inserts eligible chunks into the real knowledge
repository.

Retrieval-eligibility boundary (read this before adding a document):
a document whose `knowledge_time_scope` is `post_incident` and whose
`derived_from_incident_id` names one of the real chaos incidents
(REAL-INC-001/002/003) MUST declare `retrieval_eligible: false` -- this is
enforced structurally below, not left to reviewer discipline, because such
a document's very existence proves the diagnosis the retrieval corpus would
otherwise leak into a future evaluation of that same incident. Overriding
this requires a documented temporal/provenance policy this module does not
yet implement; no Phase B document currently claims one.
"""

from __future__ import annotations

from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

PHASE_B_METADATA_CONTRACT_VERSION = "ARGUS_PHASE_B_KNOWLEDGE_DOCUMENT_V1"

DocumentType = Literal[
    "architecture_overview",
    "dependency_map",
    "runbook",
    "observability_guide",
    "incident_response_playbook",
    "postmortem",
    "recovery_verification_guide",
    "rollback_procedure_guide",
]

KnowledgeCategory = Literal["static_operational", "trusted_postmortem", "showcase_only_explanatory"]
TrustStatus = Literal["trusted", "showcase_only"]
KnowledgeTimeScope = Literal["pre_incident", "post_incident", "timeless"]

KNOWN_SERVICE_SCOPES = frozenset(
    {
        "checkout-service",
        "payment-service",
        "product-catalog-service",
        "gateway",
        "cart-service",
        "shipping-service",
        "support-assistant-service",
        "shared",
    }
)

# M9.6: extended to cover REAL-INC-004/005 (chaos-002/003) -- additive only,
# tightens the same contamination boundary to the two new real incidents
# rather than loosening anything already enforced for REAL-INC-001/002/003.
REAL_INCIDENT_IDS = frozenset({"REAL-INC-001", "REAL-INC-002", "REAL-INC-003", "REAL-INC-004", "REAL-INC-005"})

# Source-type mapping for insertion into the existing production
# KnowledgeDocument contract (backend/app/repositories/knowledge.py's
# RETRIEVABLE_SOURCE_TYPES = ("runbook", "architecture", "trusted_postmortem")).
# This module never adds a new source_type value to that contract -- every
# Phase B document_type maps onto one of the three existing values.
DOCUMENT_TYPE_TO_KNOWLEDGE_SOURCE_TYPE: dict[str, str] = {
    "architecture_overview": "architecture",
    "dependency_map": "architecture",
    "runbook": "runbook",
    "observability_guide": "runbook",
    "incident_response_playbook": "runbook",
    "postmortem": "trusted_postmortem",
    "recovery_verification_guide": "runbook",
    "rollback_procedure_guide": "runbook",
}


class PhaseBDocumentMetadata(BaseModel):
    model_config = ConfigDict(extra="forbid")

    contract_version: Literal[PHASE_B_METADATA_CONTRACT_VERSION] = PHASE_B_METADATA_CONTRACT_VERSION
    doc_id: str = Field(min_length=1)
    document_type: DocumentType
    service_scope: str
    knowledge_category: KnowledgeCategory
    trust_status: TrustStatus
    version: str = Field(min_length=1)
    created_at: str = Field(min_length=1)
    source_provenance: str = Field(min_length=1)
    knowledge_time_scope: KnowledgeTimeScope
    retrieval_eligible: bool
    retrieval_exclusion_reason: str | None = None
    derived_from_incident_id: str | None = None

    @model_validator(mode="after")
    def _check_service_scope(self) -> "PhaseBDocumentMetadata":
        if self.service_scope not in KNOWN_SERVICE_SCOPES:
            raise ValueError(f"Unknown service_scope {self.service_scope!r}; expected one of {sorted(KNOWN_SERVICE_SCOPES)}")
        return self

    @model_validator(mode="after")
    def _check_exclusion_reason_present_when_ineligible(self) -> "PhaseBDocumentMetadata":
        if not self.retrieval_eligible and not (self.retrieval_exclusion_reason or "").strip():
            raise ValueError(f"{self.doc_id}: retrieval_eligible=false requires a non-empty retrieval_exclusion_reason")
        return self

    @model_validator(mode="after")
    def _check_real_incident_postmortem_default_ineligible(self) -> "PhaseBDocumentMetadata":
        # The core M9.1 contamination boundary: a post_incident document
        # derived from one of the three real chaos incidents defaults to
        # retrieval_eligible=false unless a documented override policy says
        # otherwise -- no Phase B document in this corpus currently claims
        # one, so this is a hard rule for now.
        if (
            self.knowledge_time_scope == "post_incident"
            and self.derived_from_incident_id in REAL_INCIDENT_IDS
            and self.retrieval_eligible
        ):
            raise ValueError(
                f"{self.doc_id}: post_incident document derived from {self.derived_from_incident_id} "
                "must declare retrieval_eligible=false (no override policy present)"
            )
        return self

    @model_validator(mode="after")
    def _check_showcase_only_never_eligible(self) -> "PhaseBDocumentMetadata":
        if self.knowledge_category == "showcase_only_explanatory" and self.retrieval_eligible:
            raise ValueError(f"{self.doc_id}: showcase_only_explanatory material must never be retrieval_eligible")
        return self

    @property
    def knowledge_source_type(self) -> str:
        return DOCUMENT_TYPE_TO_KNOWLEDGE_SOURCE_TYPE[self.document_type]


class PhaseBDocument(BaseModel):
    model_config = ConfigDict(extra="forbid")

    metadata: PhaseBDocumentMetadata
    relative_path: str
    body: str
    body_sha256: str


FRONTMATTER_DELIMITER = "---"


def parse_phase_b_markdown(raw_text: str) -> tuple[PhaseBDocumentMetadata, str]:
    """Splits a Phase B markdown file into (validated metadata, body text).

    Expects a leading YAML frontmatter block delimited by `---` lines,
    identical in shape to common static-site-generator frontmatter.
    """
    if not raw_text.startswith(f"{FRONTMATTER_DELIMITER}\n"):
        raise ValueError("Phase B document must start with a '---' YAML frontmatter block")
    _, _, remainder = raw_text.partition(f"{FRONTMATTER_DELIMITER}\n")
    frontmatter_text, delimiter_found, body = remainder.partition(f"\n{FRONTMATTER_DELIMITER}\n")
    if not delimiter_found:
        raise ValueError("Phase B document frontmatter block is not closed with a second '---' line")
    raw_metadata = yaml.safe_load(frontmatter_text) or {}
    metadata = PhaseBDocumentMetadata.model_validate(raw_metadata)
    return metadata, body.lstrip("\n")
