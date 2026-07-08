"""M8.5.1 offline tests: precise classification of a chaos execution's
outcome for the M8.5 run artifact -- must not conflate a benign post-restore
recovery-poll timeout with a real chaos-execution failure, and must never
mutate an existing artifact (pure function, no I/O)."""

import pytest

from chaos.real_incident.chaos_execution_classification import (
    CHAOS_EXECUTION_FAILED,
    CHAOS_RECOVERY_POLL_TIMEOUT,
    classify_chaos_execution_outcome,
)


def test_clean_completed_execution_gets_no_classification():
    result = classify_chaos_execution_outcome(
        execution_record_final_status="completed",
        restoration_succeeded=True,
        preflight_after_pass=True,
        controller_safe_error_classifications=[],
    )
    assert result is None


def test_dry_run_completed_gets_no_classification():
    result = classify_chaos_execution_outcome(
        execution_record_final_status="dry_run_completed",
        restoration_succeeded=False,
        preflight_after_pass=True,
        controller_safe_error_classifications=[],
    )
    assert result is None


def test_the_real_observed_m8_5_case_is_reclassified_precisely():
    """The exact shape of the real REAL-INC-001 run
    (chaos-001-20260708T095509Z-2d83d865): restoration succeeded, post-run
    preflight passed 8/8, and the chaos ExecutionRecord's own
    safe_error_classifications contained only `timeout_waiting_for_recovery`."""
    result = classify_chaos_execution_outcome(
        execution_record_final_status="failed",
        restoration_succeeded=True,
        preflight_after_pass=True,
        controller_safe_error_classifications=["timeout_waiting_for_recovery"],
    )
    assert result == CHAOS_RECOVERY_POLL_TIMEOUT
    assert result != CHAOS_EXECUTION_FAILED


def test_restoration_failure_is_never_reclassified_as_benign():
    result = classify_chaos_execution_outcome(
        execution_record_final_status="failed",
        restoration_succeeded=False,
        preflight_after_pass=True,
        controller_safe_error_classifications=["timeout_waiting_for_recovery"],
    )
    assert result == CHAOS_EXECUTION_FAILED


def test_failed_post_run_preflight_is_never_reclassified_as_benign():
    result = classify_chaos_execution_outcome(
        execution_record_final_status="failed",
        restoration_succeeded=True,
        preflight_after_pass=False,
        controller_safe_error_classifications=["timeout_waiting_for_recovery"],
    )
    assert result == CHAOS_EXECUTION_FAILED


def test_timeout_waiting_for_expected_signal_is_a_real_failure_not_benign():
    # The fault's own expected signal never arrived -- a materially
    # different, more serious problem than a post-restore recovery-poll
    # timeout, and must remain chaos_execution_failed.
    result = classify_chaos_execution_outcome(
        execution_record_final_status="failed",
        restoration_succeeded=True,
        preflight_after_pass=True,
        controller_safe_error_classifications=["timeout_waiting_for_expected_signal"],
    )
    assert result == CHAOS_EXECUTION_FAILED


def test_unsafe_target_rejected_is_a_real_failure():
    result = classify_chaos_execution_outcome(
        execution_record_final_status="failed",
        restoration_succeeded=False,
        preflight_after_pass=False,
        controller_safe_error_classifications=["unsafe_target_rejected"],
    )
    assert result == CHAOS_EXECUTION_FAILED


def test_recovery_timeout_mixed_with_a_real_problem_is_not_downgraded():
    # If something else genuinely also went wrong (e.g. a docker command
    # failure) alongside the recovery-poll timeout, the mix must not be
    # reported as merely benign.
    result = classify_chaos_execution_outcome(
        execution_record_final_status="failed",
        restoration_succeeded=True,
        preflight_after_pass=True,
        controller_safe_error_classifications=["timeout_waiting_for_recovery", "docker_command_failed"],
    )
    assert result == CHAOS_EXECUTION_FAILED


def test_missing_execution_record_is_always_chaos_execution_failed():
    result = classify_chaos_execution_outcome(
        execution_record_final_status=None,
        restoration_succeeded=False,
        preflight_after_pass=False,
        controller_safe_error_classifications=[],
    )
    assert result == CHAOS_EXECUTION_FAILED


def test_missing_execution_record_is_chaos_execution_failed_even_if_other_fields_look_healthy():
    # A defensive edge case: execution_record_final_status=None must always
    # win over otherwise-healthy-looking booleans -- there is no execution
    # to have actually succeeded.
    result = classify_chaos_execution_outcome(
        execution_record_final_status=None,
        restoration_succeeded=True,
        preflight_after_pass=True,
        controller_safe_error_classifications=[],
    )
    assert result == CHAOS_EXECUTION_FAILED


def test_failed_status_with_no_controller_classifications_falls_back_to_execution_failed():
    # Structurally shouldn't happen (final_status="failed" always comes
    # with at least one classification in chaos.controller.runner), but the
    # fallback must fail closed rather than silently treating it as benign.
    result = classify_chaos_execution_outcome(
        execution_record_final_status="failed",
        restoration_succeeded=True,
        preflight_after_pass=True,
        controller_safe_error_classifications=[],
    )
    assert result == CHAOS_EXECUTION_FAILED


@pytest.mark.parametrize("classification", [CHAOS_RECOVERY_POLL_TIMEOUT, CHAOS_EXECUTION_FAILED])
def test_returned_classifications_are_valid_schema_literals(classification):
    from chaos.real_incident.schemas import RealIncidentRunArtifact

    fields = RealIncidentRunArtifact.model_fields["safe_error_classifications"]
    # list[SafeErrorClassification] -> args[0] is the Literal type itself.
    literal_type = fields.annotation.__args__[0]
    assert classification in literal_type.__args__
