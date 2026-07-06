"""M7 final integrity closure, Fix 3:
`evaluations.boundary.validate_boundary_audit_for_terminal_record()` -- the
comprehensive per-incident gate that must run before any metric is computed
or any run finalized. No live provider/infrastructure call anywhere in this
file; everything is a hand-built `IncidentEvaluationRecord`/
`ExecutionBoundaryAudit` pair.
"""

import pytest

from evaluations.boundary import (
    FATAL_BOUNDARY_STOP_REASONS,
    SUCCESSFUL_BOUNDARY_STOP_REASONS,
    BoundaryValidationError,
    ExecutionBoundaryAudit,
    validate_boundary_audit_for_terminal_record,
)
from evaluations.schemas import IncidentEvaluationRecord


def _record(**overrides) -> IncidentEvaluationRecord:
    base = dict(
        evaluator_version="ARGUS_E2E_TEST_V1",
        evaluation_run_id="test-run",
        incident_id="INC-001",
        service="checkout-service",
        expected_root_cause_label="checkout_promo_code_null_pointer_deploy",
        predicted_root_cause_label="unresolved",
        root_cause_normalization_provenance="unresolved",
        decision_status="no_action_reported",
        evaluation_errors=[],
    )
    base.update(overrides)
    return IncidentEvaluationRecord(**base)


def _audit(**overrides) -> ExecutionBoundaryAudit:
    base = dict(
        incident_id="INC-001", thread_id="t-1", reached_nodes=["triage", "propose_action"],
        final_observed_node="propose_action", stop_reason="no_action_after_propose_action",
        interrupt_observed=False, stream_step_count=2, forbidden_nodes_observed=[], safety_cap_fired=False,
    )
    base.update(overrides)
    return ExecutionBoundaryAudit(**base)


@pytest.mark.parametrize("reason", sorted(SUCCESSFUL_BOUNDARY_STOP_REASONS))
def test_each_successful_stop_reason_passes_for_a_successful_record(reason):
    validate_boundary_audit_for_terminal_record(_record(evaluation_errors=[]), _audit(stop_reason=reason))  # must not raise


@pytest.mark.parametrize("reason", sorted(FATAL_BOUNDARY_STOP_REASONS))
def test_each_fatal_stop_reason_always_raises_even_on_an_errored_record(reason):
    with pytest.raises(BoundaryValidationError):
        validate_boundary_audit_for_terminal_record(_record(evaluation_errors=["some error"]), _audit(stop_reason=reason))


@pytest.mark.parametrize("reason", sorted(FATAL_BOUNDARY_STOP_REASONS))
def test_each_fatal_stop_reason_raises_for_a_successful_looking_record_too(reason):
    with pytest.raises(BoundaryValidationError):
        validate_boundary_audit_for_terminal_record(_record(evaluation_errors=[]), _audit(stop_reason=reason))


def test_missing_audit_raises():
    with pytest.raises(BoundaryValidationError, match="missing boundary audit"):
        validate_boundary_audit_for_terminal_record(_record(), None)


def test_incident_id_mismatch_raises():
    with pytest.raises(BoundaryValidationError, match="incident_id"):
        validate_boundary_audit_for_terminal_record(_record(incident_id="INC-001"), _audit(incident_id="INC-002"))


def test_thread_id_mismatch_raises_when_expected_thread_id_supplied():
    with pytest.raises(BoundaryValidationError, match="thread_id"):
        validate_boundary_audit_for_terminal_record(_record(), _audit(thread_id="t-real"), expected_thread_id="t-expected")


def test_thread_id_match_passes():
    validate_boundary_audit_for_terminal_record(_record(), _audit(thread_id="t-real"), expected_thread_id="t-real")  # must not raise


def test_forbidden_nodes_observed_always_raises():
    with pytest.raises(BoundaryValidationError, match="forbidden"):
        validate_boundary_audit_for_terminal_record(
            _record(evaluation_errors=["boundary violation"]),
            _audit(stop_reason="forbidden_node_reached", forbidden_nodes_observed=["execute_report"]),
        )


def test_successful_record_paired_with_non_success_stop_reason_raises():
    """A record with empty evaluation_errors (looks successful) but an audit
    whose stop_reason is not in SUCCESSFUL_BOUNDARY_STOP_REASONS -- e.g. the
    generic graph_execution_error tag -- must never validate."""
    with pytest.raises(BoundaryValidationError):
        validate_boundary_audit_for_terminal_record(_record(evaluation_errors=[]), _audit(stop_reason="graph_execution_error"))


def test_errored_record_with_graph_execution_error_reason_passes():
    """graph_execution_error is neither in SUCCESSFUL nor FATAL_BOUNDARY_STOP_REASONS
    -- it is fine as long as the record honestly reports a non-empty evaluation_errors."""
    validate_boundary_audit_for_terminal_record(
        _record(evaluation_errors=["graph_execution_error: RuntimeError: boom"]), _audit(stop_reason="graph_execution_error")
    )  # must not raise
