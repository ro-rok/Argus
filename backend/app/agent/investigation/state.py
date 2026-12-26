from typing import Annotated, TypedDict

from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages


class IncidentState(TypedDict):
    incident_id: str
    # "baseline" or "gated" (see gated.py); the outcome and chain are gated only.
    investigation_mode: str
    diagnosis_outcome: dict | None
    causal_chain: dict | None
    alert_text: str
    service: str
    symptoms: list[str]
    severity: str
    entities: dict
    retrieved_chunks: list[dict]
    investigation_plan: str
    messages: Annotated[list[BaseMessage], add_messages]
    evidence: list[dict]
    evidence_rounds: int
    hypothesis: str
    citations: list[str]
    hypothesis_history: list[dict]
    hypothesis_degraded: bool
    grounded: bool
    verification_feedback: str
    verification_sufficient: bool
    supported_claims: list[str]
    contradicted_claims: list[str]
    missing_evidence: list[str]
    evidence_progress_possible: bool
    confidence: float
    confidence_components: dict
    structured_causal_hypothesis: dict | None
    structured_causal_status: str
    structured_causal_grounding_errors: list[str]
    structured_causal_contract_metadata: dict | None
    # M8.8 Part A: additive Causal Contract V3 fields, generated alongside
    # (never instead of) the V2 fields above by the same node.
    structured_causal_hypothesis_v3: dict | None
    structured_causal_status_v3: str
    structured_causal_grounding_errors_v3: list[str]
    structured_causal_contract_metadata_v3: dict | None
    # M8.8 Part B: prompt hash/length only (never the prompt text itself).
    causal_prompt_trace: dict | None
    # Primary claims whose supporting references observed nothing.
    unobserved_claims: list[str]
    # M9.7 additive: ARGUS_CAUSAL_GROUNDING_V3 semantic result -- None/
    # "skipped_disabled" unless Settings.semantic_grounding_v3_enabled.
    structured_semantic_grounding_v3: dict | None
    structured_semantic_grounding_status_v3: str
    action_required: bool
    proposed_action: dict
    escalation_reason: str
    recovery_criteria: dict
    approval_decision: str
    approval_reason: str
    execution_result: dict
    recovery_check_result: dict
    resolution_status: str
    trust_level: str
    postmortem: str
    kb_doc_id: str


def initial_state(
    alert_text: str, service: str, symptoms: list[str], incident_id: str = "", investigation_mode: str = "baseline"
) -> IncidentState:
    return {
        "incident_id": incident_id,
        "investigation_mode": investigation_mode,
        "diagnosis_outcome": None,
        "causal_chain": None,
        "alert_text": alert_text,
        "service": service,
        "symptoms": symptoms,
        "severity": "",
        "entities": {},
        "retrieved_chunks": [],
        "investigation_plan": "",
        "messages": [],
        "evidence": [],
        "evidence_rounds": 0,
        "hypothesis": "",
        "citations": [],
        "hypothesis_history": [],
        "hypothesis_degraded": False,
        "grounded": False,
        "verification_feedback": "",
        "verification_sufficient": False,
        "supported_claims": [],
        "contradicted_claims": [],
        "missing_evidence": [],
        "evidence_progress_possible": True,
        "confidence": 0.0,
        "confidence_components": {},
        "structured_causal_hypothesis": None,
        "structured_causal_status": "unavailable",
        "structured_causal_grounding_errors": [],
        "structured_causal_contract_metadata": None,
        "structured_causal_hypothesis_v3": None,
        "structured_causal_status_v3": "unavailable",
        "structured_causal_grounding_errors_v3": [],
        "structured_causal_contract_metadata_v3": None,
        "causal_prompt_trace": None,
        "unobserved_claims": [],
        "structured_semantic_grounding_v3": None,
        "structured_semantic_grounding_status_v3": "skipped_disabled",
        "action_required": False,
        "proposed_action": {},
        "escalation_reason": "",
        "recovery_criteria": {},
        "approval_decision": "",
        "approval_reason": "",
        "execution_result": {},
        "recovery_check_result": {},
        "resolution_status": "unresolved",
        "trust_level": "untrusted",
        "postmortem": "",
        "kb_doc_id": "",
    }
