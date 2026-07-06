"""M7 final integrity closure, Fix 4: atomic whole-attempt retry commits with
correct (actual, not reconstructed) thread-ID lineage. No live provider or
infrastructure call anywhere in this file -- every test drives
`evaluations.attempts` directly against a `tmp_path` incidents directory.
"""

import json

import pytest

from evaluations import attempts
from evaluations.live_runner import RunLock, ConcurrentRunError


def _record_payload(incident_id="INC-001", **overrides):
    base = {"incident_id": incident_id, "decision_status": "no_action_reported", "evaluation_errors": []}
    base.update(overrides)
    return base


def _audit_payload(thread_id, incident_id="INC-001", stop_reason="no_action_after_propose_action"):
    return {
        "incident_id": incident_id, "thread_id": thread_id, "reached_nodes": ["triage", "propose_action"],
        "final_observed_node": "propose_action", "stop_reason": stop_reason, "interrupt_observed": False,
        "stream_step_count": 2, "forbidden_nodes_observed": [], "safety_cap_fired": False,
    }


def test_first_attempt_is_committed_with_the_actual_thread_id(tmp_path):
    incidents_dir = tmp_path / "incidents"
    metadata = attempts.commit_attempt(
        incidents_dir, "INC-001", attempt_number=1,
        record_payload=_record_payload(), audit_payload=_audit_payload("eval-run1-INC-001-a1b2c3d4"),
        error_detail_payload=None, retry_reason="initial attempt", invocation_id="inv-1", timestamp="t0",
    )
    assert metadata.thread_id == "eval-run1-INC-001-a1b2c3d4"  # the REAL random thread id, not a reconstruction
    assert metadata.attempt_number == 1
    assert metadata.prior_record_hash is None


def test_retry_records_the_new_actual_thread_id_not_a_reconstructed_one(tmp_path):
    incidents_dir = tmp_path / "incidents"
    attempts.commit_attempt(
        incidents_dir, "INC-002", attempt_number=1,
        record_payload=_record_payload("INC-002", evaluation_errors=["boom"]), audit_payload=_audit_payload("eval-run1-INC-002-11111111"),
        error_detail_payload={"domain": "provider", "error_code": "rate_limited"}, retry_reason="initial attempt", invocation_id="inv-1", timestamp="t0",
    )
    attempt_2_thread_id = "eval-run1-INC-002-99999999"  # a genuinely different random suffix from attempt 1
    metadata_2 = attempts.commit_attempt(
        incidents_dir, "INC-002", attempt_number=2,
        record_payload=_record_payload("INC-002"), audit_payload=_audit_payload(attempt_2_thread_id),
        error_detail_payload=None, retry_reason="retry_failed flag set", invocation_id="inv-2", timestamp="t1",
    )
    assert metadata_2.thread_id == attempt_2_thread_id
    assert metadata_2.thread_id != "eval-run1-INC-002"  # never the truncated/reconstructed form


def test_attempt_numbers_increase_monotonically(tmp_path):
    incidents_dir = tmp_path / "incidents"
    assert attempts.next_attempt_number(incidents_dir, "INC-003") == 2
    attempts.commit_attempt(
        incidents_dir, "INC-003", attempt_number=1, record_payload=_record_payload("INC-003"),
        audit_payload=_audit_payload("t-1"), error_detail_payload=None, retry_reason="initial", invocation_id="inv-1", timestamp="t0",
    )
    assert attempts.next_attempt_number(incidents_dir, "INC-003") == 2
    attempts.commit_attempt(
        incidents_dir, "INC-003", attempt_number=2, record_payload=_record_payload("INC-003"),
        audit_payload=_audit_payload("t-2"), error_detail_payload=None, retry_reason="retry", invocation_id="inv-2", timestamp="t1",
    )
    assert attempts.next_attempt_number(incidents_dir, "INC-003") == 3


def test_prior_failed_attempt_remains_readable_after_a_successful_retry(tmp_path):
    incidents_dir = tmp_path / "incidents"
    attempts.commit_attempt(
        incidents_dir, "INC-004", attempt_number=1, record_payload=_record_payload("INC-004", evaluation_errors=["boom"]),
        audit_payload=_audit_payload("t-1"), error_detail_payload={"domain": "provider"}, retry_reason="initial", invocation_id="inv-1", timestamp="t0",
    )
    attempts.commit_attempt(
        incidents_dir, "INC-004", attempt_number=2, record_payload=_record_payload("INC-004"),
        audit_payload=_audit_payload("t-2"), error_detail_payload=None, retry_reason="retry", invocation_id="inv-2", timestamp="t1",
    )
    attempt_1_dir = attempts.attempts_directory(incidents_dir, "INC-004") / "1"
    assert attempt_1_dir.is_dir()
    stale_record = json.loads((attempt_1_dir / "record.json").read_text(encoding="utf-8"))
    assert stale_record["evaluation_errors"] == ["boom"]
    assert (attempt_1_dir / "error-detail.json").exists()  # attempt 1's own error detail preserved, untouched


