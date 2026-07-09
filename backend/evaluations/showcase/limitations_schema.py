"""M9.5: ARGUS_LIMITATIONS_V1 -- schema for ARGUS's evidence-backed known
limitations. A single source of truth (`backend/scripts/build_limitations.py`'s
LIMITATIONS list) renders both `docs/ARGUS_LIMITATIONS_AND_ENGINEERING_
DECISIONS.md` (reviewer-readable) and `showcase/limitations.json`
(frontend-consumable), so the two can never drift out of sync with each
other.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

LIMITATIONS_CONTRACT_VERSION = "ARGUS_LIMITATIONS_V1"


class LimitationEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: int = Field(ge=1)
    slug: str = Field(min_length=1)
    title: str = Field(min_length=1)
    limitation: str = Field(min_length=1)
    evidence: str = Field(min_length=1)
    current_mitigation: str = Field(min_length=1)
    why_accepted: str = Field(min_length=1)
    future_engineering_path: str = Field(min_length=1)
    relevant_artifacts: list[str] = Field(min_length=1)


class LimitationsDocument(BaseModel):
    model_config = ConfigDict(extra="forbid")

    contract_version: str = LIMITATIONS_CONTRACT_VERSION
    limitation_count: int
    limitations: list[LimitationEntry]
