"""M9.3: MODEL_VALIDATION_INPUT_V1 -- the bounded-evidence input contract
every compared model receives for a given case. Built once per case, before
any live model call, and hash-bound so every compared model is provably
given byte-identical evidence/context content for that case.
"""

from __future__ import annotations

import hashlib
import json
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

MODEL_VALIDATION_INPUT_CONTRACT_VERSION = "MODEL_VALIDATION_INPUT_V1"


class InputEvidenceItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    evidence_id: str
    tool: str | None = None
    tool_args_scrubbed: dict | None = None
    result_summary: str


class InputRetrievedContextItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    doc_id: str
    section: str
    text: str
    score: float | None = None


class ModelValidationInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    contract_version: Literal[MODEL_VALIDATION_INPUT_CONTRACT_VERSION] = MODEL_VALIDATION_INPUT_CONTRACT_VERSION
    case_id: str
    source_incident_id: str
    suite: Literal["suite_a_real_incident", "suite_b_golden_shadow"]
    source_artifact_hashes: dict[str, str]
    service: str
    alert_text: str
    symptoms: list[str]
    evidence_items: list[InputEvidenceItem] = Field(default_factory=list)
    retrieved_context_items: list[InputRetrievedContextItem] = Field(default_factory=list)
    allowed_evidence_ids: list[str] = Field(default_factory=list)
    historical_evidence_limitations: list[str] = Field(default_factory=list)
    scrub_status: Literal["scrubbed"] = "scrubbed"
    input_sha256: str = ""

    def canonical_content(self) -> dict:
        payload = self.model_dump(mode="json")
        payload.pop("input_sha256", None)
        return payload

    def compute_input_sha256(self) -> str:
        canonical = json.dumps(self.canonical_content(), sort_keys=True)
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def finalize_input(model_input: ModelValidationInput) -> ModelValidationInput:
    """Sets input_sha256 from the record's own canonical content. Call this
    exactly once per constructed record, before persisting or serving it to
    any model."""
    return model_input.model_copy(update={"input_sha256": model_input.compute_input_sha256()})


def render_prompt(model_input: ModelValidationInput) -> str:
    """The single canonical prompt-rendering function -- every compared
    model receives byte-identical rendered content from this function
    (provider-required message-envelope formatting, e.g. system/human
    message wrapping, may differ per client library, but the substantive
    text is identical for all models on a given case)."""
    evidence_lines = "\n".join(
        f"- [{item.evidence_id}] tool={item.tool} args={item.tool_args_scrubbed} result={item.result_summary}"
        for item in model_input.evidence_items
    ) or "(none persisted for this case)"
    context_lines = "\n".join(
        f"- [{item.doc_id}] {item.section}: {item.text}"
        for item in model_input.retrieved_context_items
    ) or "(none)"
    limitations_lines = "\n".join(f"- {item}" for item in model_input.historical_evidence_limitations) or "(none)"

    return (
        "You are investigating a production incident. Produce a structured causal diagnosis using ONLY the "
        "evidence and retrieved context below -- do not assume any fact not listed here.\n\n"
        f"Service alerting: {model_input.service}\n"
        f"Alert: {model_input.alert_text}\n"
        f"Symptoms: {', '.join(model_input.symptoms)}\n\n"
        f"Evidence gathered so far:\n{evidence_lines}\n\n"
        f"Retrieved knowledge-base context:\n{context_lines}\n\n"
        f"Known limitations of this evidence set:\n{limitations_lines}\n\n"
        "Respond with: symptom_component, root_cause_component, failure_mechanism, dependency_or_resource, "
        "causal_consequence, evidence_ids_used (only IDs listed above), a short explanation, a confidence score "
        "(0-1), and any tool_query_suggestions that might strengthen the diagnosis."
    )
