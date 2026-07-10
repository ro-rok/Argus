"""M9.7 Phase I: the remediation-safety invariant -- an unsupported or
contradicted root_cause_component/failure_mechanism ARGUS_CAUSAL_GROUNDING_V3
result must never positively justify an automated remediation action, even
when the existing ActionDecision LLM call itself said action_required=True.
Offline only -- llm_client.invoke_structured is monkeypatched throughout."""

from app.agent.investigation.nodes import REMEDIATION_GATING_SEMANTIC_FIELDS, propose_action_node, semantic_grounding_remediation_block_reason
from app.agent.investigation.schemas import ActionDecision
from app.agent.investigation import nodes


def _base_state(**overrides) -> dict:
    state = {
        "verification_sufficient": True,
        "hypothesis_degraded": False,
        "hypothesis": "payment-service dependency timeout caused checkout errors",
        "confidence": 0.8,
        "evidence": [],
        "evidence_rounds": 1,
        "missing_evidence": [],
        "structured_semantic_grounding_v3": None,
    }
    state.update(overrides)
    return state


def _grounding(root_cause_status="supported", mechanism_status="supported") -> dict:
    return {
        "contract_version": "ARGUS_CAUSAL_GROUNDING_V3",
        "incident_id": "INC-TEST",
        "assertions": [
            {"assertion_field": "root_cause_component", "assertion_value": "payment-service", "semantic_support_status": root_cause_status},
            {"assertion_field": "failure_mechanism", "assertion_value": "timeout", "semantic_support_status": mechanism_status},
            {"assertion_field": "symptom_component", "assertion_value": "checkout-service", "semantic_support_status": "unsupported"},
        ],
    }


def test_reason_helper_returns_none_when_grounding_not_computed():
    assert semantic_grounding_remediation_block_reason(_base_state()) is None


def test_reason_helper_returns_none_when_all_gating_fields_supported():
    state = _base_state(structured_semantic_grounding_v3=_grounding())
    assert semantic_grounding_remediation_block_reason(state) is None


def test_reason_helper_blocks_on_unsupported_root_cause():
    state = _base_state(structured_semantic_grounding_v3=_grounding(root_cause_status="unsupported"))
    reason = semantic_grounding_remediation_block_reason(state)
    assert reason is not None
    assert "root_cause_component" in reason


def test_reason_helper_blocks_on_contradicted_failure_mechanism():
    state = _base_state(structured_semantic_grounding_v3=_grounding(mechanism_status="contradicted"))
    reason = semantic_grounding_remediation_block_reason(state)
    assert reason is not None
    assert "failure_mechanism" in reason


def test_reason_helper_ignores_unsupported_secondary_field():
    """symptom_component is deliberately not a gating field -- a diagnosis
    can still act correctly even if a secondary field is weak, per Phase I's
    'does one unsupported secondary assertion invalidate the whole
    diagnosis?' -> no."""
    state = _base_state(structured_semantic_grounding_v3=_grounding())
    assert "symptom_component" not in REMEDIATION_GATING_SEMANTIC_FIELDS
    assert semantic_grounding_remediation_block_reason(state) is None


def test_reason_helper_blocks_on_insufficient_evidence_not_only_unsupported():
    state = _base_state(structured_semantic_grounding_v3=_grounding(root_cause_status="insufficient_evidence"))
    assert semantic_grounding_remediation_block_reason(state) is not None


def test_reason_helper_blocks_on_not_assessable():
    state = _base_state(structured_semantic_grounding_v3=_grounding(mechanism_status="not_assessable"))
    assert semantic_grounding_remediation_block_reason(state) is not None


def test_propose_action_node_overrides_action_required_true_when_grounding_blocks(monkeypatch):
    def fake_invoke_structured(schema, messages):
        assert schema is ActionDecision
        return ActionDecision(action_required=True, action_type="restart_pod", action_target="payment-service", reasoning="rollback the bad deploy")

    monkeypatch.setattr(nodes.llm_client, "invoke_structured", fake_invoke_structured)
    state = _base_state(structured_semantic_grounding_v3=_grounding(mechanism_status="unsupported"))
    result = propose_action_node(state)
    assert result["action_required"] is False
    assert result["proposed_action"]["type"] == "none"
    assert "failure_mechanism" in result["escalation_reason"]


def test_propose_action_node_preserves_action_required_true_when_grounding_supports(monkeypatch):
    def fake_invoke_structured(schema, messages):
        return ActionDecision(action_required=True, action_type="restart_pod", action_target="payment-service", reasoning="rollback the bad deploy")

    monkeypatch.setattr(nodes.llm_client, "invoke_structured", fake_invoke_structured)
    state = _base_state(structured_semantic_grounding_v3=_grounding())
    result = propose_action_node(state)
    assert result["action_required"] is True
    assert result["proposed_action"]["type"] == "restart_pod"


def test_propose_action_node_unaffected_when_grounding_not_computed(monkeypatch):
    """Feature disabled (default) -- byte-identical to pre-M9.7 behavior."""
    def fake_invoke_structured(schema, messages):
        return ActionDecision(action_required=True, action_type="restart_pod", action_target="payment-service", reasoning="x")

    monkeypatch.setattr(nodes.llm_client, "invoke_structured", fake_invoke_structured)
    state = _base_state(structured_semantic_grounding_v3=None)
    result = propose_action_node(state)
    assert result["action_required"] is True
