"""M7 post-baseline integrity pass, Part 6: deterministic fake-stream tests for
`evaluations.boundary.consume_bounded_stream()`.

Every test here feeds a synthetic list of chunks shaped like a LangGraph
`stream_mode="updates"` generator -- no LangGraph, Groq, OpenAI, MongoDB Atlas,
or Redis dependency anywhere in this file. Proves each valid boundary stop
path, the forbidden-node fail-closed invariant (for all four forbidden nodes),
the safety cap, and that a partial audit is attached to any exception raised
mid-stream.
"""

import pytest

from evaluations.boundary import (
    FATAL_BOUNDARY_STOP_REASONS,
    FORBIDDEN_EVALUATION_NODES,
    SUCCESSFUL_BOUNDARY_STOP_REASONS,
    BoundaryValidationError,
    EvaluationBoundaryViolation,
    ExecutionBoundaryAudit,
    FatalBoundaryOutcomeError,
    consume_bounded_stream,
    validate_boundary_audit_for_terminal_record,
)
from evaluations.schemas import IncidentEvaluationRecord


def test_human_approval_interrupt_stop_path():
    chunks = [
        {"triage": {"severity": "P2"}},
        {"retrieve_context": {"retrieved_chunks": []}},
        {"plan_investigation": {"investigation_plan": "plan"}},
        {"gather_evidence": {"evidence": [], "evidence_rounds": 1}},
        {"hypothesis_generator": {"hypothesis": "x"}},
        {"evidence_validator": {"verification_sufficient": True}},
        {"confidence_scorer": {"confidence": 0.9}},
        {"propose_action": {"action_required": True, "escalation_reason": ""}},
        {"define_recovery_criteria": {"recovery_criteria": {"baseline_capture_failed": False}}},
        {"__interrupt__": ({"value": {"question": "approve?"}},)},
        {"execute_report": {"execution_result": {"status": "should_never_be_reached"}}},
    ]
    result = consume_bounded_stream(chunks, incident_id="INC-TEST", thread_id="t-1", initial_state={}, max_steps=40)
    assert result.audit.stop_reason == "human_approval_interrupt"
    assert result.audit.interrupt_observed is True
    assert result.decision_status == "action_proposed_pending_approval"
    assert result.audit.reached_nodes == [
        "triage", "retrieve_context", "plan_investigation", "gather_evidence",
        "hypothesis_generator", "evidence_validator", "confidence_scorer",
        "propose_action", "define_recovery_criteria",
    ]
    assert result.audit.forbidden_nodes_observed == []
    assert result.audit.safety_cap_fired is False
    assert "execute_report" not in result.audit.reached_nodes


def test_no_action_after_propose_action_stop_path():
    chunks = [
        {"triage": {}},
        {"propose_action": {"action_required": False, "escalation_reason": ""}},
        {"execute_report": {}},
    ]
    result = consume_bounded_stream(chunks, incident_id="INC-TEST", thread_id="t-2", initial_state={}, max_steps=40)
    assert result.audit.stop_reason == "no_action_after_propose_action"
    assert result.decision_status == "no_action_reported"
    assert result.audit.reached_nodes == ["triage", "propose_action"]


def test_no_action_after_propose_action_escalated():
    chunks = [
        {"propose_action": {"action_required": False, "escalation_reason": "insufficient evidence after 3 rounds"}},
    ]
    result = consume_bounded_stream(chunks, incident_id="INC-TEST", thread_id="t-3", initial_state={}, max_steps=40)
    assert result.decision_status == "escalated_insufficient_evidence"
    assert result.audit.stop_reason == "no_action_after_propose_action"


def test_baseline_capture_failed_stop_path():
    chunks = [
        {"propose_action": {"action_required": True, "escalation_reason": ""}},
        {"define_recovery_criteria": {"recovery_criteria": {"baseline_capture_failed": True}}},
        {"human_approval": {"approval_decision": "should_never_be_reached"}},
    ]
    result = consume_bounded_stream(chunks, incident_id="INC-TEST", thread_id="t-4", initial_state={}, max_steps=40)
    assert result.audit.stop_reason == "baseline_capture_failed"
    assert result.decision_status == "baseline_capture_failed"
    assert result.audit.reached_nodes == ["propose_action", "define_recovery_criteria"]
    assert "human_approval" not in result.audit.reached_nodes