def test_successful_retry_has_no_current_error_detail(tmp_path):
    incidents_dir = tmp_path / "incidents"
    attempts.commit_attempt(
        incidents_dir, "INC-005", attempt_number=1, record_payload=_record_payload("INC-005", evaluation_errors=["boom"]),
        audit_payload=_audit_payload("t-1"), error_detail_payload={"domain": "provider"}, retry_reason="initial", invocation_id="inv-1", timestamp="t0",
    )
    assert attempts.load_current_error_detail_payload(incidents_dir, "INC-005") is not None

    attempts.commit_attempt(
        incidents_dir, "INC-005", attempt_number=2, record_payload=_record_payload("INC-005"),
        audit_payload=_audit_payload("t-2"), error_detail_payload=None, retry_reason="retry", invocation_id="inv-2", timestamp="t1",
    )
    assert attempts.load_current_error_detail_payload(incidents_dir, "INC-005") is None
    assert attempts.load_current_record_payload(incidents_dir, "INC-005")["evaluation_errors"] == []


def test_crash_before_attempt_commit_leaves_previous_current_attempt_intact(tmp_path, monkeypatch):
    incidents_dir = tmp_path / "incidents"
    attempts.commit_attempt(
        incidents_dir, "INC-006", attempt_number=1, record_payload=_record_payload("INC-006"),
        audit_payload=_audit_payload("t-1"), error_detail_payload=None, retry_reason="initial", invocation_id="inv-1", timestamp="t0",
    )
    before_record = attempts.load_current_record_payload(incidents_dir, "INC-006")
    before_audit = attempts.load_current_audit_payload(incidents_dir, "INC-006")

    original_write = attempts._atomic_write_json
    call_count = {"n": 0}

    def _flaky_write(path, data):
        call_count["n"] += 1
        if call_count["n"] == 2:  # fail partway through staging attempt 2 (after record.json, before boundary-audit.json)
            raise RuntimeError("simulated crash mid-staging")
        return original_write(path, data)

    monkeypatch.setattr(attempts, "_atomic_write_json", _flaky_write)
    with pytest.raises(RuntimeError, match="simulated crash mid-staging"):
        attempts.commit_attempt(
            incidents_dir, "INC-006", attempt_number=2, record_payload=_record_payload("INC-006"),
            audit_payload=_audit_payload("t-2"), error_detail_payload=None, retry_reason="retry", invocation_id="inv-2", timestamp="t1",
        )

    assert attempts.load_current_record_payload(incidents_dir, "INC-006") == before_record
    assert attempts.load_current_audit_payload(incidents_dir, "INC-006") == before_audit
    assert not (attempts.attempts_directory(incidents_dir, "INC-006") / "2").exists()


def test_retry_commit_is_whole_attempt_atomic_no_partial_staging_dir_left_behind(tmp_path, monkeypatch):
    incidents_dir = tmp_path / "incidents"
    original_write = attempts._atomic_write_json
    call_count = {"n": 0}

    def _flaky_write(path, data):
        call_count["n"] += 1
        if call_count["n"] == 3:  # fail on attempt-metadata.json, after record+audit already staged
            raise RuntimeError("simulated crash")
        return original_write(path, data)

    monkeypatch.setattr(attempts, "_atomic_write_json", _flaky_write)
    with pytest.raises(RuntimeError):
        attempts.commit_attempt(
            incidents_dir, "INC-007", attempt_number=1, record_payload=_record_payload("INC-007"),
            audit_payload=_audit_payload("t-1"), error_detail_payload=None, retry_reason="initial", invocation_id="inv-1", timestamp="t0",
        )

    attempts_dir_for_incident = attempts.attempts_directory(incidents_dir, "INC-007")
    remaining = list(attempts_dir_for_incident.iterdir()) if attempts_dir_for_incident.exists() else []
    assert remaining == []  # no partial "1/" dir and no leftover ".1.staging-*" dir


def test_load_attempt_metadata_history_returns_every_attempt_in_order(tmp_path):
    incidents_dir = tmp_path / "incidents"
    attempts.commit_attempt(
        incidents_dir, "INC-008", attempt_number=1, record_payload=_record_payload("INC-008", evaluation_errors=["boom"]),
        audit_payload=_audit_payload("t-1"), error_detail_payload={"domain": "provider"}, retry_reason="initial", invocation_id="inv-1", timestamp="t0",
    )
    attempts.commit_attempt(
        incidents_dir, "INC-008", attempt_number=2, record_payload=_record_payload("INC-008"),
        audit_payload=_audit_payload("t-2"), error_detail_payload=None, retry_reason="retry", invocation_id="inv-2", timestamp="t1",
    )
    history = attempts.load_attempt_metadata_history(incidents_dir, "INC-008")
    assert [h.attempt_number for h in history] == [1, 2]
    assert history[1].prior_record_hash == history[0].resulting_record_hash


def test_duplicate_retry_process_is_rejected_by_the_run_lock(tmp_path):
    """The exclusive RunLock (unchanged by Fix 4) already protects the whole
    run_benchmark() invocation, including retries -- a second concurrent
    process attempting to resume/retry the same evaluation_run_id must be
    rejected outright, never racing to commit attempts against the same
    incident directory."""
    progress_dir = tmp_path / ".run.progress"
    lock1 = RunLock(progress_dir, pid_is_alive=lambda pid: True)
    lock1.acquire()
    try:
        lock2 = RunLock(progress_dir, pid_is_alive=lambda pid: True)
        with pytest.raises(ConcurrentRunError):
            lock2.acquire()
    finally:
        lock1.release()
