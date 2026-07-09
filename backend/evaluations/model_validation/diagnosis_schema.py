"""M9.3: the structured-output schema every compared model is asked to
fill from a MODEL_VALIDATION_INPUT_V1 record. Deliberately mirrors Causal
Contract V3's field set (symptom_component/root_cause_component split,
per the REAL-INC-001 finding) but is its own schema, independent of
`app.agent.investigation.causal_schemas` -- this module must never import
from `app.*`, matching the existing evaluations/chaos convention of zero
import dependency on production code.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

MODEL_DIAGNOSIS_CONTRACT_VERSION = "ARGUS_MODEL_VALIDATION_DIAGNOSIS_V1"


class ToolQuerySuggestion(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tool_name: str
    query: str | None = None
    rationale: str


class ModelDiagnosisOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    symptom_component: str = Field(description="The service/component that raised the alert or shows the user-visible symptoms.")
    root_cause_component: str = Field(description="The service/component/resource believed to be the actual failed or degraded cause.")
    failure_mechanism: str = Field(description="How root_cause_component actually failed.")
    dependency_or_resource: str | None = Field(default=None, description="The downstream dependency/resource relationship involved, if applicable.")
    causal_consequence: str = Field(description="What happened as a result of the failure, as observed.")
    evidence_ids_used: list[str] = Field(default_factory=list, description="Evidence/context IDs (from the provided bounded input only) that support this diagnosis.")
    explanation: str = Field(description="A short (2-4 sentence) explanation of the reasoning.")
    confidence: float = Field(ge=0.0, le=1.0)
    tool_query_suggestions: list[ToolQuerySuggestion] = Field(default_factory=list, description="Optional: additional search_logs/query_metrics calls that might strengthen this diagnosis.")
