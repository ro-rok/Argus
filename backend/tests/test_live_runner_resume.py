"""M7 post-baseline integrity pass, Part 8 (+ M7 final integrity closure, Fix
4): resume/invocation-history hardening and the exclusive run lock.

No live Groq/OpenAI/MongoDB Atlas/Redis/ARQ call anywhere in this file --
every test exercises `evaluations.live_runner`'s pure, filesystem-only helper
functions directly (`_load_or_init_metadata`, `_record_invocation`, `RunLock`),
never the full `run_benchmark()` orchestration (which requires live
infrastructure and is out of scope for this offline suite).
`os.getpid()`/`os.kill(pid, 0)` liveness checks are local OS calls, not calls
to any of the five forbidden services.

Per-incident retry-lineage/atomic-attempt-commit tests moved to
`evaluations.attempts` and live in `test_evaluation_attempts.py` -- Fix 4
replaced the old flat-file `_attempts_path`/`_next_attempt_number`/
`_record_retry_lineage` helpers (which recorded a reconstructed, not actual,
thread ID) with that module's whole-attempt-atomic commit protocol.
"""

import json
import os

import pytest

from evaluations import live_runner


def test_load_or_init_metadata_creates_started_at_and_empty_invocations(tmp_path):
    progress_dir = tmp_path / ".run.progress"
    metadata = live_runner._load_or_init_metadata(progress_dir, initial_payload={"evaluation_run_id": "x", "evaluator_version": "y"})
    assert "started_at" in metadata
    assert metadata["invocations"] == []
    assert (progress_dir / "metadata.json").exists()


def test_load_or_init_metadata_preserves_started_at_across_calls(tmp_path):
    progress_dir = tmp_path / ".run.progress"
    first = live_runner._load_or_init_metadata(progress_dir, initial_payload={"evaluation_run_id": "x", "evaluator_version": "y"})
    started_at_1 = first["started_at"]

    second = live_runner._load_or_init_metadata(progress_dir, initial_payload={"evaluation_run_id": "x", "evaluator_version": "SHOULD_BE_IGNORED"})
    assert second["started_at"] == started_at_1
    assert second["evaluator_version"] == "y"  # the second invocation's initial_payload is ignored once metadata.json exists


def test_record_invocation_appends_rather_than_replaces(tmp_path):
    progress_dir = tmp_path / ".run.progress"
    metadata = live_runner._load_or_init_metadata(progress_dir, initial_payload={"evaluation_run_id": "x"})
    original_started_at = metadata["started_at"]

    live_runner._record_invocation(progress_dir, metadata, invocation_started_at="t0", retry_failed=False, completed_before=0, completed_after=10)
    after_first = json.loads((progress_dir / "metadata.json").read_text(encoding="utf-8"))
    assert len(after_first["invocations"]) == 1
    assert after_first["invocations"][0]["completed_after"] == 10
    assert after_first["started_at"] == original_started_at

    live_runner._record_invocation(progress_dir, after_first, invocation_started_at="t1", retry_failed=True, completed_before=10, completed_after=18)
    after_second = json.loads((progress_dir / "metadata.json").read_text(encoding="utf-8"))
    assert len(after_second["invocations"]) == 2
    assert after_second["invocations"][0]["completed_after"] == 10  # first invocation entry untouched
    assert after_second["invocations"][1]["completed_after"] == 18
    assert after_second["invocations"][1]["retry_failed"] is True
    assert after_second["started_at"] == original_started_at


# ---------------------------------------------------------------------------
# RunLock
# ---------------------------------------------------------------------------


def test_run_lock_second_concurrent_acquire_is_rejected(tmp_path):
    progress_dir = tmp_path / ".run.progress"
    lock1 = live_runner.RunLock(progress_dir, pid_is_alive=lambda pid: True)
    lock1.acquire()
    try:
        lock2 = live_runner.RunLock(progress_dir, pid_is_alive=lambda pid: True)
        with pytest.raises(live_runner.ConcurrentRunError):
            lock2.acquire()
    finally:
        lock1.release()


def test_run_lock_recovers_from_a_stale_lock_left_by_a_dead_process(tmp_path):
    progress_dir = tmp_path / ".run.progress"
    lock1 = live_runner.RunLock(progress_dir, pid_is_alive=lambda pid: True)
    lock1.acquire()
    # Simulate the holder process having crashed -- do not release() lock1,
    # since a real crash would never call release() either.

    lock2 = live_runner.RunLock(progress_dir, pid_is_alive=lambda pid: False)
    lock2.acquire()  # must succeed: explicit, safe stale-lock recovery
    lock2.release()
    assert not (progress_dir / ".lock").exists()


def test_run_lock_release_is_idempotent(tmp_path):
    progress_dir = tmp_path / ".run.progress"
    lock = live_runner.RunLock(progress_dir, pid_is_alive=lambda pid: True)
    lock.acquire()
    lock.release()
    lock.release()  # must not raise
    assert not (progress_dir / ".lock").exists()


def test_run_lock_context_manager(tmp_path):
    progress_dir = tmp_path / ".run.progress"
    with live_runner.RunLock(progress_dir, pid_is_alive=lambda pid: True):
        assert (progress_dir / ".lock").exists()
    assert not (progress_dir / ".lock").exists()


def test_default_pid_is_alive_true_for_the_current_process():
    assert live_runner._default_pid_is_alive(os.getpid()) is True


def test_default_pid_is_alive_false_for_a_nonexistent_pid():
    assert live_runner._default_pid_is_alive(999999) is False


# ---------------------------------------------------------------------------
# _record_invocation now accepts/returns an explicit invocation_id (Fix 4),
# so run_benchmark() can reuse the same ID for every attempt it commits in
# one invocation.
# ---------------------------------------------------------------------------


def test_record_invocation_returns_the_generated_invocation_id_when_none_supplied(tmp_path):
    progress_dir = tmp_path / ".run.progress"
    metadata = live_runner._load_or_init_metadata(progress_dir, initial_payload={"evaluation_run_id": "x"})
    invocation_id = live_runner._record_invocation(
        progress_dir, metadata, invocation_started_at="t0", retry_failed=False, completed_before=0, completed_after=1,
    )
    stored = json.loads((progress_dir / "metadata.json").read_text(encoding="utf-8"))
    assert stored["invocations"][0]["invocation_id"] == invocation_id


def test_record_invocation_uses_the_supplied_invocation_id(tmp_path):
    progress_dir = tmp_path / ".run.progress"
    metadata = live_runner._load_or_init_metadata(progress_dir, initial_payload={"evaluation_run_id": "x"})
    invocation_id = live_runner._record_invocation(
        progress_dir, metadata, invocation_started_at="t0", retry_failed=False, completed_before=0, completed_after=1,
        invocation_id="fixed-invocation-id",
    )
    assert invocation_id == "fixed-invocation-id"
    stored = json.loads((progress_dir / "metadata.json").read_text(encoding="utf-8"))
    assert stored["invocations"][0]["invocation_id"] == "fixed-invocation-id"