def test_runner_safety_cap_fires_and_raises_fatal_not_a_normal_result():
    """M7 final integrity closure, Fix 3: a safety-cap termination must never
    silently produce an ordinary `BoundedStreamResult` -- it is a fail-closed
    structural guard, so it raises `FatalBoundaryOutcomeError` with a partial
    audit attached, exactly like `EvaluationBoundaryViolation` does."""
    chunks = [{"gather_evidence": {}} for _ in range(50)]
    with pytest.raises(FatalBoundaryOutcomeError) as exc_info:
        consume_bounded_stream(chunks, incident_id="INC-TEST", thread_id="t-5", initial_state={}, max_steps=5)

    audit = exc_info.value.boundary_audit_partial
    assert audit.safety_cap_fired is True
    assert audit.stop_reason == "runner_safety_cap"
    assert len(audit.reached_nodes) == 5


def test_unexpected_graph_end_fires_and_raises_fatal():
    """The stream ends (generator exhausted) without ever matching any
    defined stop condition -- also always fatal."""
    chunks = [{"triage": {}}, {"retrieve_context": {}}]
    with pytest.raises(FatalBoundaryOutcomeError) as exc_info:
        consume_bounded_stream(chunks, incident_id="INC-TEST", thread_id="t-5b", initial_state={}, max_steps=40)

    audit = exc_info.value.boundary_audit_partial
    assert audit.stop_reason == "unexpected_graph_end"
    assert audit.reached_nodes == ["triage", "retrieve_context"]


@pytest.mark.parametrize("forbidden_node", sorted(FORBIDDEN_EVALUATION_NODES))
def test_forbidden_node_raises_and_blocks(forbidden_node):
    chunks = [
        {"triage": {}},
        {"gather_evidence": {}},
        {forbidden_node: {"anything": "at all"}},
    ]
    with pytest.raises(EvaluationBoundaryViolation) as exc_info:
        consume_bounded_stream(chunks, incident_id="INC-TEST", thread_id="t-6", initial_state={}, max_steps=40)

    audit = exc_info.value.boundary_audit_partial
    assert audit.stop_reason == "forbidden_node_reached"
    assert audit.forbidden_nodes_observed == [forbidden_node]
    assert audit.reached_nodes == ["triage", "gather_evidence", forbidden_node]


def test_forbidden_node_after_a_normal_stop_condition_is_never_reachable_but_is_still_caught():
    """Even if a chunk simultaneously matched a normal stop condition AND
    contained a forbidden node in the same dict (a shape the real graph would
    never produce, but the boundary check must not assume that), the
    forbidden-node check fires first, before the normal stop logic ever gets a
    chance to silently absorb it."""
    chunks = [{"propose_action": {"action_required": False}, "execute_report": {}}]
    with pytest.raises(EvaluationBoundaryViolation):
        consume_bounded_stream(chunks, incident_id="INC-TEST", thread_id="t-7", initial_state={}, max_steps=40)


def _raising_chunk_iterable():
    yield {"triage": {}}
    yield {"gather_evidence": {}}
    raise RuntimeError("simulated provider/graph failure")


def test_generic_exception_mid_stream_gets_a_partial_audit_attached():
    with pytest.raises(RuntimeError) as exc_info:
        consume_bounded_stream(_raising_chunk_iterable(), incident_id="INC-TEST", thread_id="t-8", initial_state={}, max_steps=40)

    audit = exc_info.value.boundary_audit_partial
    assert audit.stop_reason == "graph_execution_error"
    assert audit.reached_nodes == ["triage", "gather_evidence"]
    assert audit.forbidden_nodes_observed == []


def test_node_output_folds_into_accumulated_state():
    chunks = [
        {"triage": {"severity": "P1"}},
        {"propose_action": {"action_required": False, "escalation_reason": ""}},
    ]
    result = consume_bounded_stream(chunks, incident_id="INC-TEST", thread_id="t-9", initial_state={"service": "checkout-service"}, max_steps=40)
    assert result.accumulated["severity"] == "P1"
    assert result.accumulated["service"] == "checkout-service"


def test_execution_boundary_audit_forbids_unknown_fields():
    from pydantic import ValidationError

    from evaluations.boundary import ExecutionBoundaryAudit

    valid_kwargs = dict(
        incident_id="INC-TEST", thread_id="t", reached_nodes=[], final_observed_node=None,
        stop_reason="human_approval_interrupt", interrupt_observed=True, stream_step_count=1,
        forbidden_nodes_observed=[], safety_cap_fired=False,
    )
    ExecutionBoundaryAudit(**valid_kwargs)  # sanity: valid construction succeeds
    with pytest.raises(ValidationError):
        ExecutionBoundaryAudit(**valid_kwargs, unexpected_field="oops")
