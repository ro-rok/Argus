from typing import Annotated, TypedDict

from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages


class IncidentState(TypedDict):
    incident_id: str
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


def initial_state(alert_text: str, service: str, symptoms: list[str], incident_id: str = "") -> IncidentState:
    return {
        "incident_id": incident_id,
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
